"""回数と停滞は実行ごとに数え、再開では Worker を呼ばない。"""

import json
from dataclasses import replace
from pathlib import Path

import pytest
from controller_support import CONTEXT, PatchWorker, experiment, simulate
from support import GitHelper
from worker_support import add_file

from dele import cli
from dele.controller import evaluate
from dele.controller.result import Evaluation
from dele.controller.run import resume, run_once
from dele.controller.task import Control
from dele.resources.budget import START_BYTES, Budget
from dele.state.location import StateLocation
from dele.state.model import (
    AbortReason, AttemptState, Event, EventKind as K, FailReason, RunState, StepKind, StopReason, TaskState,
)
from dele.state.store import AppendResult, StateWriter, read_events, read_state, verify
from dele.worker import FakeWorker


def test_one_delivery_one_success_after_two_failures(
    tmp_path: Path, git_helper: GitHelper, monkeypatch: pytest.MonkeyPatch,
) -> None:
    env = experiment(tmp_path, git_helper)
    monkeypatch.setattr(evaluate, "invoke", simulate)
    with StateWriter.open(env.location, CONTEXT) as writer:
        result = run_once(writer, env.control, FakeWorker("bad_patch"),
                          followups=(PatchWorker(add_file("loop/forbidden.py")), PatchWorker()))
        assert result.exit_code == 0 and result.state == RunState.COMPLETED
        assert result.failed == 2 and result.commit and result.stop_reason is None
        attempts = list(writer.model.attempts.values())
        assert [a.number for a in attempts] == [1, 2, 3]
        assert [a.reason for a in attempts] == [FailReason.PATCH_FAILED, FailReason.PRECHECK_REJECTED, None]
        assert len(writer.model.tasks) == len(writer.model.commits) == len(writer.model.evaluations) == 1
        paths = {str(s.intent["path"]) for s in writer.model.steps.values() if s.kind == StepKind.WORKTREE}
        assert len(paths) == 3
        assert not list((env.location.path / "w").iterdir())
        assert sum(s.kind == StepKind.REPORT for s in writer.model.steps.values()) == 3
        before = writer.model.last_seq
        assert resume(writer, env.control, result.run_id) == result and writer.model.last_seq == before
    assert verify(env.location).ok


def test_same_evaluated_tree_is_not_run_twice(
    tmp_path: Path, git_helper: GitHelper, monkeypatch: pytest.MonkeyPatch,
) -> None:
    env = experiment(tmp_path, git_helper)
    calls: list[Path] = []

    def fail(origin: Control, job: Evaluation) -> tuple[int, bytes]:
        calls.append(job.area)
        return simulate(origin, job, failing="tests::alpha")

    monkeypatch.setattr(evaluate, "invoke", fail)
    with StateWriter.open(env.location, CONTEXT) as writer:
        result = run_once(writer, env.control, PatchWorker(), followups=(FakeWorker("bad_patch"), PatchWorker()))
        assert result.stop_reason == StopReason.LIMIT and result.failed == 2
        assert result.attempt and result.attempt.reason == AbortReason.LIMIT and result.exit_code == 3
        assert "停滞" in result.detail and len(calls) == 1
        assert len(writer.model.evaluations) == 1 and not writer.model.commits
        assert [a.state for a in writer.model.attempts.values()] == [
            AttemptState.FAILED, AttemptState.FAILED, AttemptState.ABORTED,
        ]
    assert verify(env.location).ok


@pytest.mark.parametrize("boundary", [K.TASK_ESCALATED, K.RUN_STOPPED])
def test_human_boundary_survives_interruption_without_a_fourth_try(
    tmp_path: Path, git_helper: GitHelper, monkeypatch: pytest.MonkeyPatch, boundary: K,
) -> None:
    env = experiment(tmp_path, git_helper)
    append = StateWriter.append

    def interrupt(self: StateWriter, event: Event) -> AppendResult:
        if event.kind == boundary:
            raise KeyboardInterrupt
        return append(self, event)

    with monkeypatch.context() as hook, StateWriter.open(env.location, CONTEXT) as writer:
        hook.setattr(StateWriter, "append", interrupt)
        with pytest.raises(KeyboardInterrupt):
            run_once(writer, env.control, FakeWorker("no_change"))
        rid = writer.model.running
        assert rid
    with StateWriter.open(env.location, CONTEXT) as writer:
        result = resume(writer, env.control, rid)
        assert result.exit_code == 1 and result.failed == 3
        assert result.stop_reason == StopReason.NEEDS_HUMAN and not result.ref
        task, = writer.model.tasks.values()
        assert task.state == TaskState.NEEDS_HUMAN and task.escalations == 1
        assert len(writer.model.attempts) == 3
        assert sum(s.kind == StepKind.WORKER for s in writer.model.steps.values()) == 3
        seq = writer.model.last_seq
        assert resume(writer, env.control, rid) == result and writer.model.last_seq == seq
    _, events = read_events(env.location, after=0)
    assert [e.kind for e in events[-3:]] == [K.ATTEMPT_FINISHED, K.TASK_ESCALATED, K.RUN_STOPPED]
    assert verify(env.location).ok


def test_next_attempt_rechecks_start_threshold(
    tmp_path: Path, git_helper: GitHelper, monkeypatch: pytest.MonkeyPatch,
) -> None:
    env = experiment(tmp_path, git_helper)
    space = START_BYTES

    def new_budget(state: Path, git: Path) -> Budget:
        return Budget(state, git, available=lambda _: space)

    append = StateWriter.append

    def reduce_space(self: StateWriter, event: Event) -> AppendResult:
        nonlocal space
        result = append(self, event)
        if event.kind == K.ATTEMPT_FINISHED:
            space -= 1
        return result

    monkeypatch.setattr(StateWriter, "append", reduce_space)
    control = replace(env.control, new_budget=new_budget)
    with StateWriter.open(env.location, CONTEXT) as writer:
        result = run_once(writer, control, FakeWorker("bad_patch"), followups=(FakeWorker("crash"),))
        assert result.stop_reason == StopReason.LIMIT and result.failed == 1 and result.exit_code == 3
        assert len(writer.model.attempts) == 1 and "29999999999" in result.detail
        assert resume(writer, control, result.run_id) == result


def test_cli_multiple_worker_responses_use_one_task(
    tmp_path: Path, git_helper: GitHelper, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    env = experiment(tmp_path, git_helper)

    def control(_location: StateLocation) -> Control:
        return env.control

    monkeypatch.setattr(cli, "default_control", control)
    args = ["--state-dir", str(env.location.path), "run", "--scenario", "bad_patch", "--scenario", "no_change"]
    assert cli.main([*args, "--json"]) == 1
    result = json.loads(capsys.readouterr().out)
    assert result["stop_reason"] == "needs_human" and result["attempts"] == result["failed"] == 3
    state = read_state(env.location)
    assert [a.reason for a in state.attempts.values()] == [
        FailReason.PATCH_FAILED, FailReason.NO_CHANGE, FailReason.NO_CHANGE,
    ]
    assert len(state.tasks) == 1
