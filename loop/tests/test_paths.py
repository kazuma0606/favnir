"""git ディレクトリの場所の読み取り（spec 決めること 2 の 4）。git は起動しない。"""

from pathlib import Path

import pytest
from support import GitHelper

from dele.errors import ConfigError
from dele.paths import find_git_dirs, is_within


def test_normal_checkout_has_one_git_dir(tmp_path: Path) -> None:
    (tmp_path / ".git").mkdir()

    assert find_git_dirs(tmp_path) == ((tmp_path / ".git").resolve(),)


def test_missing_dot_git_means_no_git_dirs(tmp_path: Path) -> None:
    assert find_git_dirs(tmp_path) == ()


def test_linked_worktree_has_git_dir_and_common_dir(tmp_path: Path, git_helper: GitHelper) -> None:
    repo = git_helper.init_repo(tmp_path / "repo", {"a.txt": "a\n"})
    worktree = git_helper.add_worktree(repo, tmp_path / "wt")

    git_dir, common_dir = find_git_dirs(worktree)

    assert git_dir.parent == (repo / ".git" / "worktrees").resolve()
    assert common_dir == (repo / ".git").resolve()


def test_git_file_without_commondir_uses_the_git_dir(tmp_path: Path) -> None:
    git_dir = tmp_path / "gitdir"
    git_dir.mkdir()
    (tmp_path / "wt").mkdir()
    (tmp_path / "wt" / ".git").write_text("gitdir: ../gitdir\n", encoding="utf-8")

    assert find_git_dirs(tmp_path / "wt") == (git_dir.resolve(),)


def test_relative_commondir_is_read_from_the_git_dir(tmp_path: Path) -> None:
    common = tmp_path / "common"
    git_dir = common / "worktrees" / "wt"
    git_dir.mkdir(parents=True)
    (git_dir / "commondir").write_text("../..\n", encoding="utf-8")
    (tmp_path / "wt").mkdir()
    (tmp_path / "wt" / ".git").write_text(f"gitdir: {git_dir}\n", encoding="utf-8")

    assert find_git_dirs(tmp_path / "wt") == (git_dir.resolve(), common.resolve())


@pytest.mark.parametrize(
    ("content", "message"),
    [
        (b"not a pointer\n", "gitdir: <パス>"),
        (b"gitdir: \n", "gitdir: <パス>"),
        (b"", "1 行のパスではありません"),
        (b"gitdir: a\ngitdir: b\n", "1 行のパスではありません"),
        (b"\xff\xfe", "UTF-8"),
    ],
)
def test_malformed_git_file_is_rejected(tmp_path: Path, content: bytes, message: str) -> None:
    (tmp_path / ".git").write_bytes(content)

    with pytest.raises(ConfigError, match=message):
        find_git_dirs(tmp_path)


def test_is_within_is_one_directional(tmp_path: Path) -> None:
    inner = tmp_path / "a" / "b"

    assert is_within(inner, tmp_path / "a")
    assert is_within(tmp_path / "a", tmp_path / "a")
    assert not is_within(tmp_path / "a", inner)
    assert not is_within(tmp_path / "a-b", tmp_path / "a")


def test_absolute_path_arg_preserves_link_and_parent(tmp_path: Path) -> None:
    from dele.paths import absolute_path_arg, resolve_path_arg

    target = tmp_path / "target" / "child"
    target.mkdir(parents=True)
    link = tmp_path / "link"
    try:
        link.symlink_to(target, target_is_directory=True)
    except OSError:
        pytest.skip("シンボリックリンクを作成できない")
    raw = "link/../state"
    given = absolute_path_arg(raw, base=tmp_path, home=Path.home, what="test")
    assert given == link / ".." / "state"
    assert resolve_path_arg(raw, base=tmp_path, home=Path.home, what="test") == given.resolve()
