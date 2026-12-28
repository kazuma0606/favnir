"""制御ループの入口、処理の途中、保存の境界と再開。"""

import json
from dataclasses import replace
from pathlib import Path

import pytest
from controller_support import CONTEXT, PatchWorker, experiment, simulate
from support import GitHelper

from dele.controller import evaluate, publish
from dele.controller.result import Evaluation
from dele.controller.run import resume, run_once
from dele.controller.task import Control
from dele.resources.budget import START_BYTES, Budget
from dele.resources.process import ACTIVE, UnconfirmedProcess
from dele.state.model import AbortReason, AttemptState, StepKind, StopReason
from dele.state.store import StateWriter, verify
from dele.worker import FakeWorker


@pytest.mark.parametrize("unreadable", [True, False])
def test_start_refuses_a_bad_git_volume_before_worktree(
    tmp_path: Path, git_helper: GitHelper, unreadable: bool,
) -> None:
    env = experiment(tmp_path, git_helper)

    def available(path: Path) -> int:
        if path == env.control.evaluator.common_dir:
            if unreadable:
                raise PermissionError
            return START_BYTES - 1
        return START_BYTES

    def new_budget(state: Path, git: Path) -> Budget:
        return Budget(state, git, available=available)

    control = replace(env.control, new_budget=new_budget)
    with StateWriter.open(env.location, CONTEXT) as writer:
        result = run_once(writer, control, FakeWorker("crash"))
        stopped = writer.model.runs[result.run_id]
        assert stopped.stop_reason == (StopReason.ENVIRONMENT if unreadable else StopReason.LIMIT)
        assert result.attempt is None and result.exit_code == 3
        assert not writer.model.steps and not writer.model.attempts
        snapshot, = writer.event_artifacts(stopped.seq)
        assert snapshot.name == "resources.json"
        data = json.loads(writer.artifacts.check(snapshot).read_bytes())
        assert data["free_bytes"]["git"] == (None if unreadable else START_BYTES - 1)
        before = writer.model.last_seq
        assert resume(writer, control, result.run_id) == result and writer.model.last_seq == before
    assert verify(env.location).ok


@pytest.mark.parametrize("when", ["before", "during"])
def test_resource_stop_near_commit_honors_published_ref_and_deletes_only_its_build(
    tmp_path: Path, git_helper: GitHelper, monkeypatch: pytest.MonkeyPatch, when: str,
) -> None:
    env = experiment(tmp_path, git_helper)
    remaining = START_BYTES

    def available(_: Path) -> int:
        return remaining

    def new_budget(state: Path, git: Path) -> Budget:
        return Budget(state, git, available=available)

    control = replace(env.control, new_budget=new_budget)
    jobs: list[Evaluation] = []

    def invoke(origin: Control, job: Evaluation) -> tuple[int, bytes]:
        nonlocal remaining
        jobs.append(job)
        code, output = simulate(origin, job)
        if when == "before":
            remaining = 0
        return code, output

    publish_ref = publish.write_candidate_ref

    def save(repo: publish.RepoGit, plan: publish.Plan) -> None:
        nonlocal remaining
        remaining = 0
        publish_ref(repo, plan)

    monkeypatch.setattr(evaluate, "invoke", invoke)
    monkeypatch.setattr(publish, "write_candidate_ref", save)
    with StateWriter.open(env.location, CONTEXT) as writer:
        result = run_once(writer, control, PatchWorker())
        attempt = result.attempt
        assert attempt and result.report
        assert "開始時 30" in result.report.read_text(encoding="utf-8")
        if when == "before":
            assert attempt.reason == AbortReason.LIMIT and not result.ref
            assert not writer.model.commits
        else:
            assert result.ref and result.commit == control.repo.resolve_commit(result.ref)
            assert attempt.state == AttemptState.PASSED
        job, = jobs
        assert (job.out / "result.json").is_file() and not job.target.exists() and not (job.area / "tmp").exists()
        cleanup, = [s for s in writer.model.steps.values() if s.kind == StepKind.CLEANUP]
        assert cleanup.summary and cleanup.summary["temporary"] == "removed"
        assert resume(writer, control, result.run_id) == result
    assert verify(env.location).ok


def test_guard_left_behind_blocks_resume_before_git_or_removal(tmp_path: Path, git_helper: GitHelper) -> None:
    env = experiment(tmp_path, git_helper)
    with StateWriter.open(env.location, CONTEXT) as writer:
        marker = env.location.path / ACTIVE
        marker.write_bytes(b"unknown")
        with pytest.raises(UnconfirmedProcess):
            run_once(writer, env.control, FakeWorker("crash"))
        with pytest.raises(UnconfirmedProcess):
            resume(writer, env.control, "run-missing")
        assert not writer.model.runs and marker.read_bytes() == b"unknown"


def test_worker_timeout_does_not_cost_a_failure_if_the_whole_budget_expired(
    tmp_path: Path, git_helper: GitHelper,
) -> None:
    from dele.resources.budget import RUN_SECONDS
    from dele.worker.model import WorkerRequest, WorkerResponse, WorkerTimeout

    env = experiment(tmp_path, git_helper)
    now = 0.0

    def new_budget(state: Path, git: Path) -> Budget:
        return Budget(state, git, clock=lambda: now, available=lambda _: START_BYTES)

    class Delayed:
        name = "delayed"

        def generate(self, request: WorkerRequest, *, timeout_seconds: float) -> WorkerResponse:
            nonlocal now
            now = RUN_SECONDS
            raise WorkerTimeout("timeout", partial=WorkerResponse("received"))

    with StateWriter.open(env.location, CONTEXT) as writer:
        result = run_once(writer, replace(env.control, new_budget=new_budget), Delayed())
        assert result.stop_reason == StopReason.LIMIT and result.failed == 0
        assert result.attempt and result.attempt.number == 1 and result.attempt.reason == AbortReason.LIMIT
        worker, = [s for s in writer.model.steps.values() if s.kind == StepKind.WORKER]
        response, = writer.event_artifacts(worker.seq)
        assert json.loads(writer.artifacts.check(response).read_bytes())["text"] == "received"
        assert not writer.model.evaluations


def test_evaluator_limit_retains_prior_gate_failure_without_automatic_retry(
    tmp_path: Path, git_helper: GitHelper, monkeypatch: pytest.MonkeyPatch,
) -> None:
    from dele.evaluator.baseline import WATCHED_TESTS
    from dele.evaluator.model import GateId, GateResult, GateStatus
    from dele.evaluator.run import EvaluationStop, write_stop
    from dele.resources.budget import ResourceStop

    env = experiment(tmp_path, git_helper)
    jobs: list[Evaluation] = []

    def stop(_control: Control, job: Evaluation) -> tuple[int, bytes]:
        jobs.append(job)
        job.out.mkdir()
        failure = GateResult(GateId.G3, GateStatus.FAIL, 1.0, None, (), {"failed_names": [WATCHED_TESTS[0]]})
        error = EvaluationStop(ResourceStop("memory", "メモリ上限", limit=True), {GateId.G3: failure})
        write_stop(error, job.out, job.receipt)
        return 3, b"stopped"

    monkeypatch.setattr(evaluate, "invoke", stop)
    with StateWriter.open(env.location, CONTEXT) as writer:
        result = run_once(writer, env.control, PatchWorker())
        assert result.stop_reason == StopReason.LIMIT and result.report and result.failed == 0
        text = result.report.read_text(encoding="utf-8")
        assert "| G3 | テスト | fail |" in text and "監視対象の再発" in text and WATCHED_TESTS[0] in text
        assert "resource-stop.json" in text and "一時領域を保持" in text
        assert resume(writer, env.control, result.run_id) == result
        job, = jobs
        assert job.target.is_dir() and (job.area / "tmp").is_dir() and not job.candidate.exists()
    assert verify(env.location).ok
