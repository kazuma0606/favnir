"""追記と再生で共通の遷移（ADR-005 §3）。plan は状態を変えず、commit は I/O を行わない。"""

from collections.abc import Iterable
from copy import deepcopy
from dataclasses import dataclass, field, replace
from typing import cast

from dele.evaluator.model import JsonObject
from dele.state.model import (
    AbortReason, ArtifactRef, AttemptState, DuplicateTaskKey, Event, EventError, EventKind as K,
    FailReason, Ids, RunState, StepKind, StepState, StopReason, StoredEvent, TaskState,
    TransitionError, validate_event,
)

CLEANUP = (StepKind.CLEANUP, StepKind.REPORT)


class StateCorrupt(Exception):
    """確定したイベントを当て直せないか、書き手の知らない変更がある。"""

    def __init__(self, seq: int, detail: str):
        self.seq = seq
        super().__init__(f"seq={seq}: {detail}")


@dataclass(frozen=True, slots=True)
class RunRecord:
    run_id: str
    base_commit: str
    roadmap: str
    dele_version: str
    evaluator_commit: str | None
    started_at: str
    state: RunState = RunState.RUNNING
    stop_reason: StopReason | None = None
    detail: str = ""
    stops: int = 0
    resumes: int = 0
    seq: int = 0


@dataclass(frozen=True, slots=True)
class TaskRecord:
    run_id: str
    task_id: str
    key: str
    title: str
    state: TaskState = TaskState.PENDING
    detail: str = ""
    starts: int = 0
    escalations: int = 0
    reopens: int = 0
    seq: int = 0


@dataclass(frozen=True, slots=True)
class AttemptRecord:
    run_id: str
    task_id: str
    attempt_id: str
    number: int
    state: AttemptState = AttemptState.RUNNING
    reason: FailReason | AbortReason | None = None
    detail: str = ""
    seq: int = 0


@dataclass(frozen=True, slots=True)
class StepRecord:
    run_id: str
    task_id: str
    attempt_id: str
    step_id: str
    kind: StepKind
    intent: JsonObject
    state: StepState = StepState.OPEN
    summary: JsonObject | None = None
    detail: str = ""
    seq: int = 0


@dataclass(frozen=True, slots=True)
class NoteRecord:
    run_id: str
    task_id: str
    attempt_id: str
    step_id: str
    position: int
    rule: str
    path: str
    detail: str
    notes_total: int
    seq: int = 0


type Record = RunRecord | TaskRecord | AttemptRecord | StepRecord


@dataclass(frozen=True, slots=True)
class Changes:
    record: Record
    notes: tuple[NoteRecord, ...] = ()
    recorded_at: str = ""


@dataclass
class StateModel:
    runs: dict[str, RunRecord] = field(default_factory=dict)
    tasks: dict[str, TaskRecord] = field(default_factory=dict)
    attempts: dict[str, AttemptRecord] = field(default_factory=dict)
    steps: dict[str, StepRecord] = field(default_factory=dict)
    notes: dict[tuple[str, int], NoteRecord] = field(default_factory=dict)
    last_seq: int = 0
    count: int = 0
    last_recorded_at: str | None = None

    # 当て直すたびに全記録を探さないための索引。すべて commit だけが更新する。
    running: str | None = None
    in_progress: dict[str, str] = field(default_factory=dict)
    unfinished: dict[str, int] = field(default_factory=dict)
    task_keys: dict[tuple[str, str], str] = field(default_factory=dict)
    last_attempt: dict[str, str] = field(default_factory=dict)
    last_step: dict[str, str] = field(default_factory=dict)
    unsuccessful: dict[str, str] = field(default_factory=dict)
    evaluations: dict[str, str] = field(default_factory=dict)
    commits: dict[str, str] = field(default_factory=dict)

    def latest_attempt(self, task_id: str) -> AttemptRecord | None:
        return self.attempts.get(self.last_attempt.get(task_id, ""))

    def latest_step(self, attempt_id: str) -> StepRecord | None:
        return self.steps.get(self.last_step.get(attempt_id, ""))

    def step_kind(self, step_id: str | None) -> StepKind | None:
        step = self.steps.get(step_id) if isinstance(step_id, str) else None
        return step.kind if step else None


def task_by_key(model: StateModel, run_id: str, key: str) -> TaskRecord | None:
    return model.tasks.get(model.task_keys.get((run_id, key), ""))


def notes_for_run(model: StateModel, run_id: str, *, accepted_only: bool = False) -> list[NoteRecord]:
    # notes は step.finished の seq、印の位置の順で挿入し、以降は変更しない。
    return [
        note for note in model.notes.values() if note.run_id == run_id
        and (not accepted_only or model.attempts[note.attempt_id].state == AttemptState.PASSED)
    ]


def event_id_for(model: StateModel, kind: K, ids: Ids) -> str:
    target, verb = kind.split(".")
    subject = {"run": ids.run_id, "task": ids.task_id, "attempt": ids.attempt_id, "step": ids.step_id}[target]
    if subject is None:
        raise EventError(f"{kind} に {target} の ID がありません")
    base = f"{subject}:{verb}"
    if kind in (K.RUN_STOPPED, K.RUN_RESUMED):
        run = model.runs.get(subject)
        count = 0 if run is None else (run.stops if kind == K.RUN_STOPPED else run.resumes)
    elif kind in (K.TASK_STARTED, K.TASK_ESCALATED, K.TASK_REOPENED):
        task = model.tasks.get(subject)
        count = 0 if task is None else {
            K.TASK_STARTED: task.starts, K.TASK_ESCALATED: task.escalations, K.TASK_REOPENED: task.reopens,
        }[kind]
    else:
        return base
    return f"{base}:{count + 1}"


def make_event(
    model: StateModel, kind: K, ids: Ids, payload: JsonObject, artifacts: tuple[ArtifactRef, ...] = (),
) -> Event:
    return Event(ids.run_id, ids.task_id, ids.attempt_id, ids.step_id,
                 event_id=event_id_for(model, kind, ids), kind=kind, payload=payload, artifacts=artifacts)


def _require(condition: bool, rule: str, detail: str) -> None:
    if not condition:
        raise TransitionError(rule, detail)


def _start_step(model: StateModel, attempt: AttemptRecord, event: Event, sid: str) -> StepRecord:
    aid = attempt.attempt_id
    kind = StepKind(event.payload["step"])
    previous = model.latest_step(aid)
    _require(sid not in model.steps, event.kind, "step が既にあります")
    _require(previous is None or previous.state != StepState.OPEN, "open-step", "開いた step があります")
    if kind not in CLEANUP:
        _require(aid not in model.unsuccessful, "order-1", "成功しなかった作業の後は後片づけだけです")
        _require(kind == StepKind.COMMIT or aid not in model.evaluations,
                 "order-4", "評価の後はコミットと後片づけだけです")
        if kind == StepKind.EVALUATE:
            _require(previous is not None and previous.kind == StepKind.PRECHECK and previous.state == StepState.SUCCEEDED,
                     "order-2", "評価の直前に通過した事前検査が必要です")
        if kind == StepKind.COMMIT:
            _require(previous is not None and previous.kind == StepKind.EVALUATE and previous.state == StepState.SUCCEEDED,
                     "order-3", "コミットの直前に合格した評価が必要です")
    return StepRecord(attempt.run_id, attempt.task_id, aid, sid, kind, deepcopy(cast(JsonObject, event.payload["intent"])))


def _finish_attempt(model: StateModel, attempt: AttemptRecord, data: JsonObject) -> AttemptRecord:
    aid = attempt.attempt_id
    previous = model.latest_step(aid)
    _require(previous is None or previous.state != StepState.OPEN, "open-step", "開いた step があります")
    outcome = AttemptState(data["outcome"])
    committed = model.steps.get(model.commits.get(aid, ""))
    unsuccessful = model.steps.get(model.unsuccessful.get(aid, ""))
    passed = committed is not None and committed.state == StepState.SUCCEEDED
    _require(not passed or outcome == AttemptState.PASSED, "close-commit", "コミット成功後は合格だけです")
    _require(unsuccessful is None or unsuccessful.state != StepState.FAILED or outcome == AttemptState.FAILED,
             "close-failed", "作業が失敗したときは不合格だけです")
    _require(outcome != AttemptState.PASSED or passed, "close-passed", "合格にはコミットの成功が必要です")
    reason = None
    if outcome == AttemptState.FAILED:
        reason = FailReason(data["reason"])
    elif outcome == AttemptState.ABORTED:
        reason = AbortReason(data["reason"])
    return replace(attempt, state=outcome, reason=reason, detail=str(data["detail"]))


def _run(model: StateModel, event: Event, when: str) -> RunRecord:
    kind, rid, data = event.kind, event.run_id, event.payload
    run = model.runs.get(rid)
    if kind == K.RUN_STARTED:
        _require(run is None, kind, "run が既にあります")
        _require(model.running is None, kind, "実行中の run があります")
        return RunRecord(rid, str(data["base_commit"]), str(data["roadmap"]), str(data["dele_version"]),
                         cast(str | None, data.get("evaluator_commit")), when)
    if run is None:
        raise TransitionError(kind, "run がありません")
    if kind == K.RUN_RESUMED:
        _require(run.state == RunState.STOPPED, kind, "run が停止中ではありません")
        _require(model.running is None, kind, "実行中の run があります")
        return replace(run, state=RunState.RUNNING, stop_reason=None, detail=str(data["detail"]), resumes=run.resumes + 1)
    _require(run.state == RunState.RUNNING, kind, "run が実行中ではありません")
    if kind == K.RUN_STOPPED:
        attempt = model.latest_attempt(model.in_progress.get(rid, ""))
        _require(attempt is None or attempt.state != AttemptState.RUNNING, kind, "実行中の attempt があります")
        return replace(run, state=RunState.STOPPED, stop_reason=StopReason(data["reason"]),
                       detail=str(data["detail"]), stops=run.stops + 1)
    _require(model.unfinished.get(rid, 0) == 0, kind, "未完了の task があります")
    return replace(run, state=RunState.COMPLETED)


def _task(model: StateModel, event: Event, run: RunRecord, tid: str) -> TaskRecord | AttemptRecord | StepRecord:
    kind, rid, data = event.kind, run.run_id, event.payload
    task = model.tasks.get(tid)
    if kind == K.TASK_ADDED:
        _require(run.state == RunState.RUNNING, kind, "run が実行中ではありません")
        _require(task is None, kind, "task が既にあります")
        key = str(data["key"])
        existing = task_by_key(model, rid, key)
        if existing is not None:
            raise DuplicateTaskKey(existing.task_id)
        return TaskRecord(rid, tid, key, str(data["title"]))
    if task is None or task.run_id != rid:
        raise TransitionError(kind, "この run に task がありません")
    if kind == K.TASK_STARTED:
        _require(task.state == TaskState.PENDING, kind, "task が pending ではありません")
        _require(run.state == RunState.RUNNING, kind, "run が実行中ではありません")
        _require(rid not in model.in_progress, kind, "進行中の task があります")
        return replace(task, state=TaskState.IN_PROGRESS, starts=task.starts + 1)
    if kind == K.TASK_REOPENED:
        _require(task.state == TaskState.NEEDS_HUMAN, kind, "task が判断待ちではありません")
        return replace(task, state=TaskState.PENDING, detail=str(data["detail"]), reopens=task.reopens + 1)
    _require(task.state == TaskState.IN_PROGRESS, kind, "task が進行中ではありません")
    if kind in (K.TASK_PASSED, K.TASK_ESCALATED, K.ATTEMPT_STARTED):
        last = model.latest_attempt(tid)
        _require(last is None or last.state != AttemptState.RUNNING, kind, "実行中の attempt があります")
        passed = last is not None and last.state == AttemptState.PASSED
        if kind == K.TASK_PASSED:
            _require(passed, kind, "最後の attempt が合格していません")
            return replace(task, state=TaskState.PASSED)
        _require(not passed, kind, "最後の attempt が既に合格しています")
        if kind == K.TASK_ESCALATED:
            return replace(task, state=TaskState.NEEDS_HUMAN, detail=str(data["detail"]), escalations=task.escalations + 1)
        _require(run.state == RunState.RUNNING, kind, "run が実行中ではありません")
        number = cast(int, data["number"])
        _require(number == (last.number + 1 if last else 1), kind, "attempt の番号が連続していません")
        aid = cast(str, event.attempt_id)
        _require(aid not in model.attempts, kind, "attempt が既にあります")
        return AttemptRecord(rid, tid, aid, number)
    return _attempt(model, event, task)


def _attempt(model: StateModel, event: Event, task: TaskRecord) -> AttemptRecord | StepRecord:
    kind, data = event.kind, event.payload
    attempt = model.attempts.get(cast(str, event.attempt_id))
    if attempt is None or attempt.task_id != task.task_id:
        raise TransitionError(kind, "この task に attempt がありません")
    _require(attempt.state == AttemptState.RUNNING, kind, "attempt が実行中ではありません")
    if kind == K.ATTEMPT_FINISHED:
        return _finish_attempt(model, attempt, data)
    sid = cast(str, event.step_id)
    if kind == K.STEP_STARTED:
        return _start_step(model, attempt, event, sid)
    step = model.steps.get(sid)
    if step is None or step.attempt_id != attempt.attempt_id:
        raise TransitionError(kind, "この attempt に step がありません")
    _require(step.state == StepState.OPEN, kind, "step が開いていません")
    if kind == K.STEP_ABANDONED:
        return replace(step, state=StepState.ABANDONED, detail=str(data["detail"]))
    return replace(step, state=StepState(data["status"]), summary=deepcopy(cast(JsonObject, data["summary"])))


def _notes(step: StepRecord) -> Iterable[NoteRecord]:
    if step.kind == StepKind.PRECHECK and step.state in (StepState.SUCCEEDED, StepState.FAILED):
        assert step.summary is not None
        total = cast(int, step.summary["notes_total"])
        for i, note in enumerate(cast(list[JsonObject], step.summary["notes"])):
            yield NoteRecord(step.run_id, step.task_id, step.attempt_id, step.step_id, i,
                             str(note["rule"]), str(note["path"]), str(note["detail"]), total)


def plan(model: StateModel, event: Event, *, recorded_at: str = "") -> Changes:
    """形の検査を通った新しいイベントの遷移を決める。重複の照合は先に store が済ませる。"""
    expected = event_id_for(model, event.kind, event)
    if event.event_id != expected:
        raise EventError(f"event_id が決まりと違います（期待値 {expected}）")
    if event.task_id is None:
        return Changes(_run(model, event, recorded_at), recorded_at=recorded_at)
    run = model.runs.get(event.run_id)
    if run is None:
        raise TransitionError(event.kind, "run がありません")
    record = _task(model, event, run, event.task_id)
    notes = tuple(_notes(record)) if isinstance(record, StepRecord) else ()
    return Changes(record, notes, recorded_at)


def commit(model: StateModel, changes: Changes, seq: int) -> None:
    """DB に書けた変更だけを適用する。全体の写しは作らない。"""
    record = replace(changes.record, seq=seq)
    rid = record.run_id
    if isinstance(record, RunRecord):
        model.runs[rid] = record
        model.running = rid if record.state == RunState.RUNNING else None
    elif isinstance(record, TaskRecord):
        tid = record.task_id
        if tid not in model.tasks:
            model.unfinished[rid] = model.unfinished.get(rid, 0) + 1
            model.task_keys[rid, record.key] = tid
        if record.state == TaskState.PASSED:
            model.unfinished[rid] -= 1
        model.tasks[tid] = record
        if record.state == TaskState.IN_PROGRESS:
            model.in_progress[rid] = tid
        elif model.in_progress.get(rid) == tid:
            del model.in_progress[rid]
    elif isinstance(record, AttemptRecord):
        model.attempts[record.attempt_id] = record
        model.last_attempt[record.task_id] = record.attempt_id
    else:
        aid, sid = record.attempt_id, record.step_id
        model.steps[sid] = record
        model.last_step[aid] = sid
        if record.kind == StepKind.EVALUATE:
            model.evaluations[aid] = sid
        if record.kind == StepKind.COMMIT:
            model.commits[aid] = sid
        if record.kind not in CLEANUP and record.state not in (StepState.OPEN, StepState.SUCCEEDED):
            model.unsuccessful[aid] = sid
    for note in changes.notes:
        model.notes[note.step_id, note.position] = replace(note, seq=seq)
    model.last_seq = seq
    model.last_recorded_at = changes.recorded_at
    model.count += 1


def replay(events: Iterable[StoredEvent]) -> StateModel:
    """最初に合わない seq を伝える。現在の事前検査の規則や外部の状態には依存しない。"""
    model = StateModel()
    for event in events:
        try:
            if event.seq != model.last_seq + 1:
                raise EventError("イベントの seq が連続していません")
            validate_event(event, rules=None, step_kind=model.step_kind(event.step_id))
            changes = plan(model, event, recorded_at=event.recorded_at)
            commit(model, changes, event.seq)
        except (EventError, TransitionError) as error:
            raise StateCorrupt(event.seq, str(error)) from error
    return model
