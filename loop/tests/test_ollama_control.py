"""Ollama の試行を状態・報告・読み取り口まで通す。実際のサービスや候補のコマンドは使わない。"""

import io
import json
import runpy
from collections.abc import Callable
from contextlib import nullcontext
from dataclasses import replace
from pathlib import Path
from typing import Any, cast

import pytest
from controller_support import CONTEXT, Experiment
from ollama_support import DIGEST, Service, completion, ollama_experiment, piece, simulated_evaluation
from support import GitHelper
from worker_support import REQUEST

from dele import cli
from dele.config import load_config
from dele.controller import evaluate, run
from dele.controller.result import Evaluation
from dele.controller.task import ROADMAP, Control
from dele.errors import ConfigError
from dele.resources.budget import START_BYTES, Budget, ResourceStop
from dele.resources.isolation import LinuxTools
from dele.state.artifacts import ArtifactMissing, ArtifactStore
from dele.state.location import StateLocation
from dele.state.lock import StateBusy, WriterLock
from dele.state.machine import AttemptRecord, RunRecord
from dele.state.model import AbortReason, FailReason, StepKind, StepState, StopReason
from dele.state.run import state_artifact
from dele.state.store import StateWriter, read_events, read_state, verify
from dele.worker import FakeWorker, PreparedCandidate, WorkerRequest, WorkerResponse, WorkerTimeout
from dele.worker.dependencies import LOCK, MANIFEST, MODEL
from dele.worker.ollama import OllamaWorker


def _install(env: Experiment, monkeypatch: pytest.MonkeyPatch) -> Service:
    def preflight(control: Control, directory: Path) -> None:
        assert control.base == env.control.base and directory == env.location.path

    def pinned(location: StateLocation) -> Control:
        assert location.path == env.location.path
        return env.control

    monkeypatch.setattr(run, "check_inference", preflight)
    monkeypatch.setattr(cli, "default_control", pinned)
    monkeypatch.setattr(evaluate, "invoke", simulated_evaluation)
    return Service(monkeypatch)


def _read(env: Experiment, digest: str) -> bytes:
    out = io.BytesIO()
    config = load_config(state_dir=str(env.location.path), config_path=None)
    state_artifact(config, CONTEXT, digest, out)
    return out.getvalue()


def _audit(env: Experiment, rid: str) -> dict[str, Any]:
    script = Path(__file__).resolve().parents[2] / "docs/dele/measurements/scripts/verify_ollama_run.py"
    inspect = cast(Callable[[Control, StateLocation, str], dict[str, Any]], runpy.run_path(str(script))["inspect_run"])
    before = read_events(env.location)
    report = inspect(env.control, env.location, rid)
    assert read_events(env.location) == before
    assert str(env.location.path.parent) not in json.dumps(report)
    return report


def _valid() -> str:
    return FakeWorker("correct").generate(REQUEST, timeout_seconds=1).text


def test_cli_timeout_then_pass_with_a_fresh_request_and_one_evaluation(
    tmp_path: Path, git_helper: GitHelper, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    env = ollama_experiment(tmp_path, git_helper)
    server = _install(env, monkeypatch)
    patch = _valid()
    server.replies = [[piece("途中の返答\n"), WorkerTimeout()], [completion(patch)]]
    args = ["--state-dir", str(env.location.path)]
    assert cli.main([*args, "run", "--worker", "ollama", "--json"]) == 0
    result: dict[str, Any] = json.loads(capsys.readouterr().out)
    assert result["attempts"] == 2 and result["failed"] == 1 and result["outcome"] == "passed"
    assert result["ref"] == "refs/dele/candidates/" + result["run_id"]
    assert env.control.repo.resolve_commit(result["ref"]) == result["commit"]
    assert cli.main([*args, "state", "events", "--json"]) == 0
    data: dict[str, Any] = json.loads(capsys.readouterr().out)
    assert data["schema"] == "dele.state.events/1"
    events: list[dict[str, Any]] = data["events"]
    starts = [e for e in events if e["kind"] == "step.started" and e["payload"]["step"] == "worker"]
    assert len(starts) == 2 and len(server.chats) == 4
    for i, event in enumerate(starts):
        intent = event["payload"]["intent"]
        assert intent["timeout_seconds"] == 600 and intent["model_id"] == MODEL
        assert intent["worker"] == "ollama" and intent["model_digest"] == DIGEST
        assert [a["name"] for a in event["artifacts"]] == ["worker-request.json"]
        request = json.loads(_read(env, intent["request"]))
        assert request["messages"] == server.chats[1 + 2 * i]["messages"]
        assert set(request["files"]) == {ROADMAP, MANIFEST, LOCK}
        message = request["messages"][-1]["content"]
        assert ("前回の不合格の分類は timeout" in message) == bool(i)
        assert "途中の返答" not in message and str(tmp_path) not in message
        finished = next(e for e in events if e["kind"] == "step.finished" and e["step_id"] == event["step_id"])
        summary = finished["payload"]["summary"]
        response = json.loads(_read(env, summary["response"]))
        if i == 0:
            assert summary["partial"] and summary["reason"] == "timeout" and "patch" not in summary
            assert response["text"] == "途中の返答\n"
        else:
            assert summary["released"] is True and summary["size_vram"] == server.model["size_vram"]
            assert summary["input_tokens"] == 1033 and summary["output_tokens"] == 5
            assert response["text"] == patch and _read(env, summary["patch"]) == patch.encode()
    report = Path(result["report"]).read_text(encoding="utf-8")
    assert all(field in report for field in (DIGEST, MODEL, "入力トークン数 1,033", "解放 確認済み", "bubblewrap", "G4"))
    assert str(tmp_path) not in report
    before = server.calls.copy()
    assert cli.main([*args, "resume", result["run_id"], "--json"]) == 0
    assert json.loads(capsys.readouterr().out) == result and server.calls == before
    assert cli.main([*args, "state", "events", "--after", str(data["last_seq"]), "--json"]) == 0
    assert not json.loads(capsys.readouterr().out)["events"]
    assert verify(env.location).ok
    audit = _audit(env, result["run_id"])
    first, second = audit["attempts"]
    assert first["partial"] is True and first["reason"] == "timeout" and "patch_sha256" not in first
    assert second["evaluation"]["isolation"] == "bubblewrap" and second["evaluation"]["unverified_gates"] == ["G4"]
    assert second["evaluation"]["crates"] == 619 and result["commit"] == audit["candidate_commit"]
    assert second["precheck"]["verdict"] == "pass" and second["precheck"]["notes"] == 0
    assert first["temporary"] == "none" and second["temporary"] == "removed"
    opened = {e["payload"]["step"]: e for e in events if e["kind"] == "step.started"}
    target = env.location.path / opened["evaluate"]["payload"]["intent"]["area"] / "target"
    target.mkdir()
    with pytest.raises(ValueError, match="target"):
        _audit(env, result["run_id"])
    target.rmdir()
    worktree = env.location.path / opened["worktree"]["payload"]["intent"]["path"]
    worktree.mkdir()
    with pytest.raises(ValueError, match="作業ツリー"):
        _audit(env, result["run_id"])
    assert worktree.is_dir() and server.calls == before


@pytest.mark.parametrize("reason", ["settings", "busy", "disk"])
def test_preflight_stops_before_any_server_query_under_shared_git_lock(
    tmp_path: Path, git_helper: GitHelper, monkeypatch: pytest.MonkeyPatch, reason: str,
) -> None:
    env = ollama_experiment(tmp_path, git_helper)
    service = Service(monkeypatch)
    common = env.control.evaluator.common_dir
    free = START_BYTES

    def budget(state: Path, git: Path) -> Budget:
        return Budget(state, git, available=lambda _: free)

    def shrink(*_: object) -> None:
        nonlocal free
        assert reason == "disk"
        with pytest.raises(StateBusy), WriterLock.for_evaluation(common):
            pytest.fail("事前検査がほかの評価と重なっています")
        free -= 1

    def unexpected(*_: object) -> None:
        pytest.fail("設定の不一致を見逃して分離確認を開始しました")

    if reason == "settings":
        settings = tmp_path / ".cargo"
        settings.mkdir()
        (settings / "config.toml").write_bytes(b"# SECRET")
        monkeypatch.setattr(LinuxTools, "discover", unexpected)
    else:
        monkeypatch.setattr(run, "check_inference", shrink)
    control = replace(env.control, new_budget=budget)
    with StateWriter.open(env.location, CONTEXT) as writer:
        with WriterLock.for_evaluation(common) if reason == "busy" else nullcontext():
            result = run.run_once(writer, control, OllamaWorker({}, tmp_path))
        assert result.exit_code == 3 and not result.attempt and result.failed == 0
        assert result.stop_reason == (StopReason.LIMIT if reason == "disk" else StopReason.ENVIRONMENT)
        assert run.resume(writer, control, result.run_id) == result
    stopped, = read_events(env.location)[1][-1].artifacts
    assert json.loads(_read(env, stopped.sha256))["resource"] == reason
    assert not service.calls and verify(env.location).ok and "SECRET" not in result.detail


@pytest.mark.parametrize("stage", ["disk", "sandbox", "input"])
def test_invalid_prerequisites_stop_before_model_or_attempt(
    stage: str, tmp_path: Path, git_helper: GitHelper, monkeypatch: pytest.MonkeyPatch,
) -> None:
    env = ollama_experiment(tmp_path, git_helper)
    service = _install(env, monkeypatch)

    def budget(state: Path, git: Path) -> Budget:
        return Budget(state, git, available=lambda _: START_BYTES - int(stage == "disk"))

    def fail(*_: object) -> None:
        assert stage != "disk"
        if stage == "input":
            raise ConfigError("SECRET")
        raise ResourceStop("isolation", "分離の条件が不足しています")

    monkeypatch.setattr(run, "check_inference", fail)
    control = replace(env.control, new_budget=budget)
    with StateWriter.open(env.location, CONTEXT) as writer:
        result = run.run_once(writer, control, OllamaWorker({}, tmp_path))
        assert not result.attempt and result.failed == 0 and result.exit_code == 3
        assert result.stop_reason == (StopReason.LIMIT if stage == "disk" else StopReason.ENVIRONMENT)
        assert "SECRET" not in result.detail and not writer.model.running
        assert run.resume(writer, control, result.run_id) == result
    assert not service.calls and verify(env.location).ok
    assert _audit(env, result.run_id)["attempts"] == []


@pytest.mark.parametrize("cause", ["disconnect", "context", "release", "limit"])
def test_environment_and_budget_preserve_response_and_do_not_apply(
    cause: str, tmp_path: Path, git_helper: GitHelper, monkeypatch: pytest.MonkeyPatch,
) -> None:
    env = ollama_experiment(tmp_path, git_helper)
    server = _install(env, monkeypatch)
    end: bytes | Exception = b'{"error":"SECRET"}\n'
    if cause == "context":
        end = completion(prompt_eval_count=24577)
    if cause == "limit":
        end = ResourceStop("time", "上限", limit=True)
    if cause == "release":
        end = completion()
        server.release = False
    server.replies = [[piece("受信済み\n"), end]]
    with StateWriter.open(env.location, CONTEXT) as writer:
        result = run.run_once(writer, env.control, OllamaWorker({}, tmp_path), timeout_seconds=0.5)
        assert result.attempt and result.attempt.reason == (AbortReason.LIMIT if cause == "limit" else AbortReason.ENVIRONMENT)
        assert not result.failed and result.report and not result.commit
        kinds = {s.kind: s for s in writer.model.steps.values()}
        assert StepKind.APPLY not in kinds and StepKind.EVALUATE not in kinds
        summary = kinds[StepKind.WORKER].summary
        assert summary and summary["partial"] == (cause != "release") and "patch" not in summary
        raw = _read(env, str(summary["response"]))
        assert b"SECRET" not in raw and json.loads(raw)["text"] == "受信済み\n"
        report = result.report.read_text(encoding="utf-8")
        assert "解放 未確認" in report and "SECRET" not in report
    assert len(server.chats) == 2 and verify(env.location).ok
    row, = _audit(env, result.run_id)["attempts"]
    assert row["outcome"] == "aborted" and "patch_sha256" not in row


def test_three_failed_replies_require_human_review_without_applying_partial_text(
    tmp_path: Path, git_helper: GitHelper, monkeypatch: pytest.MonkeyPatch,
) -> None:
    env = ollama_experiment(tmp_path, git_helper)
    server = _install(env, monkeypatch)
    server.replies = [
        [completion(_valid(), done_reason="length")], [completion("")], [completion("not a diff\n")],
    ]
    with StateWriter.open(env.location, CONTEXT) as writer:
        result = run.run_once(writer, env.control, OllamaWorker({}, tmp_path), timeout_seconds=12.5)
        assert result.failed == 3 and result.stop_reason == StopReason.NEEDS_HUMAN and result.exit_code == 1
        assert [a.reason for a in writer.model.attempts.values()] == [
            FailReason.PATCH_FAILED, FailReason.NO_CHANGE, FailReason.PATCH_FAILED,
        ]
        workers = [s for s in writer.model.steps.values() if s.kind == StepKind.WORKER]
        assert len(workers) == 3 and all(s.intent["timeout_seconds"] == 12.5 for s in workers)
        assert workers[0].summary and workers[0].summary["partial"] and "patch" not in workers[0].summary
        for worker, text in zip(workers[1:], [b"", b"not a diff\n"], strict=True):
            assert worker.summary and _read(env, str(worker.summary["patch"])) == text
        assert sum(s.kind == StepKind.APPLY for s in writer.model.steps.values()) == 2
        assert not writer.model.evaluations and not writer.model.commits
        assert run.resume(writer, env.control, result.run_id) == result
    assert len(server.chats) == 6 and verify(env.location).ok
    assert _audit(env, result.run_id)["stop_reason"] == "needs_human"


def test_pending_server_after_timeout_prevents_new_attempt(
    tmp_path: Path, git_helper: GitHelper, monkeypatch: pytest.MonkeyPatch,
) -> None:
    env = ollama_experiment(tmp_path, git_helper)
    server = _install(env, monkeypatch)
    server.replies = [[piece("残った部分"), WorkerTimeout()]]
    server.release = False
    with StateWriter.open(env.location, CONTEXT) as writer:
        result = run.run_once(writer, env.control, OllamaWorker({}, tmp_path))
        assert result.failed == 1 and result.stop_reason == StopReason.ENVIRONMENT and result.exit_code == 3
        assert result.attempt and result.attempt.reason == FailReason.TIMEOUT
        assert result.report and "応答 一部" in result.report.read_text(encoding="utf-8")
        assert len(writer.model.attempts) == 1 and len(server.chats) == 2
    assert verify(env.location).ok


def test_crash_leaves_request_readable_and_resume_does_not_touch_server(
    tmp_path: Path, git_helper: GitHelper, monkeypatch: pytest.MonkeyPatch,
) -> None:
    env = ollama_experiment(tmp_path, git_helper)
    server = _install(env, monkeypatch)

    def crash(_self: OllamaWorker, request: WorkerRequest, *, timeout_seconds: float) -> WorkerResponse:
        _, events = read_events(env.location)
        event = events[-1]
        assert event.kind.value == "step.started" and event.payload["step"] == "worker"
        ref, = event.artifacts
        stored = json.loads(_read(env, ref.sha256))
        assert ref.name == "worker-request.json" and stored["messages"][-1]["content"] == request.messages[-1].content
        raise KeyboardInterrupt

    monkeypatch.setattr(OllamaWorker, "generate", crash)
    with StateWriter.open(env.location, CONTEXT) as writer, pytest.raises(KeyboardInterrupt):
        run.run_once(writer, env.control, OllamaWorker({}, tmp_path))
    rid = read_state(env.location).running
    assert rid
    before = server.calls.copy()
    with StateWriter.open(env.location, CONTEXT) as writer:
        result = run.resume(writer, env.control, rid)
        assert result.failed == 0 and result.attempt and result.attempt.reason == AbortReason.INTERRUPTED
        assert result.report and "worker-request.json" in result.report.read_text(encoding="utf-8")
        assert run.resume(writer, env.control, rid) == result
        assert not writer.model.evaluations and not writer.model.commits
    assert server.calls == before and verify(env.location).ok
    row, = _audit(env, rid)["attempts"]
    assert "request_sha256" in row and "response_sha256" not in row and not server.chats


@pytest.mark.parametrize("cause", ["same_tree", "before_commit", "downgrade", "reload", "version"])
def test_evaluation_cannot_be_repeated_or_run_without_proof_or_saved_after_stop(
    cause: str, tmp_path: Path, git_helper: GitHelper, monkeypatch: pytest.MonkeyPatch,
) -> None:
    env = ollama_experiment(tmp_path, git_helper)
    server = _install(env, monkeypatch)
    server.replies = [[completion(_valid())]]
    jobs: list[Evaluation] = []

    def invoke(control: Control, job: Evaluation) -> tuple[int, bytes]:
        jobs.append(job)
        return simulated_evaluation(control, job, build_error=cause == "same_tree")

    def stop(*_: object) -> None:
        raise ResourceStop("time", "保存前の制限", limit=True)

    monkeypatch.setattr(evaluate, "invoke", invoke)
    if cause == "before_commit":
        monkeypatch.setattr(run, "save_candidate", stop)
    if cause in ("downgrade", "reload", "version"):
        def changed(writer: StateWriter, attempt: AttemptRecord, control: Control, prepared: PreparedCandidate) -> bool:
            if cause == "downgrade":
                prepared = replace(prepared, isolated=False)
            elif cause == "reload":
                server.loaded = True
            else:
                server.version = "0.50.1"
            return evaluate.evaluate_candidate(writer, attempt, control, prepared)

        monkeypatch.setattr(run, "evaluate_candidate", changed)
    with StateWriter.open(env.location, CONTEXT) as writer:
        result = run.run_once(writer, env.control, OllamaWorker({}, tmp_path))
        assert result.exit_code == 3 and result.attempt and not writer.model.commits
        assert result.failed == int(cause == "same_tree")
        if cause in ("downgrade", "reload", "version"):
            assert not jobs and result.attempt.reason == AbortReason.ENVIRONMENT
            assert any(s.kind == StepKind.EVALUATE and s.state == StepState.ERROR for s in writer.model.steps.values())
        else:
            assert len(jobs) == 1 and jobs[0].isolated and result.attempt.reason == AbortReason.LIMIT
        calls = server.calls.copy()
        assert run.resume(writer, env.control, result.run_id) == result
        assert server.calls == calls and len(jobs) <= 1
    assert verify(env.location).ok
    if cause == "downgrade":
        with pytest.raises(ValueError, match="分離指定"):
            _audit(env, result.run_id)
    else:
        assert _audit(env, result.run_id)["candidate_commit"] is None


def test_cli_rejects_mixed_workers_nonpositive_timeouts_and_resume_overrides(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert cli.main(["run", "--worker", "ollama", "--scenario", "correct"]) == 2
    assert "--scenario" in capsys.readouterr().err
    parser = cli.build_parser()
    for args in [
        ["run", "--worker-timeout", "0"], ["run", "--worker-timeout", "inf"],
        ["run", "--worker-timeout", "nan"], ["resume", "run-1", "--worker", "fake"],
        ["resume", "run-1", "--worker-timeout", "6"],
    ]:
        with pytest.raises(SystemExit) as caught:
            parser.parse_args(args)
        assert caught.value.code == 2


@pytest.mark.parametrize("mode", ["pass", "fail", "no_evidence", "no_space"])
def test_reference_measurement_never_infers_publishes_or_counts_a_trial(
    tmp_path: Path, git_helper: GitHelper, monkeypatch: pytest.MonkeyPatch, mode: str,
) -> None:
    env = ollama_experiment(tmp_path, git_helper)
    service = _install(env, monkeypatch)
    jobs: list[Evaluation] = []

    def invoke(control: Control, job: Evaluation) -> tuple[int, bytes]:
        jobs.append(job)
        assert job.isolated
        for path in (ROADMAP, LOCK, MANIFEST):
            assert (job.candidate / path).read_bytes() == control.repo.blob(f"{control.base}:{path}")
        if mode == "no_evidence":
            job.out.mkdir()
            return 0, b"missing"
        return simulated_evaluation(control, job, build_error=mode == "fail")

    def limited(state: Path, git: Path) -> Budget:
        return Budget(state, git, available=lambda _: START_BYTES - 1)

    monkeypatch.setattr(evaluate, "invoke", invoke)
    script = Path(__file__).resolve().parents[2] / "docs/dele/measurements/scripts/check_ollama_baseline.py"
    measure = cast(Callable[[StateWriter, Control], tuple[int, dict[str, Any]]], runpy.run_path(str(script))["measure"])
    with StateWriter.open(env.location, CONTEXT) as writer:
        if mode == "no_space":
            with pytest.raises(ResourceStop) as error:
                measure(writer, replace(env.control, new_budget=limited))
            assert error.value.code == "disk" and not service.calls and not jobs
        elif mode == "no_evidence":
            with pytest.raises(ValueError, match="結果"):
                measure(writer, env.control)
            assert jobs[0].target.exists() and (jobs[0].area / "tmp").exists()
        else:
            code, summary = measure(writer, env.control)
            assert summary["verdict"] == mode and code == int(mode == "fail")
            job, = jobs
            assert json.loads((job.area / "baseline.json").read_bytes()) == summary
            assert summary["gates"]["G4"] == "known_failure" and summary["isolation"] == "bubblewrap"
            if mode == "pass":
                assert summary["crates"] == 645
            assert not job.target.exists() and not (job.area / "tmp").exists()
            assert (job.out / "result.json").is_file() and not job.candidate.exists()
            assert str(tmp_path) not in json.dumps(summary)
    assert not service.chats and not read_state(env.location).runs and verify(env.location).ok
    assert not env.control.repo.run("for-each-ref", "refs/dele/candidates")
    if jobs:
        assert not jobs[0].candidate.exists()


def test_audit_detects_replaced_artifact_after_store_verification(
    tmp_path: Path, git_helper: GitHelper, monkeypatch: pytest.MonkeyPatch,
) -> None:
    env = ollama_experiment(tmp_path, git_helper)
    service = _install(env, monkeypatch)

    def no_space(state: Path, git: Path) -> Budget:
        return Budget(state, git, available=lambda _: 0)

    with StateWriter.open(env.location, CONTEXT) as writer:
        result = run.run_once(writer, replace(env.control, new_budget=no_space), OllamaWorker({}, tmp_path))
    assert result.stop_reason == StopReason.LIMIT and not service.calls
    assert _audit(env, result.run_id)["attempts"] == []
    policy, = read_events(env.location)[1][0].artifacts
    path = ArtifactStore(env.location).check(policy)
    original = path.read_bytes()
    changed = original.replace(b"600.0", b"601.0")
    assert original != changed and len(original) == len(changed)
    initial = Control.check

    def replace_after_verify(self: Control, run_record: RunRecord) -> None:
        initial(self, run_record)
        path.write_bytes(changed)

    monkeypatch.setattr(Control, "check", replace_after_verify)
    with pytest.raises(ArtifactMissing):
        _audit(env, result.run_id)
    assert not service.calls
