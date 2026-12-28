"""作用の前後の確定、成果物、同じ試行での再実行の防止。"""

import json
import subprocess
import sys
from dataclasses import replace
from pathlib import Path

import pytest
from support import GitHelper
from worker_support import PATCH, REQUEST, setup

from dele import __version__
from dele.errors import ConfigError
from dele.evaluator.workspace import GitError
from dele.state import machine
from dele.state.location import default_state_context
from dele.state.machine import make_event, task_by_key
from dele.state.model import (
    ArtifactRef, AttemptState, EventKind as K, FailReason, Ids, StepKind as S, StepState as Status, TransitionError, new_id,
)
from dele.state.store import StateWriter, WriterHooks, read_events, read_state, verify
from dele.textio import child_env
from dele.worker import (
    FakeWorker, Message, PreparationFailure, PreparedCandidate, WorkerError, WorkerRequest, WorkerResponse, WorkerTimeout,
    prepare_candidate,
)

CONTEXT = default_state_context()
ATTEMPT = Ids("run-1", "task-1", "att-1")


def start(writer: StateWriter, base: str) -> None:
    model = writer.model
    writer.append(make_event(model, K.RUN_STARTED, Ids("run-1"), {
        "base_commit": base, "roadmap": "実験", "dele_version": __version__,
    }))
    task = Ids("run-1", "task-1")
    writer.append(make_event(model, K.TASK_ADDED, task, {"key": "k", "title": "課題"}))
    writer.append(make_event(model, K.TASK_STARTED, task, {}))
    writer.append(make_event(model, K.ATTEMPT_STARTED, ATTEMPT, {"number": 1}))


class Good:
    name = "test"

    def generate(self, request: WorkerRequest, *, timeout_seconds: float) -> WorkerResponse:
        return WorkerResponse(PATCH.decode(), input_tokens=132, output_tokens=23, duration_ns=500)


def test_request_committed_before_inference_and_tree_from_patch_survives_cleanup(
    tmp_path: Path, git_helper: GitHelper,
) -> None:
    env = setup(tmp_path, git_helper)
    large = replace(REQUEST, messages=(Message("user", "文脈" * 25000),), files=("docs/資料.md", "fav/src/main.rs"))
    response = Good().generate(large, timeout_seconds=2)

    class Observing:
        name = "observing"

        def generate(self, request: WorkerRequest, *, timeout_seconds: float) -> WorkerResponse:
            assert request == large and timeout_seconds == 2
            created, calling = read_state(env.location).steps.values()
            assert created.state == Status.SUCCEEDED and calling.state == Status.OPEN
            assert created.kind == S.WORKTREE and calling.kind == S.WORKER
            assert calling.intent["worker"] == self.name and calling.intent["timeout_seconds"] == 2
            data = writer.artifacts.path_of(str(calling.intent["request"])).read_bytes()
            assert json.loads(data)["messages"][0]["content"] == large.messages[0].content
            assert json.loads(data)["files"] == list(large.files)
            latest = read_events(env.location)[1][-1]
            assert latest.kind == K.STEP_STARTED and latest.step_id == calling.step_id
            assert [a.name for a in latest.artifacts] == ["worker-request.json"]
            assert latest.artifacts[0].sha256 == calling.intent["request"]
            return response

    with StateWriter.open(env.location, CONTEXT) as writer:
        start(writer, env.base)
        with prepare_candidate(writer, "att-1", Observing(), large, timeout_seconds=2, evaluator=env.evaluator) as result:
            assert isinstance(result, PreparedCandidate)
            root = result.candidate.root
            assert (root / "a.txt").read_bytes() == b"after\n"
            assert writer.artifacts.check(result.patch).read_bytes() == PATCH
            created, worker, applied = read_state(env.location).steps.values()
            assert worker.summary and applied.summary == {"tree": result.tree}
            assert worker.summary["worker"] == "observing" and worker.summary["model_id"] == "local"
            assert worker.summary["input_tokens"] == 132 and worker.summary["output_tokens"] == 23
            assert [r.name for r in writer.event_artifacts(worker.seq)] == ["worker-response.json", "candidate.patch"]
            assert worker.summary["patch"] == applied.intent["patch"] == result.patch.sha256
            data = writer.artifacts.path_of(str(worker.summary["response"])).read_bytes()
            assert json.loads(data)["duration_ns"] == 500
            assert env.location.path / str(created.intent["path"]) == root
            (root / "fav/tmp/gen.csv").write_bytes(b"evaluation\n")
        assert not root.exists()
        assert git_helper.run("show", f"{result.tree}:fav/tmp/gen.csv", cwd=env.evaluator.root) == "a,b\n"
        with pytest.raises(TransitionError), prepare_candidate(
            writer, "att-1", Good(), REQUEST, timeout_seconds=1, evaluator=env.evaluator,
        ):
            pytest.fail("同じ試行の再実行")
        assert writer.model.attempts["att-1"].state == AttemptState.RUNNING

    model = read_state(env.location)
    assert [s.kind for s in model.steps.values()] == [S.WORKTREE, S.WORKER, S.APPLY, S.CLEANUP]
    assert all(s.state == Status.SUCCEEDED for s in model.steps.values())
    report = verify(env.location)
    assert report.ok and report.unreferenced == report.temporary == 0


@pytest.mark.parametrize(("scenario", "reason"), [
    ("bad_patch", FailReason.PATCH_FAILED), ("no_change", FailReason.NO_CHANGE), ("timeout", FailReason.TIMEOUT),
])
def test_failure_survives_reopening_and_another_attempt_uses_a_fresh_tree(
    tmp_path: Path, git_helper: GitHelper, scenario: str, reason: FailReason,
) -> None:
    env = setup(tmp_path, git_helper)
    with StateWriter.open(env.location, CONTEXT) as writer:
        start(writer, env.base)
        with prepare_candidate(
            writer, "att-1", FakeWorker(scenario), REQUEST, timeout_seconds=0.01, evaluator=env.evaluator,
        ) as result:
            assert isinstance(result, PreparationFailure) and result.reason == reason
            (first,) = (env.location.path / "w").iterdir()
            assert (first / "a.txt").read_bytes() == b"before\n"
            if reason == FailReason.TIMEOUT:
                assert result.patch is None
            else:
                assert result.patch is not None
                expected = FakeWorker(scenario).generate(REQUEST, timeout_seconds=1).text.encode()
                assert writer.artifacts.check(result.patch).read_bytes() == expected
        assert not first.exists()
        writer.append(make_event(writer.model, K.ATTEMPT_FINISHED, ATTEMPT, {
            "outcome": "failed", "reason": reason.value, "detail": "",
        }))

    with StateWriter.open(env.location, CONTEXT) as writer:
        steps = list(writer.model.steps.values())
        middle = [] if reason == FailReason.TIMEOUT else [S.APPLY]
        assert [s.kind for s in steps] == [S.WORKTREE, S.WORKER, *middle, S.CLEANUP]
        worker = steps[1]
        assert worker.summary and worker.summary["worker"] == f"fake/{scenario}"
        assert "model_id" not in worker.summary
        assert "input_tokens" not in worker.summary and "output_tokens" not in worker.summary
        refs = writer.event_artifacts(worker.seq)
        if scenario == "timeout":
            assert not refs and "response" not in worker.summary
        else:
            response, patch = refs
            assert json.loads(writer.artifacts.check(response).read_bytes())["text"].encode() == writer.artifacts.check(patch).read_bytes()
        failed = steps[-2]
        assert failed.state == Status.FAILED and failed.summary and failed.summary["reason"] == reason
        assert writer.model.attempts["att-1"].reason == reason
        writer.append(make_event(writer.model, K.ATTEMPT_STARTED, Ids("run-1", "task-1", "att-2"), {"number": 2}))
        with prepare_candidate(writer, "att-2", Good(), REQUEST, timeout_seconds=1, evaluator=env.evaluator) as result:
            assert isinstance(result, PreparedCandidate) and result.candidate.root != first
    assert verify(env.location).ok


def test_crash_in_child_leaves_input_and_open_worker_without_replaying_effects(tmp_path: Path, git_helper: GitHelper) -> None:
    env = setup(tmp_path, git_helper)
    with StateWriter.open(env.location, CONTEXT) as writer:
        start(writer, env.base)
    child = Path(__file__).with_name("worker_child.py")
    result = subprocess.run(
        [sys.executable, str(child), str(env.location.path), str(env.evaluator.root)],
        env=child_env(), stdin=subprocess.DEVNULL, capture_output=True, timeout=60, check=False,
    )
    assert result.returncode == 42, result.stderr
    with StateWriter.open(env.location, CONTEXT) as writer:
        created, calling = writer.model.steps.values()
        assert calling.kind == S.WORKER and calling.state == Status.OPEN
        assert calling.summary is None
        path = env.location.path / str(created.intent["path"])
        assert (path / "a.txt").read_bytes() == b"before\n"
        request = writer.artifacts.path_of(str(calling.intent["request"])).read_bytes()
        assert json.loads(request)["messages"][1]["content"] == REQUEST.messages[1].content
        assert read_state(env.location) == writer.model
        assert list(path.parent.iterdir()) == [path]
    report = verify(env.location)
    assert report.ok and report.unreferenced == 0


def test_duplicate_delivery_registers_one_task_and_performs_one_attempt(tmp_path: Path, git_helper: GitHelper) -> None:
    env = setup(tmp_path, git_helper)
    worker = FakeWorker("duplicate")
    with StateWriter.open(env.location, CONTEXT) as writer:
        model = writer.model
        writer.append(make_event(model, K.RUN_STARTED, Ids("run-1"), {
            "base_commit": env.base, "roadmap": "実験", "dele_version": __version__,
        }))
        for key in worker.deliveries("k"):
            if task_by_key(model, "run-1", key):
                continue
            task = Ids("run-1", new_id("task"))
            writer.append(make_event(model, K.TASK_ADDED, task, {"key": key, "title": "課題"}))
            writer.append(make_event(model, K.TASK_STARTED, task, {}))
            writer.append(make_event(model, K.ATTEMPT_STARTED, replace(task, attempt_id="att-1"), {"number": 1}))
            with prepare_candidate(writer, "att-1", worker, REQUEST, timeout_seconds=1, evaluator=env.evaluator) as result:
                # この小さなリポジトリには Cargo.toml がない。合否によらず再配送で再実行しない。
                assert isinstance(result, PreparationFailure) and result.reason == FailReason.PATCH_FAILED
    saved = read_state(env.location)
    assert len(saved.tasks) == len(saved.attempts) == 1
    assert [step.kind for step in saved.steps.values()].count(S.WORKER) == 1


def test_broken_base_has_no_worker_or_unverified_cleanup(tmp_path: Path, git_helper: GitHelper) -> None:
    env = setup(tmp_path, git_helper)
    with StateWriter.open(env.location, CONTEXT) as writer:
        start(writer, "0" * 40)
        with pytest.raises(GitError), prepare_candidate(
            writer, "att-1", Good(), REQUEST, timeout_seconds=1, evaluator=env.evaluator,
        ):
            pytest.fail("基準がないのに作成できた")
    (created,) = read_state(env.location).steps.values()
    assert created.kind == S.WORKTREE and created.state == Status.ERROR
    assert not (env.location.path / "w").exists()


def test_inference_error_cleanup_and_no_private_detail_in_event(tmp_path: Path, git_helper: GitHelper) -> None:
    class Unavailable:
        name = "unavailable"

        def generate(self, request: WorkerRequest, *, timeout_seconds: float) -> WorkerResponse:
            raise WorkerError("非公開の応答")

    env = setup(tmp_path, git_helper)
    with StateWriter.open(env.location, CONTEXT) as writer:
        start(writer, env.base)
        with pytest.raises(WorkerError, match="非公開"), prepare_candidate(
            writer, "att-1", Unavailable(), REQUEST, timeout_seconds=1, evaluator=env.evaluator,
        ):
            pytest.fail("推論できなかったのに候補を返した")
    created, failed, cleaned = read_state(env.location).steps.values()
    assert failed.kind == S.WORKER and failed.state == Status.ERROR
    assert failed.summary == {"error": "WorkerError", "worker": "unavailable", "model_id": "local"}
    assert cleaned.kind == S.CLEANUP and cleaned.state == Status.SUCCEEDED
    assert not (env.location.path / str(created.intent["path"])).exists()


def test_cleanup_failure_is_reported_and_never_removes_foreign_data(tmp_path: Path, git_helper: GitHelper) -> None:
    env = setup(tmp_path, git_helper)
    with StateWriter.open(env.location, CONTEXT) as writer:
        start(writer, env.base)
        with pytest.raises(ConfigError), prepare_candidate(
            writer, "att-1", Good(), REQUEST, timeout_seconds=1, evaluator=env.evaluator,
        ) as result:
            assert isinstance(result, PreparedCandidate)
            (result.candidate.root / ".git").write_bytes(b"elsewhere\n")
    last = read_state(env.location).latest_step("att-1")
    assert last and last.kind == S.CLEANUP and last.state == Status.ERROR
    assert any((env.location.path / "w").iterdir())


def test_failed_finish_does_not_close_step_again_or_start_cleanup(tmp_path: Path, git_helper: GitHelper) -> None:
    env = setup(tmp_path, git_helper)

    def fail_finish() -> None:
        latest = read_state(env.location).latest_step("att-1")
        if latest and latest.kind == S.WORKER and latest.state == Status.OPEN:
            raise OSError("書き込み失敗")

    with StateWriter.open(env.location, CONTEXT, WriterHooks(before_commit=fail_finish)) as writer:
        start(writer, env.base)
        with pytest.raises(OSError, match="書き込み失敗"), prepare_candidate(
            writer, "att-1", Good(), REQUEST, timeout_seconds=1, evaluator=env.evaluator,
        ):
            pytest.fail("未確定の応答で次に進んだ")
    created, failed = read_state(env.location).steps.values()
    assert failed.kind == S.WORKER and failed.state == Status.OPEN
    assert (env.location.path / str(created.intent["path"])).exists()
    report = verify(env.location)
    assert report.ok and report.unreferenced == 2


def test_lost_confirmation_after_commit_never_triggers_next_action(
    tmp_path: Path, git_helper: GitHelper, monkeypatch: pytest.MonkeyPatch,
) -> None:
    env = setup(tmp_path, git_helper)
    commit = machine.commit

    def lose_confirmation(model: machine.StateModel, changes: machine.Changes, seq: int) -> None:
        record = changes.record
        if isinstance(record, machine.StepRecord) and record.kind == S.WORKER:
            # SQLite の COMMIT 後、メモリ上のモデルを更新する前。
            raise OSError("確定の応答が消えた")
        commit(model, changes, seq)

    with StateWriter.open(env.location, CONTEXT) as writer:
        start(writer, env.base)
        with monkeypatch.context() as patch:
            patch.setattr(machine, "commit", lose_confirmation)
            with pytest.raises(OSError, match="確定の応答"), prepare_candidate(
                writer, "att-1", FakeWorker("crash"), REQUEST, timeout_seconds=1, evaluator=env.evaluator,
            ):
                pytest.fail("未確認の意図で Worker を呼び出した")
            assert not writer.usable
    created, pending = read_state(env.location).steps.values()
    assert pending.kind == S.WORKER and pending.state == Status.OPEN
    assert (env.location.path / str(created.intent["path"])).is_dir()
    assert verify(env.location).ok


def test_unfinished_consumer_step_does_not_silently_remove_candidate(tmp_path: Path, git_helper: GitHelper) -> None:
    env = setup(tmp_path, git_helper)
    with StateWriter.open(env.location, CONTEXT) as writer:
        start(writer, env.base)
        with pytest.raises(TransitionError, match="開いた step"), prepare_candidate(
            writer, "att-1", Good(), REQUEST, timeout_seconds=1, evaluator=env.evaluator,
        ) as result:
            assert isinstance(result, PreparedCandidate)
            writer.append(make_event(writer.model, K.STEP_STARTED, replace(ATTEMPT, step_id="step-pre"), {
                "step": "precheck", "intent": {"tree": result.tree},
            }))
    last = read_state(env.location).latest_step("att-1")
    assert last and last.kind == S.PRECHECK and last.state == Status.OPEN
    assert any((env.location.path / "w").iterdir())


def test_timeout_records_only_received_text_and_known_counts(tmp_path: Path, git_helper: GitHelper) -> None:
    partial = WorkerResponse("返答の途中\r\n--- a/fav/", input_tokens=0, output_tokens=7)

    class Slow:
        name = "local/stream"

        def generate(self, request: WorkerRequest, *, timeout_seconds: float) -> WorkerResponse:
            raise WorkerTimeout("非公開の通信エラー", partial=partial)

    env = setup(tmp_path, git_helper)
    with StateWriter.open(env.location, CONTEXT) as writer:
        start(writer, env.base)
        with prepare_candidate(writer, "att-1", Slow(), REQUEST, timeout_seconds=1, evaluator=env.evaluator) as result:
            assert isinstance(result, PreparationFailure) and result.reason == FailReason.TIMEOUT and result.patch is None
        created, worker, cleanup = writer.model.steps.values()
        assert created.kind == S.WORKTREE and cleanup.kind == S.CLEANUP
        assert worker.kind == S.WORKER and worker.state == Status.FAILED and worker.summary
        assert worker.summary["partial"] is True and worker.summary["input_tokens"] == 0
        assert worker.summary["output_tokens"] == 7 and "patch" not in worker.summary
        assert "非公開" not in str(worker.summary)
        response, = writer.event_artifacts(worker.seq)
        assert response.name == "worker-response.json" and worker.summary["response"] == response.sha256
        data = writer.artifacts.check(response).read_bytes()
        assert json.loads(data)["text"] == partial.text and "非公開".encode() not in data
    assert verify(env.location).ok


def test_response_remains_readable_when_patch_storage_fails(
    tmp_path: Path, git_helper: GitHelper, monkeypatch: pytest.MonkeyPatch,
) -> None:
    env = setup(tmp_path, git_helper)
    with StateWriter.open(env.location, CONTEXT) as writer:
        start(writer, env.base)
        save = writer.artifacts.put_bytes

        def fail_patch(data: bytes, name: str) -> ArtifactRef:
            if name == "candidate.patch":
                raise OSError("非公開の保存先")
            return save(data, name)

        monkeypatch.setattr(writer.artifacts, "put_bytes", fail_patch)
        with pytest.raises(OSError, match="非公開の保存先"), prepare_candidate(
            writer, "att-1", Good(), REQUEST, timeout_seconds=1, evaluator=env.evaluator,
        ):
            pytest.fail("パッチを書けていない")
        _, worker, cleanup = writer.model.steps.values()
        assert worker.kind == S.WORKER and worker.state == Status.ERROR
        assert cleanup.kind == S.CLEANUP and cleanup.state == Status.SUCCEEDED
        response, = writer.event_artifacts(worker.seq)
        assert worker.summary == {
            "worker": "test", "model_id": REQUEST.model_id, "error": "OSError",
            "response": response.sha256, "input_tokens": 132, "output_tokens": 23,
        }
        assert response.name == "worker-response.json"
        assert json.loads(writer.artifacts.check(response).read_bytes())["text"].encode() == PATCH
    assert verify(env.location).ok
