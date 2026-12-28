"""評価済みの木、意図の確定と参照の照合。中断時も Git は実物を使う。"""

from pathlib import Path

import pytest
from controller_support import CONTEXT, PatchWorker, experiment, start
from support import GitHelper

from dele.controller import publish
from dele.controller.evaluate import check_candidate
from dele.controller.publish import UncertainCommit, candidate_ref, reconcile, save_candidate
from dele.controller.task import ROADMAP, TASK_PATH
from dele.evaluator.workspace import GitError
from dele.precheck.tree import RepoGit
from dele.state.model import StepKind, StepState
from dele.state.steps import record_step
from dele.state.store import StateWriter, verify
from dele.worker import PreparedCandidate, prepare_candidate


def test_task_only_in_saved_ref_and_no_restage_after_evaluation(tmp_path: Path, git_helper: GitHelper) -> None:
    env = experiment(tmp_path, git_helper)
    c = env.control
    ref = candidate_ref("run-1")
    with StateWriter.open(env.location, CONTEXT) as writer:
        attempt = start(writer, c)
        with prepare_candidate(writer, attempt.attempt_id, PatchWorker(), c.request(), timeout_seconds=1, evaluator=c.evaluator) as ready:
            assert isinstance(ready, PreparedCandidate)
            assert check_candidate(writer, attempt, c, ready)
            with record_step(writer, attempt, StepKind.EVALUATE, {"tree": ready.tree}) as step:
                step.summary = {"verdict": "pass", "tree": ready.tree, "crates": 2, "target_fresh": True}
            (ready.candidate.root / "a.txt").write_bytes(b"later\n")
            (ready.candidate.root / "untracked").write_bytes(b"extra")
            save_candidate(writer, attempt, c)
            committed = writer.model.latest_step(attempt.attempt_id)
            assert committed and committed.state == StepState.SUCCEEDED
            assert committed.intent["expected_commit"] == c.repo.resolve_commit(ref)
            assert committed.intent["tree"] == c.repo.run("rev-parse", f"{ref}^{{tree}}").decode().strip()
            assert c.repo.blob(f"{ref}:a.txt") == b"after\n"
            assert c.repo.blob(f"{ref}:{ROADMAP}") == c.repo.blob(f"{c.base}:{ROADMAP}")
            assert b"- [x]" in c.repo.blob(f"{ref}:{TASK_PATH}")
            assert c.repo.run("diff", "--name-only", ready.tree, ref).decode().strip() == TASK_PATH
            assert not (ready.candidate.root / TASK_PATH).exists()
    assert c.repo.resolve_commit(f"{ref}^") == c.base
    assert git_helper.run("rev-parse", "HEAD", cwd=c.evaluator.root).strip() == c.commit
    assert not (c.evaluator.root / TASK_PATH).exists()
    assert verify(env.location).ok


@pytest.mark.parametrize("measured", [1, 0, True, None, 645])
def test_goal_or_measurement_disagreement_never_creates_a_ref(
    tmp_path: Path, git_helper: GitHelper, measured: int | None, monkeypatch: pytest.MonkeyPatch,
) -> None:
    env = experiment(tmp_path, git_helper)
    c = env.control
    if measured == 645:
        monkeypatch.setattr(publish, "BASE_CRATES", 2)
        measured = 2
    with StateWriter.open(env.location, CONTEXT) as writer:
        attempt = start(writer, c)
        with prepare_candidate(writer, attempt.attempt_id, PatchWorker(), c.request(), timeout_seconds=1, evaluator=c.evaluator) as ready:
            assert isinstance(ready, PreparedCandidate)
            assert check_candidate(writer, attempt, c, ready)
            with record_step(writer, attempt, StepKind.EVALUATE, {"tree": ready.tree}) as step:
                step.summary = {"verdict": "pass", "tree": ready.tree, "crates": measured, "target_fresh": True}
            save_candidate(writer, attempt, c)
            last = writer.model.latest_step(attempt.attempt_id)
            assert last and last.state == (StepState.FAILED if measured == 2 else StepState.ERROR)
    assert not c.repo.run("for-each-ref", candidate_ref("run-1"))


@pytest.mark.parametrize("when", ["before", "after", "wrong", "symbolic", "lock", "lost_reply", "missing_task"])
def test_interruption_is_resolved_only_by_ref_and_exact_object(
    tmp_path: Path, git_helper: GitHelper, monkeypatch: pytest.MonkeyPatch, when: str,
) -> None:
    env = experiment(tmp_path, git_helper)
    c = env.control
    ref = candidate_ref("run-1")
    original = publish.write_candidate_ref

    def interrupt(repo: RepoGit, plan: publish.Plan) -> None:
        if when in {"after", "lost_reply", "missing_task"}:
            original(repo, plan)
        if when == "lost_reply":
            raise GitError("応答なし")
        if when == "wrong":
            repo.run("update-ref", ref, c.commit)
        if when == "symbolic":
            repo.run("symbolic-ref", ref, "refs/heads/main")
        if when == "lock":
            lock = (repo.common_dir / ref).with_suffix(".lock")
            lock.parent.mkdir(parents=True, exist_ok=True)
            lock.touch()
        raise KeyboardInterrupt

    monkeypatch.setattr(publish, "write_candidate_ref", interrupt)
    with StateWriter.open(env.location, CONTEXT) as writer:
        attempt = start(writer, c)

        def save() -> None:
            with prepare_candidate(writer, attempt.attempt_id, PatchWorker(), c.request(), timeout_seconds=1, evaluator=c.evaluator) as ready:
                assert isinstance(ready, PreparedCandidate)
                assert check_candidate(writer, attempt, c, ready)
                with record_step(writer, attempt, StepKind.EVALUATE, {"tree": ready.tree}) as step:
                    step.summary = {"verdict": "pass", "tree": ready.tree, "crates": 2, "target_fresh": True}
                save_candidate(writer, attempt, c)

        if when == "lost_reply":
            save()
            assert writer.model.steps[writer.model.commits[attempt.attempt_id]].state == StepState.SUCCEEDED
            return
        with pytest.raises(KeyboardInterrupt):
            save()

    with StateWriter.open(env.location, CONTEXT) as reopened:
        pending = reopened.model.latest_step(attempt.attempt_id)
        assert pending and pending.kind == StepKind.COMMIT and pending.state == StepState.OPEN
        if when == "missing_task":
            blob = c.repo.run("rev-parse", f"{ref}:{TASK_PATH}").decode().strip()
            path = c.repo.common_dir / "objects" / blob[:2] / blob[2:]
            backup = path.rename(tmp_path / "backup-task-blob")
            with pytest.raises(UncertainCommit):
                reconcile(reopened, c, pending)
            assert reopened.model.latest_step(attempt.attempt_id) == pending
            assert c.repo.resolve_commit(ref) == pending.intent["expected_commit"]
            backup.rename(path)
            reconcile(reopened, c, pending)
            saved = reopened.model.steps[pending.step_id]
            assert saved.state == StepState.SUCCEEDED
            path.rename(backup)
            with pytest.raises(UncertainCommit):
                publish.check_saved(c, saved)
            backup.rename(path)
            publish.check_saved(c, saved)
        elif when in {"wrong", "symbolic", "lock"}:
            with pytest.raises(UncertainCommit):
                reconcile(reopened, c, pending)
            assert reopened.model.latest_step(attempt.attempt_id) == pending
            if when != "lock":
                assert c.repo.resolve_commit(ref) == c.commit
        else:
            reconcile(reopened, c, pending)
            status = reopened.model.steps[pending.step_id].state
            assert status == (StepState.SUCCEEDED if when == "after" else StepState.ABANDONED)
            if when == "before":
                assert not c.repo.run("for-each-ref", ref)
    assert verify(env.location).ok
