"""通常時と再開時で共通の試行の閉じ方。確定した作業 step だけに依存する。"""

from dataclasses import dataclass

from dele.state.machine import CLEANUP, StepRecord
from dele.state.model import AbortReason, AttemptState, FailReason, StepKind, StepState, TransitionError


@dataclass(frozen=True, slots=True)
class Outcome:
    state: AttemptState
    reason: FailReason | AbortReason | None
    detail: str


def decide(steps: list[StepRecord]) -> Outcome:
    if any(step.state == StepState.OPEN for step in steps):
        raise TransitionError("outcome", "開いた step の照合が必要です")
    for step in steps:
        if step.kind in CLEANUP:
            continue
        summary = step.summary or {}
        if step.kind == StepKind.COMMIT and step.state == StepState.SUCCEEDED:
            return Outcome(AttemptState.PASSED, None, "評価を通過し、候補の保存を確認しました")
        if step.state == StepState.FAILED:
            if step.kind == StepKind.PRECHECK:
                return Outcome(AttemptState.FAILED, FailReason.PRECHECK_REJECTED, "事前検査で却下されました")
            if step.kind == StepKind.EVALUATE:
                return Outcome(AttemptState.FAILED, FailReason.GATE_FAILED, "必須ゲートに不合格があります")
            reason = FailReason(summary["reason"])
            return Outcome(AttemptState.FAILED, reason, str(summary.get("detail", reason.value)))
        if step.state == StepState.ERROR:
            if step.kind == StepKind.EVALUATE and summary.get("candidate_error") is True:
                return Outcome(AttemptState.FAILED, FailReason.CANDIDATE_ERROR, "候補の変更により評価を続行できません")
            if summary.get("cause") == "limit":
                return Outcome(AttemptState.ABORTED, AbortReason.LIMIT, str(summary.get("detail", "資源の上限に達しました")))
            error = summary.get("detail") or summary.get("error") or "判定できません"
            return Outcome(AttemptState.ABORTED, AbortReason.ENVIRONMENT, f"{step.kind.value} で中断しました（{error}）")
    # ゲートの通過から保存開始までの間に予算が尽きた場合も、再開時に同じ理由で閉じる。
    for step in steps:
        if step.kind == StepKind.CLEANUP and step.intent.get("cause") in ("limit", "environment"):
            return Outcome(AttemptState.ABORTED, AbortReason(step.intent["cause"]), str(step.intent["detail"]))
    return Outcome(AttemptState.ABORTED, AbortReason.INTERRUPTED, "候補を保存する前に中断しました")
