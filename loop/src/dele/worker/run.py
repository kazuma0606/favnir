"""開始済みの試行で候補を準備する。外への作用の前後でイベントを確定する（ADR-005 §5）。"""

from collections.abc import Generator
from contextlib import contextmanager
from dataclasses import dataclass

from dele.evaluator.model import JsonObject
from dele.evaluator.workspace import Candidate, Evaluator, locate_evaluator
from dele.resources.process import check_budget, worker_timeout
from dele.state.machine import AttemptRecord
from dele.state.model import (
    ArtifactRef, AttemptState, FailReason, StepKind, StepState, TransitionError, new_id,
)
from dele.state.steps import StepResult, record_step
from dele.state.store import StateWriter
from dele.worker.fake import FakeWorker
from dele.worker.model import Worker, WorkerRequest, WorkerResponse, WorkerTimeout, artifact_bytes, validate_timeout
from dele.worker.patch import PatchRejected, apply_patch, verify_applied
from dele.worker.worktree import OwnedWorktree, create_worktree, relative_path


@dataclass(frozen=True, slots=True)
class PreparedCandidate:
    candidate: Candidate
    tree: str
    patch: ArtifactRef
    owner: OwnedWorktree

    def verify(self) -> None:
        verify_applied(self.owner, self.tree)


@dataclass(frozen=True, slots=True)
class PreparationFailure:
    reason: FailReason
    patch: ArtifactRef | None


def _record_response(writer: StateWriter, step: StepResult, response: WorkerResponse) -> None:
    output = writer.artifacts.put_bytes(artifact_bytes(response), "worker-response.json")
    step.artifacts = (output,)
    step.summary["response"] = output.sha256
    if response.input_tokens is not None:
        step.summary["input_tokens"] = response.input_tokens
    if response.output_tokens is not None:
        step.summary["output_tokens"] = response.output_tokens


def _generate_and_apply(
    writer: StateWriter, attempt: AttemptRecord, tree: OwnedWorktree,
    worker: Worker, request: WorkerRequest, timeout_seconds: float,
) -> PreparedCandidate | PreparationFailure:
    source = writer.artifacts.put_bytes(artifact_bytes(request), "worker-request.json")
    identity: JsonObject = {"worker": worker.name}
    if not isinstance(worker, FakeWorker):
        identity["model_id"] = request.model_id
    intent: JsonObject = {**identity, "timeout_seconds": timeout_seconds, "request": source.sha256}
    with record_step(writer, attempt, StepKind.WORKER, intent, (source,)) as step:
        step.summary.update(identity)
        try:
            response = worker.generate(request, timeout_seconds=worker_timeout(timeout_seconds))
        except WorkerTimeout as error:
            step.fail(FailReason.TIMEOUT, "Worker の応答が時間切れになりました")
            step.summary.update(identity)
            if error.partial is not None:
                _record_response(writer, step, error.partial)
                step.summary["partial"] = True
            check_budget()
            return PreparationFailure(FailReason.TIMEOUT, None)
        _record_response(writer, step, response)
        # 現行の契約では返答の全文がパッチ。書式の検査と却下は apply で行う。
        data = response.text.encode("utf-8")
        patch = writer.artifacts.put_bytes(data, "candidate.patch")
        step.artifacts += (patch,)
        step.summary["patch"] = patch.sha256

    apply_intent: JsonObject = {"base_commit": tree.base, "patch": patch.sha256}
    with record_step(writer, attempt, StepKind.APPLY, apply_intent, (patch,)) as step:
        try:
            expected = apply_patch(tree, data)
        except PatchRejected as error:
            step.fail(error.reason, str(error))
            return PreparationFailure(error.reason, patch)
        step.summary = {"tree": expected}
    return PreparedCandidate(tree.candidate, expected, patch, tree)


@contextmanager
def prepare_candidate(
    writer: StateWriter, attempt_id: str, worker: Worker, request: WorkerRequest, *,
    timeout_seconds: float, evaluator: Evaluator | None = None, defer_cleanup: bool = False,
) -> Generator[PreparedCandidate | PreparationFailure]:
    """制御ループでは掃除を呼び出し側に任せ、通常時と再開時で手順をそろえる。"""
    validate_timeout(timeout_seconds)
    attempt = writer.model.attempts.get(attempt_id)
    if attempt is None or attempt.state != AttemptState.RUNNING or writer.model.latest_step(attempt_id) is not None:
        raise TransitionError("prepare", "step のない実行中の attempt が必要です")
    base = writer.model.runs[attempt.run_id].base_commit
    step_id = new_id("step")
    path = relative_path(step_id)
    with record_step(writer, attempt, StepKind.WORKTREE, {"base_commit": base, "path": path}, step_id=step_id) as step:
        tree = create_worktree(writer.location, evaluator or locate_evaluator(), base, step_id)
        step.summary = {"path": path, "owner": tree.identity()}
    try:
        yield _generate_and_apply(writer, attempt, tree, worker, request, timeout_seconds)
        pending = writer.model.latest_step(attempt_id)
        if pending is not None and pending.state == StepState.OPEN:
            raise TransitionError("cleanup", "開いた step を残したまま掃除できません")
    finally:
        # 開いた step があるときは再開時に照合する。書き手が壊れていれば作用を追加しない。
        latest = writer.model.latest_step(attempt_id)
        if not defer_cleanup and writer.usable and latest is not None and latest.state != StepState.OPEN:
            with record_step(writer, attempt, StepKind.CLEANUP, {"path": path}):
                tree.remove()
