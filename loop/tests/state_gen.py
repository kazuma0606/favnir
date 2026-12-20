"""同じモデルに呼び出し側が 1 件ずつ確定する試験用のイベント列。git や Worker は動かさない。"""

import hashlib
import json
import random
from collections.abc import Callable, Iterator
from dataclasses import replace

from dele import __version__
from dele.evaluator.model import JsonObject
from dele.precheck.model import Finding, Verdict
from dele.precheck.run import PrecheckResult
from dele.state.machine import StateModel, make_event
from dele.state.model import (
    AbortReason, ArtifactRef, AttemptState, Event, EventKind as K, FailReason, Ids, RunState,
    StepKind as S, StepState as Status, TaskState, precheck_summary,
)

STEPS = (S.WORKTREE, S.WORKER, S.APPLY, S.PRECHECK, S.EVALUATE, S.COMMIT)
type Save = Callable[[bytes, str], ArtifactRef]


def reference(data: bytes, name: str) -> ArtifactRef:
    return ArtifactRef(hashlib.sha256(data).hexdigest(), len(data), name)


def precheck_result(failed: bool, save: Save) -> tuple[JsonObject, ArtifactRef]:
    findings = (Finding("N1", ".cargo/config.toml", "並列度"),)
    if failed:
        findings += (Finding("R2", "Cargo.toml", "依存"),)
    verdict = Verdict.REJECT if failed else Verdict.PASS
    report = PrecheckResult(verdict, "a" * 40, "a" * 40, (), findings, 0, 0, 1, 0.1).to_json()
    _, summary = precheck_summary(report)
    return summary, save(json.dumps(report, ensure_ascii=False).encode(), "precheck.json")


def step_result(step: S, status: Status, save: Save = reference) -> tuple[JsonObject, tuple[ArtifactRef, ...]]:
    refs: tuple[ArtifactRef, ...] = ()
    summary: JsonObject = {}
    if step == S.PRECHECK and status != Status.ERROR:
        summary, ref = precheck_result(status == Status.FAILED, save)
        refs = (ref,)
    if step == S.EVALUATE:
        summary["verdict"] = {Status.SUCCEEDED: "pass", Status.FAILED: "fail", Status.ERROR: "error"}[status]
    return {"status": status.value, "summary": summary}, refs


class Generator:
    """開き直したときは recover、通常の進行は events。各 yield の間にモデルが更新される。"""

    def __init__(self, model: StateModel, seed: int, save: Save = reference):
        self.model = model
        self.rng = random.Random(seed)
        self.save = save

    def _event(self, kind: K, ids: Ids, **data: str | int | None) -> Event:
        return make_event(self.model, kind, ids, {k: v for k, v in data.items()})

    def _step(self, ids: Ids, kind: S, status: Status) -> Iterator[Event]:
        ids = replace(ids, step_id=f"step-{len(self.model.steps) + 1}")
        yield make_event(self.model, K.STEP_STARTED, ids, {"step": kind.value, "intent": {}})
        yield self._result(ids, kind, status)

    def _result(self, ids: Ids, kind: S, status: Status) -> Event:
        if status == Status.ABANDONED:
            return self._event(K.STEP_ABANDONED, ids, detail="中断")
        payload, refs = step_result(kind, status, self.save)
        if kind != S.PRECHECK and self.rng.randrange(8) == 0:
            refs = (self.save(self.rng.randbytes(32), "logs/output.txt"),)
        return make_event(self.model, K.STEP_FINISHED, ids, payload, refs)

    def _close(self, ids: Ids, fallback: AbortReason) -> Iterator[Event]:
        aid = ids.attempt_id
        assert aid is not None
        previous = self.model.latest_step(aid)
        if previous is None or previous.kind not in (S.CLEANUP, S.REPORT) or previous.state != Status.SUCCEEDED:
            yield from self._step(ids, S.CLEANUP, Status.SUCCEEDED)
        if self.rng.randrange(2) == 0:
            yield from self._step(ids, S.REPORT, Status.SUCCEEDED)

        # 正常時にも再開時にも、後片づけ以外の確定済みの結果から閉じ方を決める。
        committed = self.model.steps.get(self.model.commits.get(aid, ""))
        bad = self.model.steps.get(self.model.unsuccessful.get(aid, ""))
        outcome, reason = AttemptState.ABORTED, fallback.value
        if committed and committed.state == Status.SUCCEEDED:
            outcome, reason = AttemptState.PASSED, None
        elif bad and bad.state == Status.FAILED:
            outcome = AttemptState.FAILED
            reasons = {
                S.WORKER: (FailReason.TIMEOUT,), S.APPLY: (FailReason.PATCH_FAILED, FailReason.NO_CHANGE),
                S.PRECHECK: (FailReason.PRECHECK_REJECTED,), S.EVALUATE: (FailReason.GATE_FAILED,),
            }
            choices = reasons.get(bad.kind, tuple(r for r in FailReason if r != FailReason.CANDIDATE_ERROR))
            reason = self.rng.choice(choices).value
        elif bad and bad.state == Status.ERROR:
            if bad.kind in (S.PRECHECK, S.EVALUATE) and self.rng.randrange(3) == 0:
                outcome, reason = AttemptState.FAILED, FailReason.CANDIDATE_ERROR.value
            else:
                reason = self.rng.choice((AbortReason.ENVIRONMENT, AbortReason.LIMIT)).value
        yield self._event(K.ATTEMPT_FINISHED, ids, outcome=outcome, reason=reason, detail="")
        if outcome == AttemptState.PASSED:
            yield self._event(K.TASK_PASSED, Ids(ids.run_id, ids.task_id))

    def recover(self) -> Iterator[Event]:
        rid = self.model.running
        if rid is None or rid not in self.model.in_progress:
            return
        task = self.model.in_progress[rid]
        attempt = self.model.latest_attempt(task)
        if attempt is None:
            return
        ids = Ids(rid, task)
        if attempt.state == AttemptState.PASSED:
            yield self._event(K.TASK_PASSED, ids)
        elif attempt.state == AttemptState.RUNNING:
            ids = replace(ids, attempt_id=attempt.attempt_id)
            step = self.model.latest_step(attempt.attempt_id)
            if step and step.state == Status.OPEN:
                # commit は存在の確認、取り消し（候補・環境）、無いことの確認の 4 通り。
                status = Status.ABANDONED if step.kind != S.COMMIT else self.rng.choice(
                    (Status.SUCCEEDED, Status.FAILED, Status.ERROR, Status.ABANDONED)
                )
                yield self._result(replace(ids, step_id=step.step_id), step.kind, status)
            yield from self._close(ids, AbortReason.INTERRUPTED)

    def events(self) -> Iterator[Event]:
        """通常の流れ。試験ではこの列を途中で捨て、recover からやり直せる。"""
        model = self.model
        while True:
            run = next(reversed(model.runs.values()), None)
            if run is None or run.state == RunState.COMPLETED:
                ids = Ids(f"run-{len(model.runs) + 1}")
                yield self._event(K.RUN_STARTED, ids, base_commit="a" * 40, roadmap="試験", dele_version=__version__)
                continue
            rid = run.run_id
            if run.state == RunState.STOPPED:
                yield self._event(K.RUN_RESUMED, Ids(rid), detail="再開")
                continue
            task = next(reversed(model.tasks.values()), None)
            if task is None or task.run_id != rid:
                yield self._event(K.TASK_ADDED, Ids(rid, f"task-{len(model.tasks) + 1}"), key="T1", title="試験")
                continue
            tid = task.task_id
            ids = Ids(rid, tid)
            if task.state == TaskState.PASSED:
                yield self._event(K.RUN_COMPLETED, Ids(rid))
            elif task.state == TaskState.NEEDS_HUMAN:
                yield self._event(K.TASK_REOPENED, ids, detail="再試行")
            elif task.state == TaskState.PENDING:
                yield self._event(K.TASK_STARTED, ids)
            elif self.rng.randrange(10) == 0:
                yield self._event(K.RUN_STOPPED, Ids(rid), reason="manual", detail="停止")
            elif self.rng.randrange(8) == 0:
                yield self._event(K.TASK_ESCALATED, ids, detail="判断待ち")
            else:
                last = model.latest_attempt(tid)
                ids = replace(ids, attempt_id=f"att-{len(model.attempts) + 1}")
                yield self._event(K.ATTEMPT_STARTED, ids, number=1 if last is None else last.number + 1)
                for kind in STEPS:
                    status = self.rng.choices((Status.SUCCEEDED, Status.FAILED, Status.ERROR, Status.ABANDONED),
                                              weights=(16, 2, 1, 0 if kind == S.COMMIT else 1))[0]
                    yield from self._step(ids, kind, status)
                    if status != Status.SUCCEEDED:
                        break
                yield from self._close(ids, self.rng.choice((AbortReason.MANUAL, AbortReason.LIMIT)))
