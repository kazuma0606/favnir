"""一実行に一試行。中断した実行では後片付けと結果の確定だけを続ける。"""

from dataclasses import dataclass
from pathlib import Path

from dele import __version__
from dele.controller.evaluate import check_candidate, evaluate_candidate
from dele.controller.outcome import decide
from dele.controller.publish import check_saved, reconcile, save_candidate
from dele.controller.report import write_report
from dele.controller.task import ROADMAP, TASK_KEY, TITLE, Control
from dele.errors import ConfigError
from dele.evaluator.model import JsonObject
from dele.state.machine import AttemptRecord, StepRecord, TaskRecord, make_event, task_by_key
from dele.state.model import (
    AbortReason, ArtifactRef, AttemptState, EventKind as K, Ids, RunState, StepKind, StepState,
    StopReason, TaskState, new_id,
)
from dele.state.steps import record_step
from dele.state.store import StateWriter
from dele.worker import FakeWorker, PreparedCandidate, Worker, prepare_candidate
from dele.worker.worktree import recover_worktree


@dataclass(frozen=True, slots=True)
class RunResult:
    run_id: str
    state: RunState
    attempt: AttemptRecord | None
    report: Path | None
    commit: str | None
    ref: str | None

    @property
    def exit_code(self) -> int:
        if self.attempt is None or self.attempt.state == AttemptState.ABORTED:
            return 3
        return 0 if self.attempt.state == AttemptState.PASSED else 1

    def to_json(self) -> JsonObject:
        attempt = self.attempt
        return {
            "run_id": self.run_id, "state": self.state.value, "attempt_id": attempt.attempt_id if attempt else None,
            "outcome": attempt.state.value if attempt else None,
            "reason": attempt.reason.value if attempt and attempt.reason else None,
            "report": str(self.report) if self.report else None, "commit": self.commit, "ref": self.ref,
        }


def _steps(writer: StateWriter, attempt: AttemptRecord) -> list[StepRecord]:
    return [s for s in writer.model.steps.values() if s.attempt_id == attempt.attempt_id]


def _report_ref(writer: StateWriter, step: StepRecord) -> ArtifactRef:
    refs = writer.event_artifacts(step.seq)
    if len(refs) != 1 or refs[0].name != "report.md" or refs[0].sha256 != (step.summary or {}).get("report"):
        raise ConfigError("報告の参照を確認できません")
    writer.artifacts.verify_file(refs[0])
    return refs[0]


def _cleanup(writer: StateWriter, control: Control, attempt: AttemptRecord) -> None:
    steps = _steps(writer, attempt)
    creation = next((s for s in steps if s.kind == StepKind.WORKTREE), None)
    if creation is None:
        return
    path = creation.intent.get("path")
    owner = (creation.summary or {}).get("owner")
    if (not isinstance(path, str) or creation.intent.get("base_commit") != control.base
            or (creation.summary and "path" in creation.summary and path != creation.summary["path"])):
        raise ConfigError("作業ツリーの記録が一致しません")
    recovered = recover_worktree(writer.location, control.evaluator, control.base, creation.step_id, path,
                                 owner if isinstance(owner, str) else None)
    if any(s.kind == StepKind.CLEANUP and s.state == StepState.SUCCEEDED for s in steps):
        if recovered is not None:
            raise ConfigError("掃除済みの作業ツリーが残っています")
        return
    with record_step(writer, attempt, StepKind.CLEANUP, {"path": path}) as result:
        if recovered is not None:
            recovered.remove()
        result.summary = {"already_absent": recovered is None}


def _recover_step(writer: StateWriter, control: Control, attempt: AttemptRecord) -> None:
    step = writer.model.latest_step(attempt.attempt_id)
    if step is None or step.state != StepState.OPEN:
        return
    if step.kind == StepKind.COMMIT:
        reconcile(writer, control, step)
        return
    ids = Ids(step.run_id, step.task_id, step.attempt_id, step.step_id)
    writer.append(make_event(writer.model, K.STEP_ABANDONED, ids, {"detail": "再開時に作用の完了を確定できません"}))


def _finish_attempt(writer: StateWriter, control: Control, attempt: AttemptRecord) -> None:
    _cleanup(writer, control, attempt)
    steps = _steps(writer, attempt)
    outcome = decide(steps)
    if outcome.state == AttemptState.PASSED:
        check_saved(control, writer.model.steps[writer.model.commits[attempt.attempt_id]])
    finished = next((s for s in steps if s.kind == StepKind.REPORT and s.state == StepState.SUCCEEDED), None)
    if finished is None:
        write_report(writer, attempt, steps, outcome)
    else:
        _report_ref(writer, finished)
    ids = Ids(attempt.run_id, attempt.task_id, attempt.attempt_id)
    writer.append(make_event(writer.model, K.ATTEMPT_FINISHED, ids, {
        "outcome": outcome.state.value, "reason": outcome.reason.value if outcome.reason else None,
        "detail": outcome.detail,
    }))


def _stop_reason(attempt: AttemptRecord | None) -> StopReason:
    if attempt and attempt.reason == AbortReason.ENVIRONMENT:
        return StopReason.ENVIRONMENT
    if attempt and attempt.reason == AbortReason.LIMIT:
        return StopReason.LIMIT
    return StopReason.MANUAL


def _finish_run(writer: StateWriter, control: Control, run_id: str, task: TaskRecord | None) -> RunResult:
    model = writer.model
    attempt = model.latest_attempt(task.task_id) if task else None
    report: Path | None = None
    commit: str | None = None
    ref: str | None = None
    if attempt:
        if attempt.state == AttemptState.RUNNING:
            _finish_attempt(writer, control, attempt)
            attempt = model.attempts[attempt.attempt_id]
        last = model.latest_step(attempt.attempt_id)
        if not last or last.kind != StepKind.REPORT or last.state != StepState.SUCCEEDED:
            raise ConfigError("試行の報告が未確定です")
        report = writer.artifacts.path_of(_report_ref(writer, last).sha256)
        if attempt.state == AttemptState.PASSED:
            saved = model.steps[model.commits[attempt.attempt_id]]
            check_saved(control, saved)
            commit, ref = str(saved.intent["expected_commit"]), str(saved.intent["ref"])
    if model.runs[run_id].state == RunState.RUNNING:
        if task and attempt and attempt.state == AttemptState.PASSED:
            if task.state == TaskState.IN_PROGRESS:
                writer.append(make_event(model, K.TASK_PASSED, Ids(run_id, task.task_id), {}))
            writer.append(make_event(model, K.RUN_COMPLETED, Ids(run_id), {}))
        else:
            detail = attempt.detail if attempt else "最初の試行を始める前に中断しました"
            writer.append(make_event(model, K.RUN_STOPPED, Ids(run_id), {
                "reason": _stop_reason(attempt).value, "detail": detail,
            }))
    return RunResult(run_id, model.runs[run_id].state, attempt, report, commit, ref)


def resume(writer: StateWriter, control: Control, run_id: str) -> RunResult:
    model = writer.model
    run = model.runs.get(run_id)
    if not run:
        raise ConfigError("指定した実行がありません")
    control.check(run)
    task = task_by_key(model, run_id, TASK_KEY)
    if any(t.run_id == run_id and t != task for t in model.tasks.values()):
        raise ConfigError("この版が扱える 1 タスクの実行ではありません")
    if task and (attempt := model.latest_attempt(task.task_id)) and attempt.state == AttemptState.RUNNING:
        _recover_step(writer, control, attempt)
    return _finish_run(writer, control, run_id, task)


def run_once(writer: StateWriter, control: Control, worker: Worker, *, timeout_seconds: float = 1.0) -> RunResult:
    model = writer.model
    if model.running:
        raise ConfigError(f"未完の実行があります。先に dele resume {model.running} で照合してください")
    request = control.request()
    rid, tid, aid = new_id("run"), new_id("task"), new_id("att")
    writer.append(make_event(model, K.RUN_STARTED, Ids(rid), {
        "base_commit": control.base, "roadmap": ROADMAP, "evaluator_commit": control.commit, "dele_version": __version__,
    }))
    keys = worker.deliveries(TASK_KEY) if isinstance(worker, FakeWorker) else (TASK_KEY,)
    for key in keys:
        if not task_by_key(model, rid, key):
            writer.append(make_event(model, K.TASK_ADDED, Ids(rid, tid), {"key": key, "title": TITLE}))
    writer.append(make_event(model, K.TASK_STARTED, Ids(rid, tid), {}))
    writer.append(make_event(model, K.ATTEMPT_STARTED, Ids(rid, tid, aid), {"number": 1}))
    attempt = model.attempts[aid]
    try:
        with prepare_candidate(writer, aid, worker, request, timeout_seconds=timeout_seconds,
                               evaluator=control.evaluator) as prepared:
            if (isinstance(prepared, PreparedCandidate) and check_candidate(writer, attempt, control, prepared)
                    and evaluate_candidate(writer, attempt, control, prepared)):
                save_candidate(writer, attempt, control)
    except Exception:
        # 作用の失敗が確定していれば中断の報告を作る。DB や保存の成否が不明なら開いたまま止める。
        last = model.latest_step(aid)
        failure = model.steps.get(model.unsuccessful.get(aid, ""))
        if (not writer.usable or last is None or last.state == StepState.OPEN
                or last.kind == StepKind.CLEANUP and last.state != StepState.SUCCEEDED
                or failure is None or failure.state != StepState.ERROR):
            raise
    return _finish_run(writer, control, rid, model.tasks[tid])
