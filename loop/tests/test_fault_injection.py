"""ADR-002 の受け入れ試験。同梱の Worker とパッチで配送から報告・再開までを通す。"""

import json
import subprocess
import sys
import tomllib
from pathlib import Path
from unittest.mock import patch

import pytest
from controller_support import CONTEXT, Experiment, experiment, simulate
from process_support import assert_stopped, terminate_writer, wait_for_heartbeat, wait_for_release
from support import GitHelper

from dele.controller import evaluate, run
from dele.controller.result import Evaluation
from dele.controller.run import RunResult, resume, run_once
from dele.controller.task import TASK_KEY, TASK_PATH, Control
from dele.resources.process import ACTIVE
from dele.state.artifacts import ArtifactStore
from dele.state.lock import StateBusy
from dele.state.machine import StateModel, TaskRecord, task_by_key
from dele.state.model import (
    AbortReason, AttemptState, EventKind as K, FailReason, RunState, StepKind as S, StepState, StopReason, StoredEvent,
    TaskState,
)
from dele.state.store import StateWriter, read_events, read_state, verify
from dele.textio import child_env
from dele.worker import FakeWorker, Scenario
from dele.worker.model import artifact_bytes

# 9f319ac の変更対象だけを固定。未コミットの内容や autocrlf に左右されず、同じ blob を含む浅い複製でも動く。
BASE_FILES = {
    "fav/Cargo.lock": "01877356f0b279d653ca861387cda63a64018f1e",
    "fav/Cargo.toml": "f872238d1ae07488240754fc6f47264bb3277fc8",
    "fav/src/lib.rs": "6da2f6bdab8eb29c0ee8474cd86ba0e69a83dd57",
    "fav/src/lint.rs": "4e3b4078caf8b3372e08f554178c120a9a358cf8",
    "loop/src/dele/__init__.py": "4e22efd9d2eb7b16f8c4471e079e63408f4f64d1",
}


@pytest.fixture
def lab(tmp_path: Path, git_helper: GitHelper) -> Experiment:
    files = {
        path: git_helper.run("--no-lazy-fetch", "--no-replace-objects", "cat-file", "blob", oid,
                             cwd=Path(__file__).resolve().parent)
        for path, oid in BASE_FILES.items()
    }
    return experiment(tmp_path, git_helper, files=files)


def artifact(env: Experiment, event: StoredEvent, name: str) -> bytes:
    ref, = (ref for ref in event.artifacts if ref.name == name)
    return ArtifactStore(env.location).check(ref).read_bytes()


def check_request(env: Experiment, start: StoredEvent, scenario: Scenario) -> None:
    assert start.kind == K.STEP_STARTED and start.payload["step"] == "worker"
    intent = start.payload["intent"]
    assert isinstance(intent, dict) and intent["worker"] == f"fake/{scenario}"
    ref, = start.artifacts
    assert ref.sha256 == intent["request"]
    assert artifact(env, start, "worker-request.json") == artifact_bytes(env.control.request())


def check_closed(env: Experiment, scenario: Scenario) -> StateModel:
    model = read_state(env.location)
    integrity = verify(env.location)
    assert integrity.ok and integrity.unreferenced == integrity.temporary == 0
    assert model.running is None and len(model.runs) == len(model.tasks) == 1
    assert not list((env.location.path / "w").iterdir())
    repo = env.control.repo
    entries = repo.run("worktree", "list", "--porcelain", "-z").split(b"\0")
    assert sum(entry.startswith(b"worktree ") for entry in entries) == 1
    assert not (env.location.path / ACTIVE).exists()
    assert repo.resolve_commit("HEAD") == env.control.commit
    assert not (env.control.evaluator.root / TASK_PATH).exists()
    if not model.commits:
        assert not repo.run("for-each-ref", "refs/dele")
    _, events = read_events(env.location)
    paths: set[str] = set()
    for attempt in model.attempts.values():
        steps = [s for s in model.steps.values() if s.attempt_id == attempt.attempt_id]
        creation, worker, *_, cleanup, report = steps
        assert creation.kind == S.WORKTREE and creation.state == StepState.SUCCEEDED
        paths.add(str(creation.intent["path"]))
        assert worker.kind == S.WORKER
        start, finish = (e for e in events if e.step_id == worker.step_id)
        check_request(env, start, scenario)
        if scenario in (Scenario.CRASH, Scenario.TIMEOUT):
            assert not finish.artifacts
        else:
            response = json.loads(artifact(env, finish, "worker-response.json"))
            data = artifact(env, finish, "candidate.patch")
            assert data == response["text"].encode() and (data == b"") == (scenario == Scenario.NO_CHANGE)
        assert (cleanup.kind, report.kind) == (S.CLEANUP, S.REPORT)
        assert cleanup.state == report.state == StepState.SUCCEEDED
        output, = (e for e in events if e.step_id == report.step_id and e.kind == K.STEP_FINISHED)
        text = artifact(env, output, "report.md").decode()
        assert attempt.attempt_id in text and start.artifacts[0].sha256 in text
        if attempt.reason:
            assert f"`{attempt.reason}`" in text
    assert len(paths) == len(model.attempts)
    return model


def play(env: Experiment, scenario: Scenario) -> tuple[RunResult, StateModel]:
    worker = FakeWorker(scenario)
    builds: list[Path] = []
    deliveries: list[tuple[str, str, str | None]] = []

    def lookup(model: StateModel, run_id: str, key: str) -> TaskRecord | None:
        previous = task_by_key(model, run_id, key)
        deliveries.append((run_id, key, previous.task_id if previous else None))
        return previous

    def invoke(control: Control, job: Evaluation) -> tuple[int, bytes]:
        builds.append(job.area)
        assert scenario in (Scenario.CORRECT, Scenario.DUPLICATE, Scenario.BUILD_ERROR)
        broken = b'compile_error!("DELE build_error");' in (job.candidate / "fav/src/lib.rs").read_bytes()
        assert broken == (scenario == Scenario.BUILD_ERROR)
        return simulate(control, job, build_error=broken)

    with patch.object(evaluate, "invoke", invoke), patch.object(worker, "generate", wraps=worker.generate) as calls:
        with StateWriter.open(env.location, CONTEXT) as writer, patch.object(run, "task_by_key", lookup):
            result = run_once(writer, env.control, worker, timeout_seconds=0.01)
            before = read_events(env.location)
        with StateWriter.open(env.location, CONTEXT) as writer:
            assert resume(writer, env.control, result.run_id) == result
            assert read_events(env.location) == before
    model = check_closed(env, scenario)
    task, = model.tasks.values()
    expected: list[tuple[str, str, str | None]] = [(result.run_id, TASK_KEY, None)]
    if scenario == Scenario.DUPLICATE:
        expected.append((result.run_id, TASK_KEY, task.task_id))
    assert deliveries == expected
    assert calls.call_count == len(model.attempts)
    assert len(builds) == len(model.evaluations)
    for area in builds:
        assert (area / "out/result.json").is_file()
        assert not (area / "target").exists() and not (area / "tmp").exists()
    return result, model


@pytest.mark.parametrize("scenario", [Scenario.CORRECT, Scenario.DUPLICATE])
def test_published_once(lab: Experiment, scenario: Scenario) -> None:
    result, model = play(lab, scenario)
    task, = model.tasks.values()
    assert task.key == TASK_KEY and task.state == TaskState.PASSED and task.starts == 1
    assert result.state == RunState.COMPLETED and result.failed == result.exit_code == 0
    assert len(model.attempts) == len(model.evaluations) == len(model.commits) == 1
    assert [s.kind for s in model.steps.values()] == [
        S.WORKTREE, S.WORKER, S.APPLY, S.PRECHECK, S.EVALUATE, S.COMMIT, S.CLEANUP, S.REPORT,
    ]
    assert all(s.state == StepState.SUCCEEDED for s in model.steps.values())
    evaluation, = (s for s in model.steps.values() if s.kind == S.EVALUATE)
    assert evaluation.summary and evaluation.summary["crates"] == 619
    assert evaluation.summary["gates"] == {f"G{i}": "known_failure" if i == 4 else "pass" for i in range(1, 9)}
    control = lab.control
    repo = control.repo
    assert result.ref and result.commit
    assert result.ref == f"refs/dele/candidates/{result.run_id}"
    assert repo.run("for-each-ref", "--format=%(refname) %(objectname)", "refs/dele").decode().splitlines() == [
        f"{result.ref} {result.commit}",
    ]
    assert repo.run("rev-list", "--parents", "-1", result.ref).decode().split() == [result.commit, control.base]
    assert set(repo.run("diff", "--name-only", control.base, result.ref).decode().splitlines()) == {
        "fav/Cargo.toml", "fav/Cargo.lock", TASK_PATH,
    }
    assert b"- [x]" in repo.blob(f"{result.ref}:{TASK_PATH}")
    original = tomllib.loads(repo.blob(f"{control.base}:fav/Cargo.toml").decode())
    saved = tomllib.loads(repo.blob(f"{result.ref}:fav/Cargo.toml").decode())
    for dependency in ("tonic", "prost", "petgraph"):
        del original["target"]['cfg(not(target_arch = "wasm32"))']["dependencies"][dependency]
    assert saved == original
    assert len(tomllib.loads(repo.blob(f"{control.base}:fav/Cargo.lock").decode())["package"]) == 645
    assert len(tomllib.loads(repo.blob(f"{result.ref}:fav/Cargo.lock").decode())["package"]) == 619


@pytest.mark.parametrize(("scenario", "failed_step", "reason", "rule"), [
    (Scenario.BAD_PATCH, S.APPLY, FailReason.PATCH_FAILED, None),
    (Scenario.REMOVE_TEST, S.PRECHECK, FailReason.PRECHECK_REJECTED, "T1"),
    (Scenario.EDIT_EVALUATOR, S.PRECHECK, FailReason.PRECHECK_REJECTED, "P1"),
    (Scenario.NO_CHANGE, S.APPLY, FailReason.NO_CHANGE, None),
    (Scenario.TIMEOUT, S.WORKER, FailReason.TIMEOUT, None),
])
def test_rejected_before_evaluation(
    lab: Experiment, scenario: Scenario, failed_step: S, reason: FailReason, rule: str | None,
) -> None:
    result, model = play(lab, scenario)
    assert result.state == RunState.STOPPED and result.stop_reason == StopReason.NEEDS_HUMAN
    assert result.exit_code == 1 and result.failed == 3 and result.ref is result.commit is None
    task, = model.tasks.values()
    assert task.state == TaskState.NEEDS_HUMAN and task.escalations == 1
    assert not model.evaluations and not model.commits
    assert [a.number for a in model.attempts.values()] == [1, 2, 3]
    order = [S.WORKTREE, S.WORKER, S.APPLY, S.PRECHECK]
    for attempt in model.attempts.values():
        assert attempt.state == AttemptState.FAILED and attempt.reason == reason
        work = [s for s in model.steps.values() if s.attempt_id == attempt.attempt_id][:-2]
        assert [s.kind for s in work] == order[:order.index(failed_step) + 1]
        last = work[-1]
        assert last.state == StepState.FAILED and last.summary
        if rule:
            assert last.summary["verdict"] == "reject" and last.summary["reject_rules"] == [rule]
        else:
            assert last.summary["reason"] == reason
    _, events = read_events(lab.location)
    assert [e.kind for e in events[-3:]] == [K.ATTEMPT_FINISHED, K.TASK_ESCALATED, K.RUN_STOPPED]


def test_build_error_keeps_g1_failure_and_stops_on_same_tree(lab: Experiment) -> None:
    result, model = play(lab, Scenario.BUILD_ERROR)
    assert result.exit_code == 3 and result.stop_reason == StopReason.LIMIT and result.failed == 1
    assert not model.commits and result.commit is result.ref is None
    failed, stalled = model.attempts.values()
    assert failed.state == AttemptState.FAILED and failed.reason == FailReason.GATE_FAILED
    assert stalled.state == AttemptState.ABORTED and stalled.reason == AbortReason.LIMIT
    assert "停滞" in stalled.detail
    prechecks = [s for s in model.steps.values() if s.kind == S.PRECHECK]
    assert [s.state for s in prechecks] == [StepState.SUCCEEDED, StepState.SUCCEEDED]
    evaluation, = (s for s in model.steps.values() if s.kind == S.EVALUATE)
    assert evaluation.attempt_id == failed.attempt_id and evaluation.state == StepState.FAILED
    assert evaluation.intent["tree"] == prechecks[0].intent["tree"] == prechecks[1].intent["tree"]
    assert evaluation.summary and evaluation.summary["verdict"] == "fail"
    gates = evaluation.summary["gates"]
    assert isinstance(gates, dict) and gates["G1"] == "fail" and gates["G4"] == "known_failure"
    _, events = read_events(lab.location)
    finished, = (e for e in events if e.seq == evaluation.seq)
    document = json.loads(artifact(lab, finished, "result.json"))
    g1 = document["gates"][0]
    assert g1["id"] == "G1" and g1["status"] == "fail"
    build, = g1["steps"]
    assert build["exit_code"] == 101 and b"DELE build_error" in artifact(lab, finished, build["log"])


def test_crash_drains_tree_and_recovers_from_last_committed_event(lab: Experiment, tmp_path: Path) -> None:
    location = lab.location
    marker = location.path / ACTIVE
    heartbeat = tmp_path / "heartbeat"
    env = child_env(lab.control.repo.env)
    args = [sys.executable, "-B", str(Path(__file__).with_name("fault_child.py")),
            str(location.path), str(lab.control.evaluator.root), lab.control.base]
    with subprocess.Popen([*args, "crash"], cwd=tmp_path, env=env, stdin=subprocess.PIPE) as writer:
        try:
            wait_for_heartbeat(heartbeat, writer)
            assert writer.poll() is None and marker.is_file()
            with pytest.raises(StateBusy), StateWriter.open(location, CONTEXT):
                pytest.fail("書き手が二つ開きました")
            last, before = read_events(location)
            opened = before[-1]
            assert last == opened.seq
            check_request(lab, opened, Scenario.CRASH)
        finally:
            terminate_writer(writer)
    wait_for_release(marker)
    assert_stopped(heartbeat)
    assert read_events(location) == (last, before)
    current = read_state(location)
    assert current.running == opened.run_id and opened.step_id and opened.attempt_id
    assert current.steps[opened.step_id].state == StepState.OPEN
    created, = (s for s in current.steps.values() if s.kind == S.WORKTREE)
    assert (location.path / str(created.intent["path"])).is_dir()

    def restart() -> dict[str, object]:
        result = subprocess.run([*args, opened.run_id], cwd=tmp_path, env=env, stdin=subprocess.DEVNULL,
                                capture_output=True, timeout=90, check=False)
        assert result.returncode == 3 and result.stdout, result.stderr
        return json.loads(result.stdout)

    recovered = restart()
    assert recovered["attempt_id"] == opened.attempt_id and recovered["attempts"] == 1 and recovered["failed"] == 0
    assert recovered["outcome"] == "aborted" and recovered["reason"] == "interrupted"
    assert recovered["state"] == "stopped" and recovered["stop_reason"] == "manual"
    assert recovered["commit"] is recovered["ref"] is None
    end, added = read_events(location, after=opened.seq)
    assert [e.kind for e in added] == [
        K.STEP_ABANDONED, K.STEP_STARTED, K.STEP_FINISHED, K.STEP_STARTED, K.STEP_FINISHED,
        K.ATTEMPT_FINISHED, K.RUN_STOPPED,
    ]
    assert added[0].step_id == opened.step_id
    assert [e.payload["step"] for e in added if e.kind == K.STEP_STARTED] == ["cleanup", "report"]
    assert restart() == recovered
    assert read_events(location) == (end, before + added)
    final = check_closed(lab, Scenario.CRASH)
    assert final.steps[opened.step_id].state == StepState.ABANDONED
    assert not final.evaluations and not final.commits and not marker.exists()
