"""候補の作成と掃除で開発側の worktree やすり替えられた場所を触らない。"""

from pathlib import Path

import pytest
from support import GitHelper
from worker_support import setup

from dele.errors import ConfigError
from dele.evaluator.workspace import GitError
from dele.state.model import new_id
from dele.worker.worktree import create_worktree, recover_worktree


def test_detached_at_pinned_commit_even_when_head_moved(
    tmp_path: Path, git_helper: GitHelper, monkeypatch: pytest.MonkeyPatch,
) -> None:
    env = setup(tmp_path, git_helper)
    repo = env.evaluator.root
    (repo / "a.txt").write_bytes(b"later\n")
    git_helper.run("commit", "-qam", "later", cwd=repo)
    git_helper.run("config", "core.autocrlf", "true", cwd=repo)
    other = git_helper.add_worktree(repo, tmp_path / "other")
    hook = env.evaluator.common_dir / "hooks" / "post-checkout"
    hook.write_bytes(b"#!/bin/sh\nexit 1\n")
    hook.chmod(0o755)
    before = git_helper.run("worktree", "list", "--porcelain", cwd=repo)
    for key in ("GIT_INDEX_FILE", "GIT_COMMON_DIR", "GIT_DIR", "GIT_WORK_TREE", "GIT_CONFIG_GLOBAL"):
        monkeypatch.setenv(key, str(tmp_path / "wrong"))
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "not-for-git")
    tree = env.create()
    root = tree.candidate.root
    assert root.parent == env.location.path / "w"
    assert (root / "a.txt").read_bytes() == b"before\n"
    assert git_helper.run("branch", "--show-current", cwd=root) == ""
    assert git_helper.run("rev-parse", "HEAD", cwd=root).strip() == env.base
    assert "AWS_SECRET_ACCESS_KEY" not in tree.repo.env
    assert not (tmp_path / "wrong").exists()
    (root / "a.txt").write_bytes(b"changed\n")
    (root / "ignored").write_bytes(b"only here")
    tree.remove()
    assert not root.exists()
    assert git_helper.run("worktree", "list", "--porcelain", cwd=repo) == before
    assert git_helper.run("config", "core.autocrlf", cwd=repo).strip() == "true"
    assert (repo / "a.txt").read_bytes() == b"later\n"
    assert other.is_dir()


def test_invalid_id_noncommit_and_missing_git_do_not_create_a_worktree(
    tmp_path: Path, git_helper: GitHelper, monkeypatch: pytest.MonkeyPatch,
) -> None:
    env = setup(tmp_path, git_helper)
    oid = git_helper.run("rev-parse", "HEAD^{tree}", cwd=env.evaluator.root).strip()
    with pytest.raises(ConfigError, match="step_id"):
        create_worktree(env.location, env.evaluator, env.base, "../../other")
    for base in ("HEAD", env.base[:7], oid):
        with pytest.raises(ConfigError, match="コミット"):
            create_worktree(env.location, env.evaluator, base, new_id("step"))
    with pytest.raises(GitError):
        create_worktree(env.location, env.evaluator, "0" * 40, new_id("step"))
    monkeypatch.setenv("PATH", ".")
    with pytest.raises(GitError, match="見つかりません"):
        env.create()
    assert not (env.location.path / "w").exists()


def test_never_reuse_existing_directory_or_registration(tmp_path: Path, git_helper: GitHelper) -> None:
    env = setup(tmp_path, git_helper)
    ident = new_id("step")
    target = env.location.path / "w" / ident
    target.mkdir(parents=True)
    with pytest.raises(FileExistsError):
        create_worktree(env.location, env.evaluator, env.base, ident)
    assert not list(target.iterdir())
    tree = env.create()
    with pytest.raises(ConfigError, match="登録"):
        create_worktree(env.location, env.evaluator, env.base, tree.candidate.root.name)
    tree.remove()
    with pytest.raises(ConfigError):
        tree.remove()


def test_parent_link_does_not_redirect_creation(tmp_path: Path, git_helper: GitHelper) -> None:
    env = setup(tmp_path, git_helper)
    other = tmp_path / "other"
    other.mkdir()
    try:
        (env.location.path / "w").symlink_to(other, target_is_directory=True)
    except OSError as error:
        pytest.skip(f"ディレクトリへのリンクを作れません: {error}")
    with pytest.raises(ConfigError, match="リンク"):
        env.create()
    assert not list(other.iterdir())


@pytest.mark.parametrize("item", ["HEAD", "commondir", "gitdir", ".git", ".dele-state"])
def test_refuse_cleanup_if_marker_or_registration_has_changed(tmp_path: Path, git_helper: GitHelper, item: str) -> None:
    env = setup(tmp_path, git_helper)
    tree = env.create()
    root, admin = tree.candidate.root, tree.candidate.git_dir
    target = {".git": root, ".dele-state": env.location.path}.get(item, admin) / item
    data = target.read_bytes()
    target.write_bytes(b"ref: refs/heads/main\n" if item == "HEAD" else b"elsewhere\n")
    with pytest.raises(ConfigError):
        tree.remove()
    assert root.exists() and admin.exists()
    target.write_bytes(data)
    tree.remove()


@pytest.mark.parametrize("move_admin", [True, False])
def test_replacing_directory_and_copying_back_its_contents_does_not_restore_identity(
    tmp_path: Path, git_helper: GitHelper, move_admin: bool,
) -> None:
    env = setup(tmp_path, git_helper)
    tree = env.create()
    directory = tree.candidate.git_dir if move_admin else tree.candidate.root
    moved = directory.rename(tmp_path / "moved")
    moved.copy(directory)
    with pytest.raises(ConfigError, match="ディレクトリ"):
        tree.remove()
    assert (tree.candidate.root / "a.txt").read_bytes() == b"before\n"


def test_cleanup_does_not_follow_link_inside_candidate(tmp_path: Path, git_helper: GitHelper) -> None:
    env = setup(tmp_path, git_helper)
    tree = env.create()
    outside = tmp_path / "outside"
    outside.write_bytes(b"keep")
    link = tree.candidate.root / "link"
    try:
        link.symlink_to(outside)
    except OSError as error:
        pytest.skip(f"ファイルへのリンクを作れません: {error}")
    with pytest.raises(ConfigError, match="リンク"):
        tree.remove()
    assert outside.read_bytes() == b"keep" and link.is_symlink()
    link.unlink()
    tree.remove()


def test_ambiguous_registration_does_not_remove_either_entry(tmp_path: Path, git_helper: GitHelper) -> None:
    env = setup(tmp_path, git_helper)
    tree = env.create()
    admin = tree.candidate.git_dir
    duplicate = admin.copy(admin.parent / "duplicate")
    with pytest.raises(ConfigError, match="登録数"):
        tree.remove()
    assert admin.is_dir() and duplicate.is_dir() and tree.candidate.root.exists()


@pytest.mark.parametrize("name", ["index.lock", "HEAD.lock"])
def test_cleanup_preserves_a_pending_git_operation(tmp_path: Path, git_helper: GitHelper, name: str) -> None:
    env = setup(tmp_path, git_helper)
    tree = env.create()
    lock = tree.candidate.git_dir / name
    lock.write_bytes(b"pending")
    with pytest.raises(ConfigError, match="ロック"):
        tree.remove()
    assert lock.read_bytes() == b"pending" and tree.candidate.root.is_dir()
    lock.unlink()
    tree.remove()


def test_an_extra_case_variant_of_git_is_never_silently_deleted(tmp_path: Path, git_helper: GitHelper) -> None:
    env = setup(tmp_path, git_helper)
    tree = env.create()
    alias = tree.candidate.root / ".GiT"
    if alias.exists():
        pytest.skip("大文字と小文字を区別しないファイルシステム")
    alias.mkdir()
    (alias / "data").write_bytes(b"unverified")
    with pytest.raises(ConfigError):
        tree.remove()
    assert (alias / "data").read_bytes() == b"unverified"


def test_recover_uses_stored_identity_and_handles_finished_cleanup(tmp_path: Path, git_helper: GitHelper) -> None:
    env = setup(tmp_path, git_helper)
    tree = env.create()
    root = tree.candidate.root
    prefix = (env.location, env.evaluator, env.base, root.name)
    path = "w/" + root.name
    for bad in (None, "other"):
        with pytest.raises(ConfigError, match="所有"):
            recover_worktree(*prefix, path, bad)
    with pytest.raises(ConfigError, match="相対パス"):
        recover_worktree(*prefix, "w/other", tree.identity())
    owned = recover_worktree(*prefix, path, tree.identity())
    assert owned and owned.candidate == tree.candidate
    owned.remove()
    assert recover_worktree(*prefix, path, tree.identity()) is None


def test_recovery_does_not_delete_replaced_directory(tmp_path: Path, git_helper: GitHelper) -> None:
    env = setup(tmp_path, git_helper)
    tree = env.create()
    root = tree.candidate.root
    moved = root.rename(tmp_path / "moved")
    root.mkdir()
    (root / ".git").write_bytes((moved / ".git").read_bytes())
    with pytest.raises(ConfigError, match="所有"):
        recover_worktree(env.location, env.evaluator, env.base, root.name, "w/" + root.name, tree.identity())
    assert (root / ".git").exists() and (moved / "a.txt").exists()
