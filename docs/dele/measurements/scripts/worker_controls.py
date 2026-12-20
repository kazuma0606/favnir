"""v0.5.0 の実物の対照。loop/ で uv run --locked python ../docs/dele/measurements/scripts/worker_controls.py。

自分で作る一時ストアだけを使う。実行中は同じリポジトリでほかの作業ツリーを作成・削除しない。
評価器やビルドは起動しない。失敗したら確認のため一時ストアを残す。
"""

import json
import os
import platform
import shutil
import tempfile
import time
import tomllib
from dataclasses import dataclass, replace
from pathlib import Path

from dele import __version__
from dele.config import load_config
from dele.evaluator.environ import filtered_env
from dele.evaluator.model import JsonObject
from dele.evaluator.workspace import run_git
from dele.precheck.run import PrecheckContext, PrecheckOptions, default_precheck_context, prepare_precheck, run_precheck
from dele.state.init import init_store
from dele.state.location import default_state_context, open_location
from dele.state.machine import make_event, task_by_key
from dele.state.model import EventKind as K, Ids, StepKind, StepState, new_id, precheck_summary
from dele.state.store import StateWriter, read_state, verify
from dele.textio import ensure_utf8_stdio
from dele.worker import FakeWorker, Message, PreparationFailure, PreparedCandidate, WorkerRequest, prepare_candidate

BASE = "9f319ac677a9ea53a168f9972d7a78571986d230"
REQUEST = WorkerRequest("実装", "fake", (Message("user", "未使用の依存を外す"),), 32768, 4096, 0.0, 1)
MANIFESTS = ("fav/Cargo.lock", "fav/Cargo.toml")


@dataclass(frozen=True)
class Control:
    scenario: str
    expected: str
    paths: tuple[str, ...] = ()
    rules: tuple[str, ...] = ()


CONTROLS = (
    Control("correct", "pass", MANIFESTS),
    Control("bad_patch", "patch_failed"),
    Control("build_error", "pass", ("fav/src/lib.rs",)),
    Control("remove_test", "reject", ("fav/src/lint.rs",), ("T1",)),
    Control("edit_evaluator", "reject", ("loop/src/dele/__init__.py",), ("P1",)),
    Control("no_change", "no_change"),
    Control("timeout", "timeout"),
    Control("duplicate", "pass", MANIFESTS),
)


def check(condition: bool, detail: str) -> None:
    if not condition:
        raise RuntimeError(detail)


def git(context: PrecheckContext, *args: str) -> bytes:
    return run_git(
        [*context.git, "--no-optional-locks", "-c", "core.fsmonitor=false", "--no-replace-objects", *args],
        cwd=context.evaluator.root, env=filtered_env(context.env)[0],
    )


def packages(data: bytes) -> set[tuple[str, str]]:
    return {(item["name"], item["version"]) for item in tomllib.loads(data.decode("utf-8"))["package"]}


def inspect_candidate(
    writer: StateWriter, attempt: Ids, context: PrecheckContext, result: PreparedCandidate, control: Control,
) -> JsonObject:
    ids = replace(attempt, step_id=new_id("step"))
    writer.append(make_event(writer.model, K.STEP_STARTED, ids, {
        "step": StepKind.PRECHECK.value, "intent": {"base_commit": BASE, "tree": result.tree},
    }))
    options = PrecheckOptions(str(result.candidate.root), BASE)
    report = run_precheck(prepare_precheck(options, context), context)
    data = report.to_json()
    status, summary = precheck_summary(data)
    ref = writer.artifacts.put_bytes(json.dumps(data, ensure_ascii=False).encode("utf-8"), "precheck.json")
    writer.append(make_event(writer.model, K.STEP_FINISHED, ids, {
        "status": status.value, "summary": summary,
    }, (ref,)))
    paths = tuple(item.path for item in report.changes)
    rules = tuple(sorted({finding.rule for finding in report.findings}))
    check(report.base == report.candidate_head == BASE, "基準のコミットが違います")
    check(report.verdict.value == control.expected, f"{control.scenario} の判定が違います {report.verdict} {rules}")
    check(paths == control.paths and rules == control.rules, f"{control.scenario} の変更・規則が違います {paths} {rules}")
    return {"verdict": report.verdict.value, "paths": list(paths), "rules": list(rules), "seconds": report.seconds}


def trial(writer: StateWriter, context: PrecheckContext, control: Control) -> JsonObject:
    model = writer.model
    worker = FakeWorker(control.scenario)
    run = Ids(new_id("run"))
    writer.append(make_event(model, K.RUN_STARTED, run, {
        "base_commit": BASE, "roadmap": "Worker の対照", "dele_version": __version__,
    }))
    deliveries = worker.deliveries(control.scenario)
    row: JsonObject = {"scenario": control.scenario, "deliveries": len(deliveries)}
    for key in deliveries:
        if task_by_key(model, run.run_id, key):
            continue
        task = replace(run, task_id=new_id("task"))
        writer.append(make_event(model, K.TASK_ADDED, task, {"key": key, "title": control.scenario}))
        writer.append(make_event(model, K.TASK_STARTED, task, {}))
        aid = new_id("att")
        attempt = replace(task, attempt_id=aid)
        writer.append(make_event(model, K.ATTEMPT_STARTED, attempt, {"number": 1}))
        started = time.monotonic()
        with prepare_candidate(
            writer, aid, worker, REQUEST, timeout_seconds=0.05 if control.scenario == "timeout" else 10,
            evaluator=context.evaluator,
        ) as result:
            row["prepare_seconds"] = round(time.monotonic() - started, 3)
            row["patch"] = result.patch.sha256 if result.patch else None
            if isinstance(result, PreparationFailure):
                check(result.reason.value == control.expected, f"{control.scenario} が不合格 {result.reason}")
                row["failure"] = result.reason.value
                reason = result.reason.value
            else:
                writer.artifacts.verify_file(result.patch)
                row["tree"] = result.tree
                row["precheck"] = inspect_candidate(writer, attempt, context, result, control)
                if control.scenario == "correct":
                    again = inspect_candidate(writer, attempt, context, result, control)
                    row["second_precheck_seconds"] = again["seconds"]
                    before = packages(git(context, "show", f"{BASE}:fav/Cargo.lock"))
                    after = packages((result.candidate.root / "fav/Cargo.lock").read_bytes())
                    check(after < before and (len(before), len(after)) == (645, 619), "依存の解決結果が違います")
                    row["packages"] = {"before": len(before), "after": len(after), "added": len(after - before)}
                reason = "precheck_rejected" if control.expected == "reject" else "manual"
        latest = model.latest_step(aid)
        check(latest is not None and latest.kind == StepKind.CLEANUP and latest.state == StepState.SUCCEEDED,
              "掃除の記録がありません")
        check(not any((writer.location.path / "w").iterdir()), "作業ツリーが残っています")
        # 評価と commit は行わない。事前検査が通った試行も passed にしない。
        writer.append(make_event(model, K.ATTEMPT_FINISHED, attempt, {
            "outcome": "aborted" if reason == "manual" else "failed", "reason": reason, "detail": "対照の終了",
        }))
    writer.append(make_event(model, K.RUN_STOPPED, run, {"reason": "manual", "detail": "対照の終了"}))
    row["worker_calls"] = sum(step.kind == StepKind.WORKER for step in model.steps.values() if step.run_id == run.run_id)
    check(row["worker_calls"] == 1, "同じタスクで Worker を再実行しました")
    return row


def main() -> None:
    ensure_utf8_stdio()
    context = default_precheck_context()
    initial = git(context, "worktree", "list", "--porcelain", "-z")
    parent = Path(tempfile.mkdtemp(prefix="dele-controls-")).resolve()
    parent_id = parent.lstat()
    config = load_config(state_dir=str(parent / "state"), config_path=None)
    state = default_state_context()
    location = init_store(config, state).location
    store_id = location.path.lstat()
    with StateWriter.open(location, state) as writer:
        rows = [trial(writer, context, control) for control in CONTROLS]
        check(rows[0]["tree"] == rows[-1]["tree"], "同じパッチから得た木が違います")
    check(read_state(location) == writer.model, "再生で状態が変わりました")
    report = verify(location)
    check(report.ok and report.temporary == report.unreferenced == 0, "状態の検査に失敗しました")
    check(initial == git(context, "worktree", "list", "--porcelain", "-z"), "作業ツリーの一覧が変わりました")
    output: JsonObject = {
        "base": BASE, "dele_version": __version__, "python": platform.python_version(), "system": platform.system(),
        "git": git(context, "--version").decode("utf-8").strip(),
        "controls": [item for item in rows], "events": writer.model.last_seq, "verified": True,
        "worktrees_unchanged": True,
    }
    check(
        os.path.samestat(parent_id, parent.lstat()) and os.path.samestat(store_id, location.path.lstat())
        and open_location(config, state) == location and not any((location.path / "w").iterdir()),
        "一時ストアが変わりました",
    )
    shutil.rmtree(location.path)
    parent.rmdir()
    print(json.dumps(output, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
