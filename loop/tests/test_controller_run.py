"""一試行を最後まで進める流れと、確定の前後で止まった実行の再開。"""

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
from controller_support import CONTEXT, PatchWorker, experiment, simulate, start
from support import GitHelper
from worker_support import add_file

from dele import cli
from dele.controller import evaluate
from dele.controller.outcome import decide
from dele.controller.result import Evaluation
from dele.controller.run import resume, run_once
from dele.controller.task import WATCHED_TESTS, Control
from dele.errors import ConfigError
from dele.evaluator.model import JsonObject
from dele.state.location import StateLocation
from dele.state.machine import StepRecord
from dele.state.model import (
    AbortReason, AttemptState, Event, EventKind as K, FailReason, RunState, StepKind, StepState, precheck_summary,
)
from dele.state.steps import record_step
from dele.state.store import AppendResult, StateWriter, read_state, verify
from dele.textio import child_env
from dele.worker import FakeWorker, WorkerCrash, WorkerRequest, WorkerResponse, prepare_candidate


@pytest.mark.parametrize(("options", "expected"), [([], 3600.0), (["--eval-timeout", "7200.5"], 7200.5)])
def test_cli_run_resume_and_reference(
    options: list[str], expected: float,
    tmp_path: Path, git_helper: GitHelper, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    env = experiment(tmp_path, git_helper)
    calls: list[str] = []

    def patch(worker: FakeWorker, request: WorkerRequest, *, timeout_seconds: float) -> WorkerResponse:
        assert timeout_seconds == 1.0
        calls.append(worker.name)
        return PatchWorker().generate(request, timeout_seconds=timeout_seconds)

    def default_control(_location: StateLocation) -> Control:
        return env.control

    monkeypatch.setattr(FakeWorker, "generate", patch)
    monkeypatch.setattr(cli, "default_control", default_control)
    monkeypatch.setattr(evaluate, "invoke", simulate)
    args = ["--state-dir", str(env.location.path)]
    assert cli.main([*args, "run", "--scenario", "duplicate", *options, "--json"]) == 0
    result: dict[str, Any] = json.loads(capsys.readouterr().out)
    assert result["state"] == "completed" and result["outcome"] == "passed"
    assert result["commit"] == env.control.repo.resolve_commit(result["ref"])
    report = Path(result["report"])
    text = report.read_text(encoding="utf-8")
    assert "未検証" in text and "G4" in text and "645" in text and "candidate.patch" in text
    assert "worker-request.json" in text and "worker-response.json" in text and "resources.json" in text
    assert "G3-test.log" in text and "result.json" in text and str(tmp_path) not in text
    assert result["commit"] in text and result["ref"] in text
    before = read_state(env.location)
    assert len(before.attempts) == len(before.tasks) == 1
    assert [s.kind for s in before.steps.values()] == list(StepKind)
    evaluation = before.steps[before.evaluations[result["attempt_id"]]]
    assert evaluation.intent["timeout_seconds"] == expected
    before_evaluation = evaluation.intent["resources"]
    assert isinstance(before_evaluation, dict) and before_evaluation["memory_poll_ms"] == 100
    assert "記録した時点は掃除前" in text and "確認間隔 100 ms" in text
    assert not list((env.location.path / "w").iterdir())
    assert cli.main([*args, "resume", result["run_id"], "--json"]) == 0
    assert json.loads(capsys.readouterr().out) == result
    assert read_state(env.location).last_seq == before.last_seq and calls == ["fake/duplicate"]
    assert cli.main([*args, "state", "verify"]) == 0


@pytest.mark.parametrize("scenario", ["bad_patch", "no_change", "timeout", "rejected", "watched", "missing"])
def test_nonpassing_attempts_stop_with_evidence_and_do_not_publish(
    tmp_path: Path, git_helper: GitHelper, monkeypatch: pytest.MonkeyPatch, scenario: str,
) -> None:
    env = experiment(tmp_path, git_helper)

    def invoke(control: Control, job: Evaluation) -> tuple[int, bytes]:
        if scenario == "missing":
            job.out.mkdir()
            return 0, b"missing result"
        assert scenario == "watched"
        return simulate(control, job, failing=WATCHED_TESTS[3])

    monkeypatch.setattr(evaluate, "invoke", invoke)
    worker = (PatchWorker(add_file("loop/test.py")) if scenario == "rejected"
              else PatchWorker() if scenario in {"watched", "missing"} else FakeWorker(scenario))
    reasons = {
        "bad_patch": FailReason.PATCH_FAILED, "no_change": FailReason.NO_CHANGE, "timeout": FailReason.TIMEOUT,
        "rejected": FailReason.PRECHECK_REJECTED, "watched": FailReason.GATE_FAILED, "missing": AbortReason.ENVIRONMENT,
    }
    with StateWriter.open(env.location, CONTEXT) as writer:
        result = run_once(writer, env.control, worker, timeout_seconds=0.01)
        first = next(iter(writer.model.attempts.values()))
        assert result.state == RunState.STOPPED and result.attempt and first.reason == reasons[scenario]
        if scenario == "watched":
            assert result.attempt.reason == AbortReason.LIMIT and result.failed == 1
        else:
            assert result.attempt.reason == reasons[scenario]
            assert result.failed == (0 if scenario == "missing" else 3)
        assert result.exit_code == (3 if scenario in {"missing", "watched"} else 1)
        assert result.report and not result.commit
        text = result.report.read_text(encoding="utf-8")
        if scenario == "watched":
            previous = writer.model.latest_step(first.attempt_id)
            assert previous and previous.kind == StepKind.REPORT
            ref, = writer.event_artifacts(previous.seq)
            first_report = writer.artifacts.check(ref).read_text(encoding="utf-8")
            assert "**監視対象の再発**" in first_report and WATCHED_TESTS[3] in first_report
            assert ref.sha256 in text and "停滞" in text
        if scenario == "rejected":
            assert "precheck.json" in text and "reject" in text
        if scenario == "missing":
            assert "evaluator.log" in text and "結果が無い" in text and "result.json" not in text
        seq = writer.model.last_seq
        assert resume(writer, env.control, result.run_id) == result and writer.model.last_seq == seq
    assert verify(env.location).ok
    assert not env.control.repo.run("for-each-ref", "refs/dele")
    assert not list((env.location.path / "w").iterdir())


def test_crashed_worker_leaves_no_duplicate_action(tmp_path: Path, git_helper: GitHelper) -> None:
    env = experiment(tmp_path, git_helper)
    with StateWriter.open(env.location, CONTEXT) as writer:
        with pytest.raises(WorkerCrash):
            run_once(writer, env.control, FakeWorker("crash"))
        with pytest.raises(ConfigError, match="未完"):
            run_once(writer, env.control, PatchWorker())
        rid = writer.model.running
        assert rid and len(list((env.location.path / "w").iterdir())) == 1
    with StateWriter.open(env.location, CONTEXT) as reopened:
        result = resume(reopened, env.control, rid)
        assert result.attempt and result.attempt.reason == AbortReason.INTERRUPTED
        assert result.report and "abandoned" in result.report.read_text(encoding="utf-8")
        assert "記録した時点は試行開始時" in result.report.read_text(encoding="utf-8")
        assert not list((env.location.path / "w").iterdir())
        assert len(reopened.model.attempts) == 1
        assert not reopened.model.evaluations


@pytest.mark.parametrize("boundary", ["evaluate", "after_eval", "commit", "cleanup", "report", "attempt", "task"])
def test_resume_reconciles_commit_and_finishes_once(
    tmp_path: Path, git_helper: GitHelper, monkeypatch: pytest.MonkeyPatch, boundary: str,
) -> None:
    env = experiment(tmp_path, git_helper)
    original = StateWriter.append
    calls: list[Evaluation] = []

    def invoke(control: Control, job: Evaluation) -> tuple[int, bytes]:
        calls.append(job)
        return simulate(control, job)

    def interrupt(self: StateWriter, event: Event) -> AppendResult:
        kind = self.model.step_kind(event.step_id)
        if event.kind == K.STEP_FINISHED and kind and kind.value == boundary:
            raise KeyboardInterrupt
        if boundary == "after_eval" and event.kind == K.STEP_STARTED and event.payload.get("step") == "commit":
            raise KeyboardInterrupt
        if ((boundary == "attempt" and event.kind == K.TASK_PASSED)
                or (boundary == "task" and event.kind == K.RUN_COMPLETED)):
            raise KeyboardInterrupt
        return original(self, event)

    monkeypatch.setattr(evaluate, "invoke", invoke)
    with monkeypatch.context() as hook:
        hook.setattr(StateWriter, "append", interrupt)
        with StateWriter.open(env.location, CONTEXT) as writer:
            with pytest.raises(KeyboardInterrupt):
                run_once(writer, env.control, PatchWorker())
            rid = writer.model.running
            assert rid
    with StateWriter.open(env.location, CONTEXT) as reopened:
        result = resume(reopened, env.control, rid)
        assert result.report and result.attempt
        if boundary in {"evaluate", "after_eval"}:
            assert "記録した時点は評価前" in result.report.read_text(encoding="utf-8")
            assert result.attempt.reason == AbortReason.INTERRUPTED and not result.ref
        else:
            assert result.attempt.state == AttemptState.PASSED and result.ref
            assert env.control.repo.resolve_commit(result.ref) == result.commit
        seq = reopened.model.last_seq
        assert resume(reopened, env.control, rid) == result and reopened.model.last_seq == seq
        assert len(calls) == 1 and len(reopened.model.attempts) == 1
        assert not calls[0].candidate.exists()
        assert sum(s.kind == StepKind.REPORT and s.state == StepState.SUCCEEDED for s in reopened.model.steps.values()) == 1
    assert verify(env.location).ok


def test_no_work_started_is_closed_without_scheduling_a_worker(tmp_path: Path, git_helper: GitHelper) -> None:
    env = experiment(tmp_path, git_helper)
    with StateWriter.open(env.location, CONTEXT) as writer:
        attempt = start(writer, env.control)
        result = resume(writer, env.control, attempt.run_id)
        assert result.attempt and result.attempt.reason == AbortReason.INTERRUPTED
        assert all(s.kind == StepKind.REPORT for s in writer.model.steps.values())


def test_recovery_refuses_changed_owner_after_worker_crash(tmp_path: Path, git_helper: GitHelper) -> None:
    env = experiment(tmp_path, git_helper)
    with StateWriter.open(env.location, CONTEXT) as writer:
        attempt = start(writer, env.control)
        with pytest.raises(WorkerCrash):
            with prepare_candidate(writer, attempt.attempt_id, FakeWorker("crash"), env.control.request(),
                                   evaluator=env.control.evaluator, timeout_seconds=1):
                pytest.fail("中断するはずです")
        root = next((env.location.path / "w").iterdir())
        moved = root.rename(tmp_path / "original")
        root.mkdir()
        (root / ".git").write_bytes((moved / ".git").read_bytes())
        with pytest.raises(ConfigError, match="所有"):
            resume(writer, env.control, attempt.run_id)
        assert (root / ".git").exists() and writer.model.running == attempt.run_id


@pytest.mark.parametrize("candidate", [False, True])
def test_evaluation_error_classification_does_not_depend_on_cleanup(candidate: bool) -> None:
    step = StepRecord("r", "t", "a", "s", StepKind.EVALUATE, {}, StepState.ERROR, {"candidate_error": candidate})
    cleanup = StepRecord("r", "t", "a", "c", StepKind.CLEANUP, {}, StepState.SUCCEEDED)
    result = decide([step])
    assert result == decide([step, cleanup])
    assert result.reason == (FailReason.CANDIDATE_ERROR if candidate else AbortReason.ENVIRONMENT)


def test_report_highlights_n5_beyond_first_twenty_notes(tmp_path: Path, git_helper: GitHelper) -> None:
    env = experiment(tmp_path, git_helper)
    with StateWriter.open(env.location, CONTEXT) as writer:
        attempt = start(writer, env.control)
        report: JsonObject = {
            "schema": "dele.precheck/2", "verdict": "pass", "changes": [],
            "findings": [
                {"rule": code, "decision": "note", "path": "fav/Cargo.toml", "detail": "変更"}
                for code in ["N1"] * 20 + ["N5"]
            ],
        }
        with record_step(writer, attempt, StepKind.PRECHECK, {}) as step:
            step.status, step.summary = precheck_summary(report)
            step.artifacts = (writer.artifacts.put_bytes(json.dumps(report).encode(), "precheck.json"),)
        assert len(writer.model.notes) == 20
        assert all(n.rule != "N5" for n in writer.model.notes.values())
        result = resume(writer, env.control, attempt.run_id)
        assert result.report
        body = result.report.read_text(encoding="utf-8")
        assert "**N5 要確認" in body and "N5 が 1 件" in body and "印の続き" in body


@pytest.mark.parametrize(("when", "exit_code"), [("before", 43), ("after", 44)])
def test_process_exit_during_database_commit(tmp_path: Path, git_helper: GitHelper, when: str, exit_code: int) -> None:
    env = experiment(tmp_path, git_helper)
    c = env.control
    with StateWriter.open(env.location, CONTEXT) as writer:
        attempt = start(writer, c)
    child = Path(__file__).with_name("controller_child.py")
    proc = subprocess.run(
        [sys.executable, str(child), str(env.location.path), str(c.evaluator.root), c.base, when],
        env=child_env(), stdin=subprocess.DEVNULL, capture_output=True, timeout=90, check=False,
    )
    assert proc.returncode == exit_code, proc.stderr
    assert len(list((env.location.path / "w").iterdir())) == 1
    with StateWriter.open(env.location, CONTEXT) as reopened:
        last = reopened.model.latest_step(attempt.attempt_id)
        assert last
        if when == "before":
            assert last.kind == StepKind.EVALUATE and last.state == StepState.SUCCEEDED
        else:
            assert last.kind == StepKind.COMMIT and last.state == StepState.OPEN
        result = resume(reopened, c, attempt.run_id)
        assert result.attempt and result.report
        if when == "after":
            assert result.commit == last.intent["expected_commit"] and result.attempt.state == AttemptState.PASSED
        else:
            assert result.attempt.reason == AbortReason.INTERRUPTED and not result.commit
        assert resume(reopened, c, attempt.run_id) == result
    assert verify(env.location).ok
    assert not list((env.location.path / "w").iterdir())
