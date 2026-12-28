"""正解パッチの一周の検証。評価器と同じチェックアウトの loop/ から使う。

uv run --locked python ../docs/dele/measurements/scripts/verify_single_task.py --state-dir DIR RUN_ID
既定は合格と採用を要求する。既に不合格になった記録の確認には --expect-failure G3 などを指定する。
評価は起動しない。状態ストアを排他して読み、公開用に対象を限定した JSON を返す。
"""

import argparse
import hashlib
import json
import platform
from pathlib import Path
from typing import cast

from dele import __version__
from dele.config import load_config
from dele.controller.publish import candidate_ref
from dele.controller.task import TASK_PATH, default_control
from dele.evaluator.baseline import load_baseline
from dele.evaluator.model import ALL_GATES, JsonObject, JsonValue
from dele.precheck.cargo import read_lock
from dele.state.location import default_state_context, open_location
from dele.state.model import AttemptState, FailReason, RunState, StepKind, StepState, TaskState
from dele.state.store import StateWriter, verify
from dele.worker import FakeWorker


def check(condition: bool, what: str) -> None:
    if not condition:
        raise ValueError(f"照合失敗（{what}）")


def number(value: JsonValue) -> int | float | None:
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return value
    return None


def inspect_run(writer: StateWriter, rid: str, failures: set[str]) -> JsonObject:
    control = default_control(writer.location)
    repo = control.repo
    model = writer.model
    run = model.runs[rid]
    control.check(run)
    task, = [t for t in model.tasks.values() if t.run_id == rid]
    attempt, = [a for a in model.attempts.values() if a.run_id == rid]
    states = run.state, task.state, attempt.state
    expected_steps = dict.fromkeys(StepKind, StepState.SUCCEEDED)
    if failures:
        check(states == (RunState.STOPPED, TaskState.IN_PROGRESS, AttemptState.FAILED)
              and attempt.reason == FailReason.GATE_FAILED, "不合格と停止")
        del expected_steps[StepKind.COMMIT]
        expected_steps[StepKind.EVALUATE] = StepState.FAILED
    else:
        check(states == (RunState.COMPLETED, TaskState.PASSED, AttemptState.PASSED), "合格")
    steps = [s for s in model.steps.values() if s.run_id == rid]
    check([(s.kind, s.state) for s in steps] == list(expected_steps.items()), "一周")
    refs = {r.name: r for s in steps for r in writer.event_artifacts(s.seq)}
    for ref in refs.values():
        writer.artifacts.verify_file(ref)
    expected = FakeWorker("correct").generate(control.request(), timeout_seconds=1).text.encode()
    check(hashlib.sha256(expected).hexdigest() == refs["candidate.patch"].sha256, "正解パッチ")
    report = writer.artifacts.check(refs["report.md"]).read_text(encoding="utf-8")
    check("未検証" in report and "candidate.patch" in report and "G3-test.log" in report, "報告")
    data = cast(JsonObject, json.loads(writer.artifacts.check(refs["result.json"]).read_bytes()))
    # 仕組みの試験用に作った小さな基準の結果を、実評価の計測に混ぜない。
    baseline = load_baseline(control.evaluator.root)
    origin = cast(JsonObject, data["evaluator"])
    check(origin["commit"] == control.commit and origin["dirty"] == [] and origin["baseline"] == baseline.name
          and origin["baseline_commit"] == baseline.commit
          and origin["baseline_test_names"] == len(baseline.test_names)
          and origin["baseline_ignored_test_names"] == len(baseline.ignored_test_names)
          and origin["baseline_fav_test_names"] == sum(len(names) for names in baseline.fav_test_names.values()),
          "固定した評価器と基準の一覧")
    verdict = "fail" if failures else "pass"
    check(data["complete"] is True and data["verdict"] == verdict and data["unverified_gates"] == ["G4"], "判定")
    check(("**不合格**" if failures else "**合格**") in report, "報告の結論")
    gates = cast(list[JsonObject], data["gates"])
    check([g["id"] for g in gates] == list(ALL_GATES), "ゲートの順")
    expected_gates = {g.value: "fail" if g.value in failures else "pass" for g in ALL_GATES}
    expected_gates["G4"] = "known_failure"
    check(all(g["status"] == expected_gates[str(g["id"])] for g in gates), "各ゲート")
    check(gates[3]["steps"] == [] and not any("G4-" in name for name in refs), "G4 の除外")
    g3 = cast(JsonObject, gates[2]["details"])
    check(g3["listed"] == len(baseline.test_names) and g3["missing"] == g3["newly_ignored"] == 0
          and (g3["failed"] != 0) == ("G3" in failures), "G3")
    failed_names = cast(list[str], g3["failed_names"])
    check(len(failed_names) == g3["failed"] and all(name in report for name in failed_names), "失敗したテスト名")
    metrics = cast(JsonObject, data["metrics"])
    check(metrics["target_fresh"] is True, "空の target")
    by_kind = {s.kind: s.summary or {} for s in steps}
    ref = candidate_ref(rid)
    commit: str | None = None
    if failures:
        path = repo.common_dir / ref
        check(not repo.run("for-each-ref", ref) and not path.exists() and not path.is_symlink()
              and not path.with_suffix(".lock").exists() and ref not in report, "保存なし")
    else:
        commit = repo.resolve_commit(ref)
        parent = repo.run("rev-list", "--parents", "-n", "1", commit).decode().split()
        check(parent == [commit, control.base], "親")
        check(by_kind[StepKind.COMMIT]["commit"] == commit and commit in report, "参照先")
    tree = str(by_kind[StepKind.APPLY]["tree"])
    check(by_kind[StepKind.EVALUATE]["tree"] == tree, "評価した木")
    diff = repo.run("diff", "--name-only", "-z", control.base, tree).split(b"\0")
    check(diff == [b"fav/Cargo.lock", b"fav/Cargo.toml", b""], "変更ファイル")
    if commit:
        check(repo.run("diff", "--name-only", "-z", tree, commit) == TASK_PATH.encode() + b"\0", "採用時の追加")
        check(repo.blob(f"{commit}:{TASK_PATH}").count(b"- [x]") == 1, "タスクのチェック")
    before = read_lock(repo.blob(f"{control.base}:fav/Cargo.lock")).packages
    after = read_lock(repo.blob(f"{tree}:fav/Cargo.lock")).packages
    check(before == 645 and after == metrics["crates"] and after < before, "パッケージ数")
    root = writer.location.path / "w" / steps[0].step_id
    check(not root.exists() and not root.is_symlink() and not (repo.common_dir / "worktrees" / root.name).exists(), "掃除")
    check(Path(str(cast(JsonObject, data["paths"])["candidate"])) == root, "評価先")
    samples = cast(JsonObject, metrics.get("rebuild_seconds") or {})
    return {
        "dele": __version__, "platform": platform.system(), "python": platform.python_version(),
        "base_commit": control.base, "evaluator_commit": control.commit, "apply_tree": tree,
        "verdict": verdict, "outcome": attempt.state.value, "candidate_commit": commit,
        "patch_sha256": refs["candidate.patch"].sha256,
        "steps": [s.kind.value for s in steps], "artifacts": len(refs), "notes": number(by_kind[StepKind.PRECHECK]["notes_total"]),
        "gates": {gate.value: gates[i]["status"] for i, gate in enumerate(ALL_GATES)},
        "gate_seconds": {gate.value: number(gates[i]["seconds"]) for i, gate in enumerate(ALL_GATES)},
        "tests": {k: number(g3[k]) for k in ("listed", "passed", "failed", "ignored", "missing", "added", "newly_ignored")},
        "crates_before": before, "crates_after": after, "rebuild_median_seconds": number(samples.get("median")),
        "metrics": {k: number(metrics[k]) for k in ("test_seconds", "target_bytes", "wasm_target_bytes", "fav_exe_bytes")},
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--state-dir", required=True)
    parser.add_argument("--expect-failure", action="append", choices=[g.value for g in ALL_GATES if g.value != "G4"],
                        default=[], help="不合格の記録を確認する場合、落ちたゲートをすべて指定（繰り返し可）")
    parser.add_argument("run_id")
    args = parser.parse_args()
    context = default_state_context()
    config = load_config(state_dir=args.state_dir, config_path=None)
    location = open_location(config, context)
    check(verify(location).ok, "状態ストア")
    with StateWriter.open(location, context) as writer:
        data = inspect_run(writer, args.run_id, set(args.expect_failure))
    print(json.dumps(data, ensure_ascii=False, allow_nan=False, indent=2))


if __name__ == "__main__":
    main()
