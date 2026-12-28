"""一時 index と候補に同じパッチを適用し、余分なファイルや部分適用を防ぐ。"""

from dataclasses import replace
from pathlib import Path

import pytest
from support import GitHelper
from worker_support import PATCH, REQUEST, add_file, setup

from dele.evaluator.workspace import GitError
from dele.state.model import FailReason
from dele.worker.fake import FakeWorker
from dele.worker.patch import PatchRejected, apply_patch, verify_applied


def test_applied_tree_contains_exactly_the_patch_including_ignored_files(tmp_path: Path, git_helper: GitHelper) -> None:
    env = setup(tmp_path, git_helper)
    tree = env.create()
    root = tree.candidate.root
    expected = apply_patch(tree, PATCH + add_file("ignored") + add_file("nested/a.txt"))
    assert (root / "a.txt").read_bytes() == b"after\n"
    assert (root / "ignored").read_bytes() == (root / "nested/a.txt").read_bytes() == b"new\n"
    assert git_helper.run("write-tree", cwd=root).strip() == expected
    assert git_helper.run("rev-parse", "HEAD", cwd=root).strip() == env.base
    assert (env.evaluator.root / "a.txt").read_bytes() == b"before\n"
    (root / "fav/tmp/gen.csv").write_bytes(b"unwanted\n")
    tree.remove()
    assert git_helper.run("show", f"{expected}:fav/tmp/gen.csv", cwd=env.evaluator.root) == "a,b\n"
    assert git_helper.run("show", f"{expected}:ignored", cwd=env.evaluator.root) == "new\n"


def test_rejected_input_never_partially_applies(tmp_path: Path, git_helper: GitHelper) -> None:
    env = setup(tmp_path, git_helper)
    tree = env.create()
    root = tree.candidate.root
    original = git_helper.run("write-tree", cwd=root)
    malformed = FakeWorker("bad_patch").generate(REQUEST, timeout_seconds=1)
    gitlink = (
        "diff --git a/sub b/sub\nnew file mode 160000\n--- /dev/null\n+++ b/sub\n"
        f"@@ -0,0 +1 @@\n+Subproject commit {env.base}\n"
    ).encode()
    for bad in (
        gitlink, PATCH + b"--- incomplete\n+++ incomplete\n", PATCH + b"garbage\n", PATCH + b"+not-in-hunk\n",
        b"diff --git a/a.txt b/a.txt\nold mode 100644\nnew mode 120000\n",
        malformed.text.encode(), b"not a diff", b"--- malformed\n", b"\xff", b"\0" + PATCH, PATCH + b"GIT binary patch\n",
        PATCH.replace(b"before", b"not-here"), PATCH + add_file("a.txt"), add_file("link", mode="120000"),
        add_file("../escape"), add_file(".git/config"), add_file("A.TXT"), add_file("con.txt"),
        add_file("nested/aux"), add_file("name."), add_file("a.txt/sub"), add_file("sub/.GiT/config"),
    ):
        with pytest.raises(PatchRejected) as caught:
            apply_patch(tree, bad)
        assert caught.value.reason == FailReason.PATCH_FAILED, bad
        assert git_helper.run("write-tree", cwd=root) == original
        assert (root / "a.txt").read_bytes() == b"before\n"
        assert not (root.parent / "escape").exists()
        assert set(root.parent.iterdir()) == {root}
    tree.remove()


def test_empty_and_unchanged_are_not_broken_patches(tmp_path: Path, git_helper: GitHelper) -> None:
    env = setup(tmp_path, git_helper)
    tree = env.create()
    for patch in (b"", "  \r\n　".encode(), PATCH.replace(b"+after", b"+before")):
        with pytest.raises(PatchRejected) as caught:
            apply_patch(tree, patch)
        assert caught.value.reason == FailReason.NO_CHANGE
    assert (tree.candidate.root / "a.txt").read_bytes() == b"before\n"
    tree.remove()


@pytest.mark.parametrize("dirty", ["tracked", "ignored", "staged"])
def test_never_absorbs_an_unrelated_change(tmp_path: Path, git_helper: GitHelper, dirty: str) -> None:
    env = setup(tmp_path, git_helper)
    tree = env.create()
    root = tree.candidate.root
    file = root / ("ignored" if dirty == "ignored" else "fav/tmp/gen.csv")
    file.write_bytes(b"x,y\n")
    if dirty == "staged":
        git_helper.run("add", "fav/tmp/gen.csv", cwd=root)
    with pytest.raises(GitError, match="一致しません"):
        apply_patch(tree, PATCH)
    assert file.read_bytes() == b"x,y\n"
    assert (root / "a.txt").read_bytes() == b"before\n"
    tree.remove()


def test_apply_cannot_be_repeated_and_never_overwrites_the_first_result(tmp_path: Path, git_helper: GitHelper) -> None:
    env = setup(tmp_path, git_helper)
    tree = env.create()
    first = apply_patch(tree, PATCH)
    with pytest.raises(GitError, match="index"):
        apply_patch(tree, PATCH)
    assert git_helper.run("write-tree", cwd=tree.candidate.root).strip() == first
    tree.remove()


def test_git_start_and_write_failure_are_environmental(tmp_path: Path, git_helper: GitHelper) -> None:
    env = setup(tmp_path, git_helper)
    tree = env.create()
    broken = replace(tree, repo=replace(tree.repo, git=(str(tmp_path / "missing"),)))
    with pytest.raises(GitError, match="実行できません"):
        apply_patch(broken, PATCH)
    lock = tree.candidate.git_dir / "index.lock"
    lock.write_bytes(b"other writer")
    with pytest.raises(GitError):
        apply_patch(tree, PATCH)
    assert (tree.candidate.root / "a.txt").read_bytes() == b"before\n"
    assert lock.read_bytes() == b"other writer"
    lock.unlink()
    tree.remove()


def test_diff_like_text_inside_a_hunk_and_no_final_newline_are_preserved(tmp_path: Path, git_helper: GitHelper) -> None:
    env = setup(tmp_path, git_helper)
    tree = env.create()
    patch = (
        b"--- a/a.txt\n+++ b/a.txt\n@@ -1 +1,2 @@\n-before\n"
        b"+++ content\n+last\n\\ No newline at end of file\n"
    )
    apply_patch(tree, patch)
    assert (tree.candidate.root / "a.txt").read_bytes() == b"++ content\nlast"
    tree.remove()


def test_git_rename_with_no_text_hunks_is_a_complete_patch(tmp_path: Path, git_helper: GitHelper) -> None:
    env = setup(tmp_path, git_helper)
    tree = env.create()
    patch = b"diff --git a/a.txt b/b.txt\nsimilarity index 100%\nrename from a.txt\nrename to b.txt\n"
    apply_patch(tree, patch)
    assert not (tree.candidate.root / "a.txt").exists()
    assert (tree.candidate.root / "b.txt").read_bytes() == b"before\n"
    tree.remove()


@pytest.mark.parametrize("path", ["versions/roadmap/future.md", "versions/v1/tasks.md", "Versions/v0/Plan.MD", "versions/spec.md"])
def test_worker_does_not_own_process_documents(tmp_path: Path, git_helper: GitHelper, path: str) -> None:
    tree = setup(tmp_path, git_helper).create()
    with pytest.raises(PatchRejected, match="手順書"):
        apply_patch(tree, PATCH + add_file(path))
    assert (tree.candidate.root / "a.txt").read_bytes() == b"before\n"
    assert not (tree.candidate.root / path).exists()
    tree.remove()


def test_verify_before_evaluation_includes_ignored_input(tmp_path: Path, git_helper: GitHelper) -> None:
    tree = setup(tmp_path, git_helper).create()
    expected = apply_patch(tree, PATCH)
    verify_applied(tree, expected)
    (tree.candidate.root / "ignored").write_bytes(b"extra")
    with pytest.raises(GitError, match="期待した木"):
        verify_applied(tree, expected)
    tree.remove()
