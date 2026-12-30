"""v0.9.0 の対照実験。専用の新しい置き場で変更のない基準を 1 回だけ分離評価する。

Ollama は空きとモデルを照会する。推論、成果の採用、既存の実行への追記はしない。
"""

import argparse
import json
import os
import secrets
import sys
import tempfile
from collections.abc import Callable
from pathlib import Path

from dele.config import Config, load_config
from dele.controller import evaluate
from dele.controller.area import create_area, remove_temporary
from dele.controller.result import Evaluation, read_evidence
from dele.controller.run import check_inference, check_inference_settings
from dele.controller.task import BASE_CRATES, Control, default_control
from dele.errors import ConfigError
from dele.evaluator.model import JsonObject, JsonValue
from dele.evaluator.workspace import GitError, locate_evaluator
from dele.paths import overlaps
from dele.resources.budget import START_BYTES, ResourceStop
from dele.resources.isolation import LinuxTools, check_namespace
from dele.resources.process import UnconfirmedProcess, ensure_idle, monitor, watch
from dele.resources.readiness import MIN_GPU_MIB, check_isolated_tools, check_offline, inference_memory
from dele.state.init import init_store
from dele.state.location import (
    MARKER, PENDING, StateContext, check_directory, check_file, check_location, default_state_context, write_marker,
)
from dele.state.lock import StateBusy, WriterLock
from dele.state.model import StepState, new_id
from dele.state.store import StateWriter
from dele.worker.dependencies import MODEL
from dele.worker.ollama import OllamaWorker
from dele.worker.patch import verify_applied
from dele.worker.worktree import create_worktree


def diagnose(control: Control, root: Path) -> tuple[int, JsonObject]:
    """前提ごとの観測。計測の許可には使わず、本番の確認は毎回やり直す。"""
    evaluator, repo = control.evaluator, control.repo
    budget = control.new_budget(root, evaluator.common_dir)
    names = ("disk", "gpu", "settings", "toolchain", "namespace", "tools", "offline", "ollama")
    checks: dict[str, JsonObject] = {name: {"status": "skipped"} for name in names}

    def probe[T](name: str, operation: Callable[[], T]) -> T | None:
        try:
            if name != "disk":
                budget.check()  # 開始に足りなくても、途中停止の下限までは独立した検査を行える。
            result = operation()
        except ResourceStop as error:
            if error.code in ("disk", "disk_read"):
                name = "disk"
            elif error.limit:
                raise
            checks[name] = {"status": "blocked", "resource": error.code, "detail": str(error)}
            if name == "disk":
                checks[name]["free_bytes"] = budget.snapshot()["free_bytes"]
        except (ConfigError, GitError, OSError, ValueError):
            # 例外本文、ツール出力、環境変数の値は JSON に含めない。
            checks[name] = {"status": "blocked", "resource": "unavailable"}
        else:
            checks[name] = {"status": "ok"}
            return result
        return None

    def passed(*keys: str) -> bool:
        return all(checks[k]["status"] == "ok" for k in keys)

    def disk() -> None:
        probe("disk", lambda: budget.check(start=True))
        if passed("disk"):
            checks["disk"]["free_bytes"] = budget.snapshot()["free_bytes"]

    with WriterLock.for_evaluation(evaluator.common_dir), watch(budget):
        disk()
        free = probe("gpu", lambda: inference_memory(repo.env, evaluator.root, lambda: 10))
        if free is not None:
            checks["gpu"]["free_mib"] = free
        probe("settings", lambda: check_inference_settings(control, root))
        tools = probe("toolchain", lambda: LinuxTools.discover(repo.env, evaluator.root, (*evaluator.protected, root)))
        if tools is not None:
            probe("namespace", lambda: check_namespace(tools))
            # io_uring の検査に達した時点で、名前空間自体の作成は確認できている。
            if passed("namespace") or checks["namespace"].get("resource") == "io_uring":
                probe("tools", lambda: check_isolated_tools(tools, repo.blob(f"{control.base}:crates/favnir-wasm/Cargo.lock")))
            if passed("disk", "settings", "namespace", "tools"):
                disk()
                if passed("disk"):
                    probe("offline", lambda: check_offline(tools, repo, control.base, root))
        if passed(*names[:-1]):
            disk()
            if passed("disk"):
                worker = OllamaWorker(repo.env, evaluator.root)
                probe("ollama", worker.ready)
                if passed("ollama"):
                    for field in ("model_digest", "server_version"):
                        checks["ollama"][field] = worker.observed[field]
                disk()

    ready = passed(*names)
    return (0 if ready else 3), {
        "ready": ready, "base_commit": control.base, "evaluator_commit": control.commit,
        "model_id": MODEL, "start_bytes": START_BYTES, "gpu_min_mib": MIN_GPU_MIB, "checks": dict(checks),
    }


def diagnose_at(config: Config, context: StateContext) -> tuple[int, JsonObject]:
    """同じ保存先で繰り返せるよう、実際のストアと DB は作らない。"""
    check_location(config, context)
    if config.state_dir.exists() or any(overlaps(config.state_dir, p) for p in locate_evaluator().protected):
        raise ConfigError("診断には評価器の外の新しい置き場を指定してください")
    parent = config.state_dir.parent
    if not check_directory(parent):
        raise ConfigError("計測先の親ディレクトリがありません")
    root = Path(tempfile.mkdtemp(prefix=".dele-diagnose-", dir=parent))
    owner = root.lstat()
    try:
        with WriterLock(root), monitor(root):
            location = write_marker(root, context)
            try:
                control = default_control(location)
            except (ConfigError, GitError) as error:
                raise ResourceStop("checkout", "基準と評価器の固定を確認できません") from error
            return diagnose(control, root)
    finally:
        # 終了や所有の確認ができなければ保全する。再帰的には削除しない。
        if not isinstance(sys.exception(), UnconfirmedProcess):
            if not check_directory(root) or not os.path.samestat(owner, root.lstat()):
                raise ConfigError("診断用の一時領域の所有を確認できません")
            ensure_idle(root)
            if any(child.name not in (MARKER, PENDING, "lock") for child in root.iterdir()):
                raise ConfigError("診断用の一時領域に未確認の内容が残っています")
            for item in (MARKER, PENDING, "lock"):
                if check_file(root / item) is not None:
                    (root / item).unlink()
            root.rmdir()


def diagnostic_failure(error: Exception | UnconfirmedProcess) -> JsonObject:
    if isinstance(error, UnconfirmedProcess):
        code = "process"
    elif isinstance(error, StateBusy):
        code = "busy"
    elif isinstance(error, ResourceStop):
        code = error.code
    elif isinstance(error, ConfigError):
        code = "location"
    else:
        code = "unavailable"
    return {"ready": False, "checks": {"setup": {"status": "blocked", "resource": code}}}


def measure(writer: StateWriter, control: Control) -> tuple[int, JsonObject]:
    location = writer.location
    root = location.path
    if writer.model.last_seq:
        raise ConfigError("基準の計測用に新しい置き場が必要です")
    budget = control.new_budget(root, control.evaluator.common_dir)
    with monitor(root), WriterLock.for_evaluation(control.evaluator.common_dir), watch(budget):
        budget.check(start=True)
        check_inference(control, root)
        budget.check(start=True)
        worker = OllamaWorker(control.repo.env, control.evaluator.root)
        worker.ready()
        budget.check(start=True)
        tree = create_worktree(location, control.evaluator, control.base, new_id("step"))
        try:
            step_id = new_id("step")
            area, owner = create_area(root, step_id)
            job = Evaluation(tree.candidate.root, area, secrets.token_hex(32), isolated=True)
            if Control.pin(location, control.evaluator, control.base).commit != control.commit:
                raise ConfigError("固定した評価器が変わりました")
            expected = control.repo.run("rev-parse", f"{control.base}^{{tree}}").decode("ascii").strip()
            verify_applied(tree, expected)
            code, diagnostic = evaluate.invoke(control, job)
            with watch(None):
                ensure_idle(root)
                if Control.pin(location, control.evaluator, control.base).commit != control.commit:
                    raise ConfigError("計測中に評価器が変わりました")
                log = writer.artifacts.put_bytes(diagnostic, "evaluator.log")
                evidence = read_evidence(control, job, code, writer.artifacts)
                facts = evidence.summary
                refs: list[JsonValue] = []
                for ref in (*evidence.artifacts, log):
                    writer.artifacts.verify_file(ref)
                    refs.append({"name": ref.name, "sha256": ref.sha256, "size": ref.size})
                if (evidence.status == StepState.SUCCEEDED
                        and (facts.get("crates") != BASE_CRATES or facts.get("target_fresh") is not True)):
                    raise ConfigError("基準のパッケージ数または新しい target を確認できません")
                data: JsonObject = {
                    "base_commit": control.base, "evaluator_commit": control.commit,
                    "evaluation": step_id, "verdict": facts["verdict"], "gates": facts.get("gates"),
                    "isolation": facts.get("isolation"), "unverified_gates": facts.get("unverified_gates"),
                    "crates": facts.get("crates"), "model": worker.observed,
                    "resource": facts.get("resource"), "artifacts": refs,
                }
                with (area / "baseline.json").open("x", encoding="utf-8", newline="\n") as stream:
                    stream.write(json.dumps(data, ensure_ascii=False, allow_nan=False, indent=2) + "\n")
                if evidence.status in (StepState.SUCCEEDED, StepState.FAILED):
                    remove_temporary(root, step_id, owner)
                return code, data
        finally:
            with watch(None):
                ensure_idle(root)
                tree.remove()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--diagnose", action="store_true", help="実行条件を JSON で確認する。基準評価と推論は開始しない")
    parser.add_argument("--state-dir", required=True, help="計測専用の新しいディレクトリ")
    args = parser.parse_args()
    context = default_state_context()
    try:
        config = load_config(state_dir=args.state_dir, config_path=None)
        if args.diagnose:
            status, data = diagnose_at(config, context)
        else:
            if config.state_dir.exists():
                raise ConfigError("計測用にまだ存在しないディレクトリを指定してください")
            store = init_store(config, context)
            if store.status != "created":
                raise ConfigError("計測用の置き場を専有できません")
            with StateWriter.open(store.location, context) as writer:
                status, data = measure(writer, default_control(store.location))
    except (Exception, UnconfirmedProcess) as error:
        if args.diagnose:
            status, data = 3, diagnostic_failure(error)
        elif isinstance(error, ResourceStop):
            status, data = 3, {"stop_reason": "limit" if error.limit else "environment", "resource": error.code}
        else:
            print(f"基準を確認できません（{type(error).__name__}）。置き場を保全してください。", file=sys.stderr)
            return 3
    print(json.dumps(data, ensure_ascii=False, allow_nan=False, indent=2))
    return status


if __name__ == "__main__":
    raise SystemExit(main())
