"""終了済みの v0.9.0 の記録を照合する。再開、推論、評価、Git への保存を行わない。"""

import argparse
import hashlib
import io
import json
from pathlib import Path
from typing import cast

from dele.config import load_config
from dele.controller.publish import candidate_ref, check_saved, read_candidate_ref
from dele.controller.result import check_result_sections
from dele.controller.task import ROADMAP, Control, default_control
from dele.evaluator.model import JsonObject, JsonValue
from dele.resources.budget import policy as budget_policy
from dele.resources.isolation import ISOLATION
from dele.resources.readiness import MIN_GPU_MIB
from dele.state.artifacts import ArtifactStore
from dele.state.location import StateLocation, default_state_context, open_location
from dele.state.machine import StepRecord
from dele.state.model import ArtifactRef, AttemptState, EventKind, FailReason, RunState, StepKind, StepState, precheck_summary
from dele.state.store import read_events, read_state, verify
from dele.worker.dependencies import LOCK, MANIFEST, MODEL
from dele.worker.model import artifact_bytes, validate_timeout
from dele.worker.worktree import relative_path


def check(condition: bool, label: str) -> None:
    if not condition:
        raise ValueError(f"照合失敗（{label}）")


def contents(store: ArtifactStore, ref: ArtifactRef) -> bytes:
    # ストア全体の検査から実際に読むまでの間に、同じ大きさの別の内容に変わっていないことを確かめる。
    output = io.BytesIO()
    store.copy_verified(ref, output)
    return output.getvalue()


def document(store: ArtifactStore, ref: ArtifactRef) -> JsonObject:
    value = cast(JsonValue, json.loads(contents(store, ref).decode("utf-8")))
    if not isinstance(value, dict):
        raise ValueError("成果物の形式が不正です")
    return value


def check_absent(path: Path, label: str) -> None:
    try:
        path.lstat()
    except FileNotFoundError:
        return
    raise ValueError(f"照合失敗（{label}が残っています）")


def check_cleanup(control: Control, location: StateLocation, steps: dict[StepKind, StepRecord]) -> str:
    creation = steps.get(StepKind.WORKTREE)
    if creation is None:
        return "none"
    cleanup = steps[StepKind.CLEANUP]
    path = relative_path(creation.step_id)
    check(cleanup.state == StepState.SUCCEEDED and creation.intent.get("path") == path == cleanup.intent.get("path"),
          "作業ツリーの掃除")
    check_absent(location.path / path, "作業ツリー")
    check_absent(control.evaluator.common_dir / "worktrees" / creation.step_id, "作業ツリーの登録")
    evaluation = steps.get(StepKind.EVALUATE)
    expected = "none"
    if evaluation is not None:
        expected = "retained"
        if evaluation.state in (StepState.SUCCEEDED, StepState.FAILED):
            expected = "removed"
            area = location.path / "e" / evaluation.step_id
            for name in ("target", "tmp"):
                check_absent(area / name, f"評価の {name}")
    check((cleanup.summary or {}).get("temporary") == expected, "一時領域の掃除")
    return expected


def check_precheck(
    control: Control, store: ArtifactStore, step: StepRecord, refs: dict[str, ArtifactRef],
) -> JsonObject:
    if "precheck.json" not in refs:
        check(step.state in (StepState.ABANDONED, StepState.ERROR), "結果がない事前検査")
        return {"state": step.state.value}
    ref = refs["precheck.json"]
    report = document(store, ref)
    check(report.get("base") == report.get("candidate_head") == step.intent.get("base_commit") == control.base,
          "事前検査の基準")
    changes = report.get("changes")
    check(isinstance(changes, list) and len(changes) == 2
          and all({"path": name, "change": "modified"} in changes for name in (LOCK, MANIFEST)), "事前検査の変更先")
    state, summary = precheck_summary(report)
    check((step.state, step.summary) == (state, summary), "事前検査の要約")
    return {"state": state.value, "verdict": summary["verdict"], "notes": summary["notes_total"],
            "reject_rules": summary.get("reject_rules", []), "precheck_sha256": ref.sha256}


def check_evaluation(
    control: Control, store: ArtifactStore, step: StepRecord, refs: dict[str, ArtifactRef],
) -> JsonObject:
    summary = step.summary or {}
    check(step.intent.get("isolation") == ISOLATION, "評価の分離指定")
    if "result.json" not in refs:
        check(step.state in (StepState.ABANDONED, StepState.ERROR), "結果がない評価")
        return {"state": step.state.value}
    ref = refs["result.json"]
    data = document(store, ref)
    origin = data["evaluator"]
    code = summary.get("exit_code")
    if (not isinstance(origin, dict) or origin.get("commit") != control.commit or origin.get("dirty") != []
            or origin.get("baseline_commit") != control.base or type(code) is not int):
        raise ValueError("評価器と基準を確認できません")
    verdict, measured, logs = check_result_sections(data, code, isolated=True)
    check(summary.get("result") == ref.sha256 and logs <= refs.keys(), "評価結果とログ")
    check(all(summary.get(k) == v for k, v in measured.items()), "評価の要約")
    check(summary.get("tree") == step.intent.get("tree"), "評価した木")
    return {
        "state": step.state.value, "verdict": verdict.value, "isolation": measured["isolation"],
        "gates": measured["gates"], "unverified_gates": measured["unverified_gates"],
        "crates": measured["crates"], "logs": len(logs), "result_sha256": ref.sha256,
        "watched_failures": measured["watched_failures"],
    }


def inspect_run(control: Control, location: StateLocation, rid: str) -> JsonObject:
    check(verify(location).ok, "状態ストア")
    model = read_state(location)
    run = model.runs[rid]
    check(run.state != RunState.RUNNING, "実行の終了")
    control.check(run)
    last, records = read_events(location)
    check(last == model.last_seq, "確認中に記録が変わりました")
    events = [e for e in records if e.run_id == rid]
    store = ArtifactStore(location)
    policy, = events[0].artifacts
    settings = document(store, policy)
    timeout = settings.get("worker_timeout_seconds")
    if not isinstance(timeout, (int, float)):
        raise ValueError("Worker の期限を確認できません")
    validate_timeout(timeout)
    check(policy.name == "resources.json" and settings.get("worker") == "ollama"
          and settings.get("model_id") == MODEL and settings.get("isolation") == ISOLATION
          and all(settings.get(k) == v for k, v in budget_policy().items()), "Ollama の実行条件")
    ref = read_candidate_ref(control.repo, candidate_ref(rid))
    check((ref is not None) == (run.state == RunState.COMPLETED), "保存の有無")
    previous: FailReason | None = None
    identity: tuple[JsonValue, JsonValue] | None = None
    rows: list[JsonValue] = []
    for a in sorted((a for a in model.attempts.values() if a.run_id == rid), key=lambda a: a.number):
        steps = {s.kind: s for s in model.steps.values() if s.attempt_id == a.attempt_id}
        starts = {e.step_id: e for e in events if e.attempt_id == a.attempt_id and e.kind == EventKind.STEP_STARTED}
        outputs = {e.step_id: {r.name: r for r in e.artifacts} for e in events
                   if e.attempt_id == a.attempt_id and e.kind == EventKind.STEP_FINISHED}
        report = outputs[steps[StepKind.REPORT].step_id]["report.md"]
        check((steps[StepKind.REPORT].summary or {}).get("report") == report.sha256, "報告")
        row: JsonObject = {"number": a.number, "outcome": a.state.value, "reason": a.reason, "report_sha256": report.sha256}
        row["temporary"] = check_cleanup(control, location, steps)
        if worker := steps.get(StepKind.WORKER):
            request, = starts[worker.step_id].artifacts
            expected = control.dependencies().request(ROADMAP, control.task_text(), previous)
            check(request.name == "worker-request.json" and worker.intent.get("request") == request.sha256
                  and contents(store, request) == artifact_bytes(expected), "開始時の指示と再試行の入力")
            current = worker.intent.get("model_digest"), worker.intent.get("server_version")
            free = worker.intent.get("gpu_free_mib")
            check(worker.intent.get("worker") == "ollama" and worker.intent.get("model_id") == MODEL
                  and worker.intent.get("timeout_seconds") == timeout and type(free) is int and free >= MIN_GPU_MIB
                  and all(isinstance(v, str) and v for v in current) and (identity is None or current == identity),
                  "推論先の固定")
            identity = current
            row["request_sha256"] = request.sha256
            saved = outputs.get(worker.step_id, {})
            summary = worker.summary or {}
            if "worker-response.json" in saved:
                response = saved["worker-response.json"]
                answer = document(store, response)
                text = answer.get("text")
                if not isinstance(text, str) or summary.get("response") != response.sha256:
                    raise ValueError("返答を確認できません")
                check((answer.get("model_digest"), answer.get("server_version")) == current
                      and (summary.get("model_digest"), summary.get("server_version")) == current
                      and summary.get("worker") == "ollama" and summary.get("model_id") == MODEL, "返答のモデル")
                row.update(response_sha256=response.sha256, partial=summary.get("partial", False))
                for field in ("input_tokens", "output_tokens"):
                    count = answer.get(field)
                    check(count == summary.get(field) and (count is None or type(count) is int), "トークン数")
                    if count is not None:
                        row[field] = count
                if patch := saved.get("candidate.patch"):
                    before, size, after = (summary.get(k) for k in ("gpu_free_mib", "size_vram", "gpu_free_after_mib"))
                    check(type(before) is int and before >= MIN_GPU_MIB and type(size) is int and size > 0
                          and summary.get("released") is True and type(after) is int and after >= MIN_GPU_MIB, "GPU の利用と解放")
                    check(summary.get("patch") == patch.sha256 == hashlib.sha256(text.encode()).hexdigest()
                          and not summary.get("partial"), "パッチの全文")
                    row["patch_sha256"] = patch.sha256
            check((worker.state == StepState.SUCCEEDED) == ("patch_sha256" in row), "パッチの確定")
            if applied := steps.get(StepKind.APPLY):
                check("patch_sha256" in row and applied.intent.get("patch") == row["patch_sha256"], "適用対象")
        if precheck := steps.get(StepKind.PRECHECK):
            check((steps[StepKind.APPLY].summary or {}).get("tree") == precheck.intent.get("tree"), "適用と事前検査の木")
            row["precheck"] = check_precheck(control, store, precheck, outputs.get(precheck.step_id, {}))
        if evaluation := steps.get(StepKind.EVALUATE):
            check((steps[StepKind.APPLY].summary or {}).get("tree") == evaluation.intent.get("tree"), "適用と評価の木")
            row["evaluation"] = check_evaluation(control, store, evaluation, outputs.get(evaluation.step_id, {}))
        if a.state == AttemptState.PASSED:
            check_saved(control, steps[StepKind.COMMIT])
        rows.append(row)
        previous = a.reason if isinstance(a.reason, FailReason) else None
    return {
        "run_id": rid, "dele": run.dele_version, "base_commit": control.base, "evaluator_commit": control.commit,
        "state": run.state.value, "stop_reason": run.stop_reason, "events": len(events),
        "attempts": rows, "candidate_commit": ref,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--state-dir", required=True)
    parser.add_argument("run_id")
    args = parser.parse_args()
    location = open_location(load_config(state_dir=args.state_dir, config_path=None), default_state_context())
    data = inspect_run(default_control(location), location, args.run_id)
    print(json.dumps(data, ensure_ascii=False, allow_nan=False, indent=2))


if __name__ == "__main__":
    main()
