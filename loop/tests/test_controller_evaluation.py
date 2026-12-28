"""実物の Git と評価器、偽の cargo で評価の受け渡しを検査する。"""

import json
import os
import subprocess
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest
from controller_support import CONTEXT, PatchWorker, experiment, simulate, start
from support import GitHelper
from worker_support import add_file

from dele.controller import evaluate
from dele.controller.result import Evaluation, ResultError, read_evidence
from dele.controller.task import WATCHED_TESTS, Control
from dele.errors import ConfigError
from dele.evaluator.run import write_stop
from dele.evaluator.workspace import GitError
from dele.resources.budget import ResourceStop
from dele.state.artifacts import ArtifactStore
from dele.state.lock import StateBusy, WriterLock
from dele.state.model import StepKind, StepState
from dele.state.store import StateWriter
from dele.worker import PreparedCandidate, prepare_candidate


def test_invoke_forwards_per_command_timeout(
    tmp_path: Path, git_helper: GitHelper, monkeypatch: pytest.MonkeyPatch,
) -> None:
    env = experiment(tmp_path, git_helper)
    control = replace(env.control, eval_timeout_seconds=7200.5)
    job = Evaluation(tmp_path / "candidate", tmp_path / "evaluation", "a" * 64)

    def capture(args: list[str], **kwargs: object) -> subprocess.CompletedProcess[bytes]:
        assert args[args.index("--timeout") + 1] == "7200.5"
        assert "--gate" not in args
        assert kwargs["data"] == job.receipt.encode("ascii") and job.receipt not in args
        return subprocess.CompletedProcess(args, 1, b"output")

    monkeypatch.setattr(evaluate, "command", capture)
    assert evaluate.invoke(control, job) == (1, b"output")


@pytest.mark.parametrize("failing", [None, WATCHED_TESTS[0], "tests::alpha"])
def test_records_gate_results_and_does_not_retry_flaky_tests(
    tmp_path: Path, git_helper: GitHelper, monkeypatch: pytest.MonkeyPatch, failing: str | None,
) -> None:
    env = experiment(tmp_path, git_helper)
    control = env.control
    jobs: list[Evaluation] = []

    def invoke(origin: Control, job: Evaluation) -> tuple[int, bytes]:
        assert (job.area / "tmp").is_dir() and len(job.receipt) == 64
        with pytest.raises(StateBusy), WriterLock(origin.evaluator.common_dir / "dele-eval"):
            pytest.fail("評価が重なっています")
        jobs.append(job)
        return simulate(origin, job, failing=failing)

    monkeypatch.setattr(evaluate, "invoke", invoke)
    with StateWriter.open(env.location, CONTEXT) as writer:
        attempt = start(writer, control)
        with prepare_candidate(writer, attempt.attempt_id, PatchWorker(), control.request(),
                               timeout_seconds=1, evaluator=control.evaluator) as ready:
            assert isinstance(ready, PreparedCandidate)
            assert evaluate.check_candidate(writer, attempt, control, ready)
            assert evaluate.evaluate_candidate(writer, attempt, control, ready) == (failing is None)
        step = writer.model.steps[writer.model.evaluations[attempt.attempt_id]]
        assert step.summary and step.summary["tree"] == ready.tree and len(jobs) == 1
        assert step.summary["unverified_gates"] == ["G4"]
        assert step.summary["watched_failures"] == ([failing] if failing in WATCHED_TESTS else [])
        assert step.state == (StepState.SUCCEEDED if failing is None else StepState.FAILED)
        refs = writer.event_artifacts(step.seq)
        names = {ref.name for ref in refs}
        assert {"result.json", "evaluator.log", "test-names.txt", "fav-test-names.json"} <= names
        assert any(name.endswith("-G3-test.log") for name in names)
        assert not any("G4-" in name for name in names)
        for ref in refs:
            writer.artifacts.verify_file(ref)


def test_rejection_has_evidence_and_no_evaluation(tmp_path: Path, git_helper: GitHelper) -> None:
    env = experiment(tmp_path, git_helper)
    control = env.control
    with StateWriter.open(env.location, CONTEXT) as writer:
        attempt = start(writer, control)
        with prepare_candidate(writer, attempt.attempt_id, PatchWorker(add_file("loop/inject.py")), control.request(),
                               timeout_seconds=1, evaluator=control.evaluator) as ready:
            assert isinstance(ready, PreparedCandidate)
            assert not evaluate.check_candidate(writer, attempt, control, ready)
            step = writer.model.latest_step(attempt.attempt_id)
            assert step and step.kind == StepKind.PRECHECK and step.summary and step.summary["reject_rules"]
            assert writer.event_artifacts(step.seq)[0].name == "precheck.json"
        assert not writer.model.evaluations


def test_change_after_precheck_blocks_launch(tmp_path: Path, git_helper: GitHelper) -> None:
    env = experiment(tmp_path, git_helper)
    control = env.control
    with StateWriter.open(env.location, CONTEXT) as writer:
        attempt = start(writer, control)
        with prepare_candidate(writer, attempt.attempt_id, PatchWorker(), control.request(),
                               timeout_seconds=1, evaluator=control.evaluator) as ready:
            assert isinstance(ready, PreparedCandidate)
            assert evaluate.check_candidate(writer, attempt, control, ready)
            (ready.candidate.root / "extra").write_bytes(b"new")
            with pytest.raises(GitError, match="期待した木"):
                evaluate.evaluate_candidate(writer, attempt, control, ready)
        assert writer.model.steps[writer.model.evaluations[attempt.attempt_id]].state == StepState.ERROR


def test_refuse_replay_or_inconsistent_evidence(tmp_path: Path, git_helper: GitHelper) -> None:
    env = experiment(tmp_path, git_helper)
    control = env.control
    store = ArtifactStore(env.location)
    root = git_helper.add_worktree(control.evaluator.root, tmp_path / "candidate")
    git_helper.run("switch", "--detach", control.base, cwd=root)
    job = Evaluation(root, tmp_path / "job", "b" * 64)
    job.area.mkdir()
    code, _ = simulate(control, job)
    path = job.out / "result.json"
    original = path.read_bytes()
    assert read_evidence(control, job, code, store).status == StepState.SUCCEEDED
    with pytest.raises(ResultError, match="照合"):
        read_evidence(control, replace(job, receipt="a" * 64), code, store)
    with pytest.raises(ResultError, match="終了コード"):
        read_evidence(control, job, 1, store)
    with pytest.raises(ResultError, match="対象"):
        read_evidence(control, replace(job, candidate=tmp_path), code, store)
    for field in ("unverified_gates", "complete", "gates", "verdict", "dirty", "known_failure", "log", "step_exit",
                  "missing_step", "test_failed", "failed_name", "unverified_tests", "unexpected", "metadata"):
        report: dict[str, Any] = json.loads(original)
        if field == "dirty":
            report["evaluator"]["dirty"] = ["extra"]
        elif field == "known_failure":
            report["gates"][1]["status"] = field
        elif field == "log":
            report["gates"][0]["steps"][0]["log"] = "logs/../../other"
        elif field == "step_exit":
            report["gates"][0]["steps"][0]["exit_code"] = 7
        elif field == "missing_step":
            report["gates"][2]["steps"].pop()
        elif field == "test_failed":
            report["gates"][2]["details"]["failed"] = 1
        elif field == "failed_name":
            report["gates"][2]["details"]["failed_names"] = [WATCHED_TESTS[0]]
        elif field == "unverified_tests":
            report["gates"][2]["details"]["result_lines"] = 0
        elif field == "unexpected":
            report["gates"][7]["details"]["unexpected"] = 1
        elif field == "metadata":
            report["gates"][7]["details"]["git_meta_changed"] = ["refs"]
        else:
            report[field] = [] if field != "complete" else False
        path.write_bytes(json.dumps(report).encode())
        with pytest.raises(ResultError):
            read_evidence(control, job, code, store)
    path.write_bytes(original)
    alias = tmp_path / "alias"
    os.link(path, alias)
    with pytest.raises(ConfigError, match="ハードリンク"):
        read_evidence(control, job, code, store)
    alias.unlink()
    for name in ("test-names.txt", "ignored-test-names.txt", "fav-test-names.json"):
        names = job.out / name
        saved = names.read_bytes()
        names.unlink()
        with pytest.raises(ResultError, match="一覧"):
            read_evidence(control, job, code, store)
        names.write_bytes(saved)
    next((job.out / "logs").glob("*-G1-build.log")).unlink()
    with pytest.raises(ResultError, match="ログが欠け"):
        read_evidence(control, job, code, store)
    path.unlink()
    with pytest.raises(ResultError, match="結果が無い"):
        read_evidence(control, job, code, store)


def test_precheck_uses_pinned_tree_even_with_git_replacement(tmp_path: Path, git_helper: GitHelper) -> None:
    env = experiment(tmp_path, git_helper)
    control = env.control
    git_helper.run("replace", control.base, control.commit, cwd=control.evaluator.root)
    with StateWriter.open(env.location, CONTEXT) as writer:
        attempt = start(writer, control)
        with prepare_candidate(writer, attempt.attempt_id, PatchWorker(), control.request(),
                               timeout_seconds=1, evaluator=control.evaluator) as ready:
            assert isinstance(ready, PreparedCandidate)
            assert evaluate.check_candidate(writer, attempt, control, ready)
            step = writer.model.latest_step(attempt.attempt_id)
            assert step and step.kind == StepKind.PRECHECK
            ref, = writer.event_artifacts(step.seq)
            report = json.loads(writer.artifacts.check(ref).read_bytes())
            assert [entry["path"] for entry in report["changes"]] == ["a.txt"]


def test_evaluator_stop_requires_this_receipt_and_an_error_exit(tmp_path: Path, git_helper: GitHelper) -> None:
    env = experiment(tmp_path, git_helper)
    job = Evaluation(tmp_path / "candidate", tmp_path / "evaluation", "a" * 64)
    job.out.mkdir(parents=True)
    store = ArtifactStore(env.location)
    # 表示用の値には停止の判断をさせない。
    (job.out / "progress.json").write_bytes(b'{"state":"failed","code":"memory"}')
    with pytest.raises(ResultError):
        read_evidence(env.control, job, 3, store)

    error = ResourceStop("memory", "子孫のメモリ上限", limit=True)
    write_stop(error, job.out, "b" * 64)
    with pytest.raises(ResultError, match="照合"):
        read_evidence(env.control, job, 3, store)

    write_stop(error, job.out, job.receipt)
    with pytest.raises(ResultError):
        read_evidence(env.control, job, 1, store)
    stopped = read_evidence(env.control, job, 3, store)
    assert stopped.status == StepState.ERROR and stopped.summary["cause"] == "limit"
    assert stopped.summary["resource"] == "memory" and stopped.summary["detail"] == str(error)
    assert stopped.artifacts[0].name == "resource-stop.json"
