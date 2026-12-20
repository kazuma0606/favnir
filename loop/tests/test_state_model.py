"""状態ストアのイベント、遷移と当て直し（ADR-005 §3・§4・§7）。"""

import uuid
from copy import deepcopy
from dataclasses import replace
from itertools import islice

import pytest
from state_gen import Generator, STEPS, step_result

from dele.state import machine
from dele.evaluator.model import JsonObject, JsonValue
from dele.precheck.model import RULES, Finding, Verdict
from dele.precheck.run import PrecheckResult
from dele.state.model import (
    ArtifactRef, AttemptState, DuplicateTaskKey, Event, EventError, EventKind as K, Ids, StepKind as S,
    StepState as Status, StoredEvent, TaskState, TransitionError,
    canonical_json, new_id, precheck_summary, validate_event,
)

BASE: JsonObject = {"base_commit": "a" * 40, "roadmap": "課題", "dele_version": "0.4.0"}
RUN = Event("run-a", kind=K.RUN_STARTED, event_id="run-a:started", payload=BASE)
REF = ArtifactRef("c" * 64, 5, "precheck.json")
PASS: JsonObject = {"verdict": "pass", "notes": [], "notes_total": 0}


def finish(status: str, summary: JsonObject, refs: tuple[ArtifactRef, ...] = ()) -> Event:
    return Event("run-a", "task-a", "att-a", "step-a", event_id="step-a:finished", kind=K.STEP_FINISHED,
                 payload={"status": status, "summary": summary}, artifacts=refs)


def test_new_id_and_id_shape() -> None:
    generated = new_id("run")
    assert generated.startswith("run-") and uuid.UUID(hex=generated[4:]).version == 7
    assert generated != new_id("run")
    for bad in ("task-a", "run-", "run--a", "run-A", "run-a\n", "run-" + "x" * 65):
        with pytest.raises(EventError, match="run の ID"):
            validate_event(replace(RUN, run_id=bad), rules=None)
    with pytest.raises(EventError, match="不要"):
        validate_event(replace(RUN, task_id="task-a"), rules=None)
    with pytest.raises(EventError, match="task の ID"):
        validate_event(replace(RUN, kind=K.TASK_STARTED), rules=None)


def test_payload_mandatory_and_optional() -> None:
    assert validate_event(RUN, rules=None) == canonical_json(BASE)
    validate_event(replace(RUN, payload={**BASE, "evaluator_commit": "1" * 40}), rules=None)
    for bad in ("", "x" * 51, "x\t"):
        with pytest.raises(EventError, match="dele_version"):
            validate_event(replace(RUN, payload={**BASE, "dele_version": bad}), rules=None)
    with pytest.raises(EventError, match="base_commit"):
        validate_event(replace(RUN, payload={**BASE, "base_commit": "A" * 40}), rules=None)
    with pytest.raises(EventError, match="evaluator_commit"):
        validate_event(replace(RUN, payload={**BASE, "evaluator_commit": None}), rules=None)
    with pytest.raises(EventError, match="不足.*dele_version"):
        validate_event(replace(RUN, payload={"base_commit": "1" * 40, "roadmap": ""}), rules=None)
    with pytest.raises(EventError, match="余分.*typo"):
        validate_event(replace(RUN, payload={**BASE, "typo": 1}), rules=None)


@pytest.mark.parametrize("number", [True, False, None, 1.0, 0, -1, "1"])
def test_attempt_number_is_positive_int(number: JsonValue) -> None:
    event = Event("run-a", "task-a", "att-a", kind=K.ATTEMPT_STARTED, event_id="att-a:started", payload={"number": number})
    with pytest.raises(EventError, match="number"):
        validate_event(event, rules=None)


def test_key_and_detail_have_different_limits() -> None:
    for key in ("", "x\r", "\x80", "x" * 201):
        with pytest.raises(EventError, match="key"):
            validate_event(Event("run-a", "task-a", kind=K.TASK_ADDED, event_id="task-a:added",
                                 payload={"key": key, "title": ""}), rules=None)
    event = replace(RUN, kind=K.RUN_RESUMED, payload={"detail": "あ\n" * 1000})
    validate_event(event, rules=None)
    with pytest.raises(EventError, match="detail"):
        validate_event(replace(event, payload={"detail": "a" * 2001}), rules=None)


@pytest.mark.parametrize(("outcome", "reason"), [
    ("running", None), ("failed", "manual"), ("aborted", "no_change"), ("passed", "timeout"),
])
def test_reason_must_match_outcome(outcome: str, reason: str | None) -> None:
    event = Event("run-a", "task-a", "att-a", kind=K.ATTEMPT_FINISHED, event_id="att-a:finished",
                  payload={"outcome": outcome, "reason": reason, "detail": ""})
    with pytest.raises(EventError, match="reason"):
        validate_event(event, rules=None)


@pytest.mark.parametrize(("value", "message"), [
    (2**63, "64 ビット"), (-2**63 - 1, "64 ビット"), (float("nan"), "有限"), (float("-inf"), "有限"),
    ("\ud800", "サロゲート"), ({"\udfff": 0}, "サロゲート"), ("あ" * 22000, "64 KiB"),
])
def test_reject_invalid_json(value: JsonValue, message: str) -> None:
    with pytest.raises(EventError, match=message):
        canonical_json({"v": value})


def test_json_limits_and_order() -> None:
    nested: JsonValue = [True, False, None, 0.1, -(2**63), 2**63 - 1]
    for _ in range(30):
        nested = [nested]
    canonical_json({"v": nested})
    with pytest.raises(EventError, match="32 段"):
        canonical_json({"v": [nested]})
    assert len(canonical_json({"v": "a" * (65536 - 8)})) == 65536
    assert canonical_json({"b": 1, "a": "文字"}) == canonical_json({"a": "文字", "b": 1}) == '{"a":"文字","b":1}'


def test_summary_from_real_precheck_schema() -> None:
    findings = (Finding("P1", "loop", ""), Finding("P1", "loop/test", ""), Finding("R1", "設定", ""))
    findings += (Finding("N1", "\x1b[0m" + "a" * 200, "\n" + "あ" * 400),) * 22
    report = PrecheckResult(Verdict.REJECT, "base", "head", (), findings, 0, 0, 1, 0).to_json()
    status, summary = precheck_summary(report)
    assert status == Status.FAILED
    assert summary == {
        "verdict": "reject", "reject_rules": ["P1", "R1"], "notes_total": 22,
        "notes": [{"rule": "N1", "path": r"\x1b[0m" + "a" * 193, "detail": r"\n" + "あ" * 398}] * 20,
    }
    validate_event(finish(status, summary, (REF,)), rules=RULES, step_kind=S.PRECHECK)
    with pytest.raises(EventError, match="schema"):
        precheck_summary({**report, "schema": "dele.precheck/1"})
    with pytest.raises(EventError, match="verdict"):
        precheck_summary({**report, "verdict": "pass"})


def test_rules_only_checked_on_append() -> None:
    note: JsonObject = {"rule": "P1", "path": "x", "detail": ""}
    event = finish("succeeded", {**PASS, "notes": [note], "notes_total": 1}, (REF,))
    with pytest.raises(EventError, match="P1 は note"):
        validate_event(event, rules=RULES, step_kind=S.PRECHECK)
    validate_event(event, rules=None, step_kind=S.PRECHECK)
    bad: JsonObject = {"verdict": "reject", "reject_rules": ["N3"]}
    with pytest.raises(EventError, match="N3 は reject"):
        validate_event(finish("failed", {**PASS, **bad}, (REF,)), rules=RULES, step_kind=S.PRECHECK)


@pytest.mark.parametrize(("event", "message"), [
    (finish("succeeded", PASS), "precheck.json"),
    (finish("succeeded", PASS, (REF, REF)), "precheck.json"),
    (finish("succeeded", {**PASS, "verdict": "reject"}, (REF,)), "verdict"),
    (finish("succeeded", {**PASS, "notes_total": True}, (REF,)), "notes_total"),
    (finish("succeeded", {**PASS, "notes": [{}]}, (REF,)), "notes_total"),
    (finish("succeeded", {**PASS, "notes": [None for _ in range(21)], "notes_total": 21}, (REF,)), "20 件"),
    (finish("failed", {**PASS, "verdict": "reject", "reject_rules": []}, (REF,)), "reject_rules"),
    (finish("failed", {**PASS, "verdict": "reject", "reject_rules": ["R1", "P1"]}, (REF,)), "昇順"),
    (finish("failed", {**PASS, "verdict": "reject", "reject_rules": ["P1", "P1"]}, (REF,)), "重複"),
    (finish("error", PASS), "余分"),
    (finish("abandoned", {}), "status"),
])
def test_invalid_precheck_summary(event: Event, message: str) -> None:
    with pytest.raises(EventError, match=message):
        validate_event(event, rules=None, step_kind=S.PRECHECK)


@pytest.mark.parametrize(("status", "verdict"), [("succeeded", "pass"), ("failed", "fail"), ("error", "error")])
def test_eval_status(status: str, verdict: str) -> None:
    validate_event(finish(status, {"verdict": verdict, "new": 42}), rules=None, step_kind=S.EVALUATE)
    for bad in ("pass", "fail", "error", None):
        if bad != verdict:
            with pytest.raises(EventError, match="verdict"):
                validate_event(finish(status, {"verdict": bad}), rules=None, step_kind=S.EVALUATE)


R = Ids("run-a")
T = Ids("run-a", "task-a")
A = Ids("run-a", "task-a", "att-a")
B = Ids("run-a", "task-a", "att-b")
D: JsonObject = {"detail": "テスト"}
STOP: JsonObject = {"reason": "manual", **D}
TASK: JsonObject = {"key": "T1", "title": "試験"}
WHEN = "2026-12-20T00:00:00.000Z"


class Flow:
    """テストの操作はすべてイベントで行う。状態を直接作らない。"""

    def __init__(self) -> None:
        self.model = machine.StateModel()
        self.events: list[StoredEvent] = []

    def apply(self, event: Event) -> Event:
        validate_event(event, rules=RULES, step_kind=self.model.step_kind(event.step_id))
        changes = machine.plan(self.model, event, recorded_at=WHEN)
        seq = len(self.events) + 1
        machine.commit(self.model, changes, seq)
        self.events.append(StoredEvent(event.run_id, event.task_id, event.attempt_id, event.step_id,
                                       event_id=event.event_id, kind=event.kind, payload=event.payload,
                                       artifacts=event.artifacts, seq=seq, recorded_at=WHEN))
        return event

    def add(self, kind: K, ids: Ids, data: JsonObject | None = None) -> Event:
        return self.apply(machine.make_event(self.model, kind, ids, data or {}))

    def reject(self, kind: K, ids: Ids, data: JsonObject, message: str, rule: str | None = None) -> None:
        before = deepcopy(self.model)
        with pytest.raises(TransitionError, match=message) as caught:
            self.add(kind, ids, data)
        assert caught.value.rule == (rule or kind.value)
        assert self.model == before

    def step(self, kind: S, status: Status = Status.SUCCEEDED, attempt: Ids = A) -> Ids:
        ids = replace(attempt, step_id=f"step-{len(self.model.steps)}")
        self.add(K.STEP_STARTED, ids, {"step": kind, "intent": {}})
        if status == Status.ABANDONED:
            self.add(K.STEP_ABANDONED, ids, D)
        elif status != Status.OPEN:
            payload, refs = step_result(kind, status)
            self.apply(machine.make_event(self.model, K.STEP_FINISHED, ids, payload, refs))
        return ids


def attempt() -> Flow:
    flow = Flow()
    flow.apply(RUN)
    flow.add(K.TASK_ADDED, T, TASK)
    flow.add(K.TASK_STARTED, T)
    flow.add(K.ATTEMPT_STARTED, A, {"number": 1})
    return flow


def outcome(value: str) -> JsonObject:
    reason = {"passed": None, "failed": "gate_failed", "aborted": "manual"}[value]
    return {"outcome": value, "reason": reason, "detail": ""}


def test_run_preconditions_and_repeated_stop() -> None:
    flow = Flow()
    other = Ids("run-b")
    flow.reject(K.RUN_STOPPED, R, STOP, "run がありません")
    flow.apply(RUN)
    flow.reject(K.RUN_STARTED, R, BASE, "既に")
    flow.reject(K.RUN_STARTED, other, BASE, "実行中の run")
    flow.reject(K.RUN_RESUMED, R, D, "停止中")
    flow.add(K.RUN_STOPPED, R, STOP)
    flow.reject(K.RUN_STOPPED, R, STOP, "実行中では")
    flow.reject(K.RUN_COMPLETED, R, {}, "実行中では")
    flow.reject(K.TASK_ADDED, T, TASK, "実行中では")
    flow.add(K.RUN_STARTED, other, BASE)
    flow.reject(K.RUN_RESUMED, R, D, "実行中の run")
    flow.add(K.RUN_COMPLETED, other)
    flow.add(K.RUN_RESUMED, R, D)
    assert flow.add(K.RUN_STOPPED, R, STOP).event_id == "run-a:stopped:2"
    assert flow.add(K.RUN_RESUMED, R, D).event_id == "run-a:resumed:2"
    flow.add(K.RUN_COMPLETED, R)
    flow.reject(K.RUN_RESUMED, R, D, "停止中")
    assert machine.replay(flow.events) == flow.model


def test_task_preconditions_and_key_scope() -> None:
    flow = Flow()
    other = Ids("run-a", "task-b")
    flow.reject(K.TASK_ADDED, T, TASK, "run がありません")
    flow.apply(RUN)
    assert machine.task_by_key(flow.model, "run-a", "T1") is None
    flow.add(K.TASK_ADDED, T, TASK)
    flow.reject(K.TASK_ADDED, T, TASK, "既に")
    with pytest.raises(DuplicateTaskKey) as exc:
        flow.add(K.TASK_ADDED, other, TASK)
    assert exc.value.task_id == T.task_id
    assert machine.task_by_key(flow.model, "run-a", "T1") == flow.model.tasks["task-a"]
    flow.reject(K.TASK_STARTED, other, {}, "この run に task")
    flow.add(K.TASK_ADDED, other, {**TASK, "key": "T2"})
    flow.reject(K.TASK_ESCALATED, T, D, "進行中では")
    flow.reject(K.TASK_PASSED, T, {}, "進行中では")
    flow.reject(K.ATTEMPT_STARTED, A, {"number": 1}, "進行中では")
    flow.reject(K.RUN_COMPLETED, R, {}, "未完了")
    flow.add(K.RUN_STOPPED, R, STOP)
    flow.reject(K.TASK_STARTED, T, {}, "実行中では")
    flow.add(K.RUN_STARTED, Ids("run-b"), BASE)
    flow.reject(K.TASK_STARTED, Ids("run-b", "task-a"), {}, "この run に task")
    flow.add(K.TASK_ADDED, Ids("run-b", "task-c"), TASK)
    flow.add(K.RUN_STOPPED, Ids("run-b"), STOP)
    flow.add(K.RUN_RESUMED, R, D)
    flow.add(K.TASK_STARTED, T)
    flow.reject(K.TASK_STARTED, other, {}, "進行中の task")
    flow.reject(K.TASK_STARTED, T, {}, "pending")
    flow.reject(K.TASK_REOPENED, T, D, "判断待ち")
    flow.reject(K.TASK_PASSED, T, {}, "合格していません")
    flow.reject(K.RUN_COMPLETED, R, {}, "未完了")
    for count in (1, 2):
        assert flow.add(K.TASK_ESCALATED, T, D).event_id == f"task-a:escalated:{count}"
        flow.reject(K.RUN_COMPLETED, R, {}, "未完了")
        assert flow.add(K.TASK_REOPENED, T, D).event_id == f"task-a:reopened:{count}"
        assert flow.add(K.TASK_STARTED, T).event_id == f"task-a:started:{count + 1}"
    assert machine.replay(flow.events) == flow.model


def test_running_and_finished_attempt_guards() -> None:
    flow = attempt()
    flow.reject(K.RUN_STOPPED, R, STOP, "実行中の attempt")
    flow.reject(K.TASK_ESCALATED, T, D, "実行中の attempt")
    flow.reject(K.TASK_PASSED, T, {}, "実行中の attempt")
    flow.reject(K.ATTEMPT_STARTED, B, {"number": 2}, "実行中の attempt")
    flow.reject(K.ATTEMPT_FINISHED, B, outcome("failed"), "この task に attempt")
    flow.add(K.ATTEMPT_FINISHED, A, outcome("failed"))
    flow.reject(K.ATTEMPT_FINISHED, A, outcome("failed"), "実行中では")
    flow.reject(K.TASK_PASSED, T, {}, "合格していません")
    flow.add(K.RUN_STOPPED, R, STOP)
    flow.reject(K.ATTEMPT_STARTED, B, {"number": 2}, "run が実行中では")
    flow.add(K.RUN_RESUMED, R, D)
    flow.reject(K.ATTEMPT_STARTED, B, {"number": 3}, "番号")
    flow.reject(K.ATTEMPT_STARTED, A, {"number": 2}, "既に")
    flow.add(K.ATTEMPT_STARTED, B, {"number": 2})
    for step in STEPS:
        flow.step(step, attempt=B)
    flow.add(K.ATTEMPT_FINISHED, B, outcome("passed"))
    flow.reject(K.TASK_ESCALATED, T, D, "既に合格")
    flow.reject(K.ATTEMPT_STARTED, replace(B, attempt_id="att-c"), {"number": 3}, "既に合格")
    flow.add(K.TASK_PASSED, T)
    flow.add(K.RUN_COMPLETED, R)
    assert machine.replay(flow.events) == flow.model


def test_step_parent_and_open_guards() -> None:
    flow = attempt()
    ids = flow.step(S.WORKER, Status.OPEN)
    start: JsonObject = {"step": "worker", "intent": {}}
    end: JsonObject = {"status": "succeeded", "summary": {}}
    flow.reject(K.STEP_STARTED, replace(ids, step_id="step-b"), start, "開いた", "open-step")
    flow.reject(K.ATTEMPT_FINISHED, A, outcome("aborted"), "開いた", "open-step")
    flow.add(K.STEP_FINISHED, ids, end)
    flow.reject(K.STEP_STARTED, ids, start, "既に")
    flow.reject(K.STEP_ABANDONED, ids, D, "開いていません")
    flow.reject(K.STEP_FINISHED, ids, end, "開いていません")
    flow.add(K.ATTEMPT_FINISHED, A, outcome("aborted"))
    flow.reject(K.STEP_STARTED, replace(ids, step_id="step-b"), start, "実行中では")
    flow.add(K.ATTEMPT_STARTED, B, {"number": 2})
    flow.reject(K.STEP_FINISHED, replace(ids, attempt_id="att-b"), end, "この attempt に step")


@pytest.mark.parametrize(("history", "next_step", "rule"), [
    ("precheck:failed", S.PRECHECK, "order-1"), ("worker:error", S.WORKER, "order-1"),
    ("apply:abandoned", S.APPLY, "order-1"), ("precheck evaluate:error", S.EVALUATE, "order-1"),
    ("precheck evaluate:failed", S.COMMIT, "order-1"), ("precheck evaluate commit:failed", S.COMMIT, "order-1"),
    ("precheck evaluate", S.EVALUATE, "order-4"), ("precheck evaluate", S.WORKER, "order-4"),
    ("precheck evaluate commit", S.APPLY, "order-4"), ("precheck apply", S.EVALUATE, "order-2"),
    ("", S.EVALUATE, "order-2"), ("precheck cleanup", S.EVALUATE, "order-2"),
    ("precheck", S.COMMIT, "order-3"), ("precheck evaluate report", S.COMMIT, "order-3"),
    ("precheck evaluate commit", S.COMMIT, "order-3"),
])
def test_order(history: str, next_step: S, rule: str) -> None:
    flow = attempt()
    for action in history.split():
        name, _, status = action.partition(":")
        flow.step(S(name), Status(status or "succeeded"))
    flow.reject(K.STEP_STARTED, replace(A, step_id="step-next"), {"step": next_step, "intent": {}}, rule, rule)
    flow.step(S.CLEANUP)
    flow.step(S.REPORT)


@pytest.mark.parametrize(("next_step", "rule"), [(S.EVALUATE, "order-2"), (S.COMMIT, "order-3")])
def test_previous_attempt_does_not_qualify(next_step: S, rule: str) -> None:
    flow = attempt()
    flow.step(S.PRECHECK)
    if next_step == S.COMMIT:
        flow.step(S.EVALUATE)
    flow.add(K.ATTEMPT_FINISHED, A, outcome("aborted"))
    flow.add(K.ATTEMPT_STARTED, B, {"number": 2})
    flow.reject(K.STEP_STARTED, replace(B, step_id="step-b"), {"step": next_step, "intent": {}}, rule, rule)


@pytest.mark.parametrize("cleanup", [Status.FAILED, Status.SUCCEEDED])
def test_only_commit_success_allows_and_requires_pass(cleanup: Status) -> None:
    flow = attempt()
    for kind in STEPS:
        flow.step(kind)
    flow.step(S.CLEANUP, cleanup)
    if cleanup == Status.SUCCEEDED:
        flow.step(S.REPORT)
    for value in ("failed", "aborted"):
        flow.reject(K.ATTEMPT_FINISHED, A, outcome(value), "成功後", "close-commit")
    flow.add(K.ATTEMPT_FINISHED, A, outcome("passed"))
    assert machine.notes_for_run(flow.model, "run-a", accepted_only=True)[0].rule == "N1"


@pytest.mark.parametrize("last", [S.EVALUATE, S.COMMIT])
@pytest.mark.parametrize("status", [Status.FAILED, Status.ERROR, Status.ABANDONED, Status.SUCCEEDED])
def test_closing_without_successful_commit(last: S, status: Status) -> None:
    flow = attempt()
    flow.step(S.PRECHECK)
    if last == S.COMMIT:
        flow.step(S.EVALUATE)
    flow.step(last, status)
    flow.step(S.CLEANUP)
    if status == Status.FAILED:
        for value in ("passed", "aborted"):
            flow.reject(K.ATTEMPT_FINISHED, A, outcome(value), "不合格", "close-failed")
        flow.add(K.ATTEMPT_FINISHED, A, outcome("failed"))
    elif last == S.COMMIT and status == Status.SUCCEEDED:
        flow.add(K.ATTEMPT_FINISHED, A, outcome("passed"))
    else:
        flow.reject(K.ATTEMPT_FINISHED, A, outcome("passed"), "コミット", "close-passed")
        for value in ("aborted", "failed"):
            deepcopy(flow).add(K.ATTEMPT_FINISHED, A, outcome(value))


def test_event_id_and_first_unreplayable_event() -> None:
    flow = attempt()
    with pytest.raises(EventError, match="event_id"):
        flow.apply(replace(finish("succeeded", {}), event_id="forged"))
    flow.events[2] = replace(flow.events[2], event_id="task-a:started:2")
    with pytest.raises(machine.StateCorrupt, match="seq=3.*event_id"):
        machine.replay(flow.events)


def test_generated_recovery_and_replay() -> None:
    flow = Flow()
    for seed in range(80):
        gen = Generator(flow.model, seed)
        for event in gen.recover():
            flow.apply(event)
        for event in islice(gen.events(), 17):
            flow.apply(event)
    assert {e.kind for e in flow.events} == set(K)
    assert {a.state for a in flow.model.attempts.values()} >= {AttemptState.FAILED, AttemptState.ABORTED, AttemptState.PASSED}
    assert machine.replay(flow.events) == flow.model


def test_recovery_of_open_commit_and_post_evaluation_stop() -> None:
    outcomes: set[tuple[Status, AttemptState]] = set()
    for seed in range(40):
        flow = attempt()
        flow.step(S.PRECHECK)
        flow.step(S.EVALUATE)
        sid = flow.step(S.COMMIT, Status.OPEN).step_id
        assert sid
        for event in Generator(flow.model, seed).recover():
            flow.apply(event)
        outcomes.add((flow.model.steps[sid].state, flow.model.attempts["att-a"].state))
    assert outcomes == {
        (Status.SUCCEEDED, AttemptState.PASSED), (Status.ABANDONED, AttemptState.ABORTED),
        (Status.FAILED, AttemptState.FAILED), (Status.ERROR, AttemptState.ABORTED),
    }
    flow = attempt()
    flow.step(S.PRECHECK)
    flow.step(S.EVALUATE)
    for event in Generator(flow.model, 42).recover():
        flow.apply(event)
    assert flow.model.commits == {}
    assert flow.model.attempts["att-a"].reason == "interrupted"


@pytest.mark.parametrize("status", [Status.FAILED, Status.ERROR, Status.OPEN, Status.SUCCEEDED])
def test_recovery_after_evaluation(status: Status) -> None:
    reasons: set[str | None] = set()
    for seed in range(30):
        flow = attempt()
        flow.step(S.PRECHECK)
        flow.step(S.EVALUATE, status)
        if status == Status.SUCCEEDED:
            flow.step(S.COMMIT)
            flow.add(K.ATTEMPT_FINISHED, A, outcome("passed"))
        for event in Generator(flow.model, seed).recover():
            flow.apply(event)
        reasons.add(flow.model.attempts["att-a"].reason)
        if status == Status.SUCCEEDED:
            assert flow.model.tasks["task-a"].state == TaskState.PASSED
    assert reasons == {
        Status.FAILED: {"gate_failed"}, Status.ERROR: {"candidate_error", "environment", "limit"},
        Status.OPEN: {"interrupted"}, Status.SUCCEEDED: {None},
    }[status]
