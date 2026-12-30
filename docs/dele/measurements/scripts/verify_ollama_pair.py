"""同じ評価器での基準計測と Ollama の実行を照合する。推論、再開、書き込みは行わない。

終了コード 0 は合否と報告の対応を確認できた場合。実機での実行や版の完成は人が確認する。
"""

import argparse
import json
import re
import sys
from typing import cast

from verify_ollama_run import check, contents, inspect_run

from dele import __version__
from dele.config import load_config
from dele.controller.outcome import decide
from dele.controller.result import check_result_sections
from dele.controller.task import BASE_CRATES, TASK_KEY, Control, default_control
from dele.evaluator.model import SCHEMA, JsonObject, JsonValue
from dele.paths import overlaps
from dele.resources.budget import MAX_FAILURES
from dele.state.artifacts import ArtifactStore
from dele.state.location import StateLocation, check_directory, check_file, default_state_context, open_location
from dele.state.machine import task_by_key
from dele.state.model import (
    MAX_ARTIFACT_SIZE, ArtifactRef, AttemptState, RunState, StepKind, StopReason, TaskState, validate_name,
)
from dele.state.store import read_events, read_state, verify


def unique_object(items: list[tuple[str, JsonValue]]) -> JsonObject:
    obj = dict(items)
    check(len(items) == len(obj), "JSON の重複キー")
    return obj


def object_value(value: JsonValue) -> JsonObject:
    if not isinstance(value, dict):
        raise ValueError("JSON のオブジェクトが必要です")
    return value


def decode(body: bytes) -> JsonObject:
    return object_value(cast(JsonValue, json.loads(body.decode("utf-8"), object_pairs_hook=unique_object)))


def baseline_artifacts(store: ArtifactStore, items: JsonValue) -> dict[str, ArtifactRef]:
    if not isinstance(items, list):
        raise ValueError("基準の成果物一覧がありません")
    refs: dict[str, ArtifactRef] = {}
    for item in items:
        row = object_value(item)
        name, digest, size = row.get("name"), row.get("sha256"), row.get("size")
        if not isinstance(name, str) or not isinstance(digest, str) or type(size) is not int:
            raise ValueError("基準の成果物の形式が不正です")
        validate_name(name)
        check(name not in refs and 0 <= size <= MAX_ARTIFACT_SIZE, "基準の成果物の名前と大きさ")
        ref = ArtifactRef(digest, size, name)
        store.verify_file(ref)
        refs[name] = ref
    return refs


def inspect_baseline(control: Control, location: StateLocation) -> JsonObject:
    # このストアにはイベントがない。成果物との対応は計測時の baseline.json から確認する。
    check(verify(location).ok and not read_state(location).last_seq, "計測専用ストア")
    parent = location.path / "e"
    check(check_directory(parent), "基準の計測先")
    area, = parent.iterdir()
    check(bool(re.fullmatch(r"step-[0-9a-f]{32}", area.name)) and check_directory(area), "基準の計測 ID")
    manifest = area / "baseline.json"
    info = check_file(manifest)
    check(info is not None and info.st_size <= 1024**2, "基準の対応表")
    record = decode(manifest.read_bytes())
    check(record.get("evaluation") == area.name and record.get("base_commit") == control.base
          and record.get("evaluator_commit") == control.commit, "基準と評価器の固定")
    store = ArtifactStore(location)
    refs = baseline_artifacts(store, record.get("artifacts"))
    result = refs["result.json"]
    check(result.size <= 8 * 1024**2 and check_directory(area / "out"), "基準の評価結果")
    original = area / "out" / "result.json"
    info = check_file(original)
    body = contents(store, result)
    check(info is not None and info.st_size == len(body) and original.read_bytes() == body, "基準の結果原本")
    data = decode(body)
    origin, candidate = object_value(data["evaluator"]), object_value(data["candidate"])
    check(data.get("schema") == SCHEMA and data.get("dele_version") == __version__
          and origin.get("commit") == control.commit and origin.get("dirty") == []
          and origin.get("baseline_commit") == candidate.get("commit") == control.base
          and type(candidate.get("changes_before")) is int and candidate["changes_before"] == 0, "変更のない基準")
    _, facts, logs = check_result_sections(data, 0, isolated=True)
    check(logs | {"test-names.txt", "ignored-test-names.txt", "fav-test-names.json", "evaluator.log"} <= refs.keys(),
          "基準のログとテスト一覧")
    keys = ("verdict", "gates", "unverified_gates", "crates", "isolation")
    check(record.get("resource") is None and all(record.get(k) == facts[k] for k in keys) and facts["crates"] == BASE_CRATES
          and facts["target_fresh"] is True, "基準のゲート、パッケージ数と target")
    return {"result_sha256": result.sha256, **{k: facts[k] for k in keys},
            "tests": facts["tests"], "passed": facts["passed"], "ignored": facts["ignored"],
            "test_seconds": facts["test_seconds"], "rebuild_seconds": facts["rebuild_seconds"]}


def inspect_pair(control: Control, baseline: StateLocation, state: StateLocation, rid: str) -> JsonObject:
    check(not overlaps(baseline.path, state.path) and baseline.store_id != state.store_id, "独立した二つの置き場")
    reference = inspect_baseline(control, baseline)
    model = read_state(state)
    run = model.runs[rid]
    task = task_by_key(model, rid, TASK_KEY)
    audit = inspect_run(control, state, rid)
    last, events = read_events(state)
    check(last == model.last_seq and all(t == task for t in model.tasks.values() if t.run_id == rid),
          "同じ記録の 1 タスク")
    # 中断の前に確定した個々の不合格は audit に保つ。実行が終了しただけでは合否としない。
    outcome: AttemptState | None = None
    if task and task.state == TaskState.PASSED and run.state == RunState.COMPLETED:
        outcome = AttemptState.PASSED
    if task and task.state == TaskState.NEEDS_HUMAN and run.stop_reason == StopReason.NEEDS_HUMAN:
        outcome = AttemptState.FAILED
    report: str | None = None
    if outcome and task:
        attempt = model.latest_attempt(task.task_id)
        if not attempt or attempt.state != outcome:
            raise ValueError("タスクと最後の試行の合否が一致しません")
        steps = {s.kind: s for s in model.steps.values() if s.attempt_id == attempt.attempt_id}
        decision = decide(list(steps.values()))
        check((decision.state, decision.reason) == (attempt.state, attempt.reason), "確定した段と試行の結果")
        digest = steps[StepKind.WORKER].intent["request"]
        ref, = (a for e in events if e.seq == steps[StepKind.REPORT].seq for a in e.artifacts if a.name == "report.md")
        text = contents(ArtifactStore(state), ref).decode("utf-8")
        label = "合格" if outcome == AttemptState.PASSED else "不合格"
        check(isinstance(digest, str) and digest in text and f"**{label}**" in text
              and all(value in text for value in (rid, attempt.attempt_id, control.base, control.commit)), "報告と最終試行")
        if outcome == AttemptState.PASSED:
            evaluation = steps[StepKind.EVALUATE].summary or {}
            count, commit = evaluation.get("crates"), audit["candidate_commit"]
            check(evaluation.get("verdict") == "pass" and type(count) is int and 0 < count < BASE_CRATES
                  and isinstance(commit, str) and commit in text, "合格候補の目標と報告")
        else:
            failures = sum(a.run_id == rid and a.state == AttemptState.FAILED for a in model.attempts.values())
            check(failures > MAX_FAILURES and attempt.reason is not None and attempt.reason.value in text,
                  "不合格の回数と報告の理由")
        report = ref.sha256
    return {"task_outcome": outcome, "report_sha256": report, "baseline": reference, "run": audit}


def location(path: str) -> StateLocation:
    return open_location(load_config(state_dir=path, config_path=None), default_state_context())


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--baseline-dir", required=True)
    parser.add_argument("--state-dir", required=True)
    parser.add_argument("run_id")
    args = parser.parse_args()
    try:
        state = location(args.state_dir)
        data = inspect_pair(default_control(state), location(args.baseline_dir), state, args.run_id)
        print(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False))
        return 0 if data["task_outcome"] else 3
    except Exception as error:
        print(f"基準と実行を照合できません（{type(error).__name__}）。元の記録を保全してください。", file=sys.stderr)
        return 3


if __name__ == "__main__":
    raise SystemExit(main())
