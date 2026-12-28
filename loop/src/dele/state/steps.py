"""一つの外部作用の前後で開始と結果を確定する。照合が必要な commit は別に扱う。"""

from collections.abc import Generator
from contextlib import contextmanager
from dataclasses import dataclass, field

from dele.evaluator.model import JsonObject
from dele.resources.budget import ResourceStop
from dele.resources.process import check_budget
from dele.state.machine import CLEANUP, AttemptRecord, make_event
from dele.state.model import ArtifactRef, EventKind, FailReason, Ids, StepKind, StepState, TransitionError, new_id
from dele.state.store import StateWriter


@dataclass(slots=True)
class StepResult:
    status: StepState = StepState.SUCCEEDED
    summary: JsonObject = field(default_factory=dict)
    artifacts: tuple[ArtifactRef, ...] = ()

    def fail(self, reason: FailReason, detail: str) -> None:
        self.status = StepState.FAILED
        self.summary = {"reason": reason.value, "detail": detail}


@contextmanager
def record_step(
    writer: StateWriter, attempt: AttemptRecord, kind: StepKind, intent: JsonObject,
    inputs: tuple[ArtifactRef, ...] = (), *, step_id: str | None = None,
) -> Generator[StepResult]:
    if kind == StepKind.COMMIT:
        raise TransitionError("commit", "保存の step は参照の照合が必要です")
    ids = Ids(attempt.run_id, attempt.task_id, attempt.attempt_id, step_id or new_id("step"))
    started = make_event(writer.model, EventKind.STEP_STARTED, ids, {"step": kind.value, "intent": intent}, inputs)
    if not writer.append(started).applied:
        raise TransitionError("step.started", "記録済みの作用は繰り返せません")

    result = StepResult()
    try:
        if kind not in CLEANUP:
            check_budget()
        yield result
    except Exception as error:
        # 例外の本文には絶対パスや Worker の入力が含まれ得る。詳細は呼び出し側に例外で返す。
        summary: JsonObject = {"error": type(error).__name__}
        if kind == StepKind.WORKER:
            # 応答を確定した後でパッチの保存が失敗しても、受信済みの内容は残す。
            summary.update(result.summary)
        elif kind == StepKind.PRECHECK:
            summary = {"detail": type(error).__name__}
        elif kind == StepKind.EVALUATE:
            summary["verdict"] = "error"
        if isinstance(error, ResourceStop):
            summary.update(cause="limit" if error.limit else "environment", detail=str(error))
        writer.append(make_event(writer.model, EventKind.STEP_FINISHED, ids, {
            "status": StepState.ERROR.value, "summary": summary,
        }, result.artifacts if kind == StepKind.WORKER else ()))
        raise
    # 確定の失敗を作用の失敗として再度記録しない。中断（BaseException）時も open のままにする。
    writer.append(make_event(writer.model, EventKind.STEP_FINISHED, ids, {
        "status": result.status.value, "summary": result.summary,
    }, result.artifacts))
