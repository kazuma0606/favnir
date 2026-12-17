"""基準の木と作業ツリーの比べ方（v0.3.0 の spec 決めること 1）。本物の git と一時的なリポジトリで確かめる。"""

import os
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

import pytest
from support import GitHelper, make_dir_link

from dele.evaluator.workspace import GitError
from dele.precheck.model import PrecheckError
from dele.precheck.tree import RepoGit, base_tree, find_changes, walk_worktree

WINDOWS = sys.platform == "win32"
FILES = {
    ".gitignore": "build/\n",
    "README.md": "hello\n",
    "fav/Cargo.toml": "[package]\nname = \"fav\"\n",
    "fav/src/lib.rs": "fn a() {}\n",
}


@dataclass
class Repo:
    helper: GitHelper
    path: Path
    worktree: Path
    git: RepoGit

    def changes(self, rev: str = "HEAD") -> list[tuple[str, str]]:
        base = base_tree(self.git, self.git.resolve_commit(rev))
        tree = walk_worktree(self.worktree)
        return [(change.path, change.kind.value) for change in find_changes(base, tree, self.worktree)]

    def commit_index_entry(self, mode: str, path: str) -> str:
        """作業ツリーを使わずに、index に項目を足してコミットする（シンボリックリンクなどを、権限なしで基準に入れる）。"""
        oid = self.helper.run("rev-parse", "HEAD:README.md", cwd=self.path).strip()
        target = self.helper.run("rev-parse", "HEAD", cwd=self.path).strip() if mode == "160000" else oid
        # Git for Windows は予約された名前を index に入れない（core.protectNTFS）ので、ここでだけ外す
        self.helper.run("-c", "core.protectNTFS=false", "update-index", "--add", "--cacheinfo", f"{mode},{target},{path}", cwd=self.path)
        self.helper.run("commit", "--quiet", "-m", f"add {path}", cwd=self.path)
        return self.git.resolve_commit("HEAD")


def make_repo(root: Path, helper: GitHelper) -> Repo:
    path = helper.init_repo(root / "repo", FILES)
    worktree = helper.add_worktree(path, root / "wt")
    return Repo(helper=helper, path=path, worktree=worktree, git=RepoGit(git=("git",), common_dir=path / ".git", env=helper.env))


@pytest.fixture
def repo(tmp_path: Path, git_helper: GitHelper) -> Repo:
    return make_repo(tmp_path, git_helper)


def test_unchanged_worktree_has_no_changes(repo: Repo) -> None:
    base = base_tree(repo.git, repo.git.resolve_commit("HEAD"))
    assert sorted(base) == sorted(FILES)
    assert base["README.md"].size == len("hello\n")
    tree = walk_worktree(repo.worktree)
    assert sorted(tree.files) == sorted(FILES)  # ルートの .git は辿らない
    assert tree.irregular == ()
    assert repo.changes() == []


def test_same_size_rewrite_is_found_by_hash_even_with_the_old_mtime(repo: Repo) -> None:
    readme = repo.worktree / "README.md"
    before = readme.stat()
    readme.write_bytes(b"jello\n")
    os.utime(readme, ns=(before.st_atime_ns, before.st_mtime_ns))
    assert repo.changes() == [("README.md", "modified")]


def test_size_change_deletion_and_addition(repo: Repo) -> None:
    (repo.worktree / "README.md").write_bytes(b"hello, world\n")
    (repo.worktree / "fav" / "src" / "lib.rs").unlink()
    (repo.worktree / "fav" / "src" / "new.rs").write_bytes(b"fn b() {}\n")
    assert repo.changes() == [("README.md", "modified"), ("fav/src/lib.rs", "deleted"), ("fav/src/new.rs", "added")]


def test_files_ignored_by_gitignore_are_still_changes(repo: Repo) -> None:
    (repo.worktree / "build").mkdir()
    (repo.worktree / "build" / "out.bin").write_bytes(b"\0")
    assert repo.changes() == [("build/out.bin", "added")]


def test_line_ending_conversion_is_not_applied(repo: Repo) -> None:
    # 中身のバイト列をそのまま比べる（CRLF にしたら変更）
    (repo.worktree / "README.md").write_bytes(b"hello\r\n")
    assert repo.changes() == [("README.md", "modified")]


def test_nested_git_directories_and_files_are_irregular(repo: Repo) -> None:
    (repo.worktree / "sub" / ".git").mkdir(parents=True)
    (repo.worktree / "sub" / ".git" / "config").write_bytes(b"[core]\n")
    (repo.worktree / "fav" / ".GIT").write_bytes(b"gitdir: elsewhere\n")
    tree = walk_worktree(repo.worktree)
    assert tree.irregular == ("fav/.GIT", "sub/.git")
    assert repo.changes() == []  # 中に入らず、変更にもしない


def test_directory_links_are_irregular_and_not_followed(repo: Repo) -> None:
    make_dir_link(repo.worktree / "link", repo.worktree / "fav")
    tree = walk_worktree(repo.worktree)
    assert tree.irregular == ("link",)
    assert "link/Cargo.toml" not in tree.files


def _raw(path: Path) -> str:
    """予約された名前を作り、消すためのパス。Win32 のパスでは作れない（装置を開く、末尾の . が落ちる）ので、Windows では拡張されたパスにする。"""
    return f"\\\\?\\{path}" if WINDOWS else str(path)


def test_reserved_names_are_irregular_and_not_entered(repo: Repo) -> None:
    file = _raw(repo.worktree / "aux.txt")
    dotted = _raw(repo.worktree / "fav" / "x.")
    directory = _raw(repo.worktree / "con")
    inner = _raw(repo.worktree / "con" / "a.txt")
    created: list[tuple[str, bool]] = []
    try:
        for raw in (file, dotted):
            with open(raw, "wb") as stream:
                stream.write(b"x")
            created.append((raw, False))
        os.mkdir(directory)
        created.append((directory, True))
        with open(inner, "wb") as stream:
            stream.write(b"x")
        created.insert(0, (inner, False))
        tree = walk_worktree(repo.worktree)
        assert tree.irregular == ("aux.txt", "con", "fav/x.")
        assert repo.changes() == []  # 中に入らず、変更にもしない
    finally:
        for raw, is_dir in created:  # 中のファイルが先頭、ディレクトリが最後
            (os.rmdir if is_dir else os.remove)(raw)


@pytest.mark.parametrize(
    ("mode", "path", "message"),
    [
        ("120000", "link", "シンボリックリンク"),
        ("160000", "sub", "サブモジュール"),
        ("100644", "readme.md", "大文字と小文字"),
        ("100644", "FAV/x.txt", "大文字と小文字"),
        ("100644", "fav/aux.rs", "予約された名前"),
        ("100644", "nul/x.txt", "予約された名前"),
        # ntpath.isreserved だけでは当たらない、区切りとドライブ・代替データストリームの形（コードレビュー LOW-2）
        ("100644", "fav/a\\b.txt", "予約された名前"),
    ],
)
def test_base_trees_that_cannot_be_judged(repo: Repo, mode: str, path: str, message: str) -> None:
    commit = repo.commit_index_entry(mode, path)
    with pytest.raises(PrecheckError, match=message):
        base_tree(repo.git, commit)


def test_base_tree_with_a_colon_in_a_name_cannot_be_judged(repo: Repo) -> None:
    # Git for Windows は core.protectNTFS=false でも : を含むパスを index に入れないので、木を git mktree で直接作る
    def git(*args: str, data: bytes | None = None) -> bytes:
        completed = subprocess.run(
            ["git", *args], cwd=repo.path, env=repo.helper.env, input=data, capture_output=True, check=True, timeout=120
        )
        return completed.stdout

    oid = git("rev-parse", "HEAD:README.md").decode().strip()
    entries = git("ls-tree", "-z", "HEAD") + f"100644 blob {oid}\tx:y.rs\0".encode()
    tree = git("mktree", "-z", data=entries).decode().strip()
    commit = git("commit-tree", tree, "-p", "HEAD", "-m", "add x:y.rs").decode().strip()
    with pytest.raises(PrecheckError, match="予約された名前"):
        base_tree(repo.git, repo.git.resolve_commit(commit))


def test_resolving_the_base(repo: Repo) -> None:
    head = repo.helper.run("rev-parse", "HEAD", cwd=repo.path).strip()
    assert repo.git.resolve_commit("main") == head
    assert repo.git.resolve_commit(head[:10]) == head
    with pytest.raises(GitError):
        repo.git.resolve_commit("no-such-branch")
    tree = repo.helper.run("rev-parse", "HEAD^{tree}", cwd=repo.path).strip()
    with pytest.raises(GitError):
        repo.git.resolve_commit(tree)  # 木はコミットにできない


def test_sha256_repositories(tmp_path: Path, git_helper: GitHelper) -> None:
    path = tmp_path / "repo256"
    path.mkdir()
    git_helper.run("init", "--quiet", "--object-format=sha256", "--initial-branch=main", cwd=path)
    (path / "a.txt").write_bytes(b"abc\n")
    git_helper.run("add", "--all", cwd=path)
    git_helper.run("commit", "--quiet", "-m", "initial", cwd=path)
    worktree = git_helper.add_worktree(path, tmp_path / "wt256")
    repo = Repo(helper=git_helper, path=path.resolve(), worktree=worktree, git=RepoGit(git=("git",), common_dir=path / ".git", env=git_helper.env))
    assert len(repo.git.resolve_commit("HEAD")) == 64
    assert repo.changes() == []
    (worktree / "a.txt").write_bytes(b"abd\n")
    assert repo.changes() == [("a.txt", "modified")]
