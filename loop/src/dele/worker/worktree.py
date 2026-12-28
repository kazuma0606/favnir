"""試行専用の linked worktree。登録と作成時の実体が合うものだけを掃除する。"""

import os
import re
import sys
from dataclasses import dataclass
from pathlib import Path

from dele.errors import ConfigError
from dele.evaluator.environ import filtered_env, find_executable
from dele.evaluator.workspace import Candidate, Evaluator, GitError, run_git, validate_candidate
from dele.paths import overlaps
from dele.precheck.model import PrecheckError
from dele.precheck.tree import BaseEntry, RepoGit, base_tree, walk_worktree
from dele.state.location import MARKER, StateLocation, check_directory, check_entries, check_file, read_marker


def control_repo(evaluator: Evaluator, location: StateLocation) -> RepoGit:
    env, _ = filtered_env(os.environ)
    git = find_executable("git", env, platform=sys.platform)
    if git is None:
        raise GitError("git が見つかりません")
    env.update(
        GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull, GIT_TERMINAL_PROMPT="0",
        GIT_NO_LAZY_FETCH="1", GIT_ALLOW_PROTOCOL="", GIT_NO_REPLACE_OBJECTS="1", LC_ALL="C",
    )
    # 目印は検査済みの通常ファイル。その下にフックは存在しない。
    argv = (
        str(git), "--no-replace-objects", "-c", f"core.hooksPath={location.path / MARKER}", "-c", "core.fsmonitor=false",
        "-c", "core.autocrlf=false", "-c", "core.eol=lf", "-c", "core.sparseCheckout=false",
        "-c", "core.protectNTFS=true", "-c", "core.protectHFS=true", "-c", "core.splitIndex=false",
        "-c", "submodule.recurse=false", "-c", "gc.auto=0",
    )
    return RepoGit(argv, evaluator.common_dir, env)


def _manage(repo: RepoGit, *args: str) -> None:
    # 登録の作成・削除は共通の管理領域から行う。候補の .git に探索させない。
    run_git(
        [*repo.git, "--no-optional-locks", f"--git-dir={repo.common_dir}", "worktree", *args],
        cwd=repo.common_dir, env=repo.env,
    )


def checked_tree(repo: RepoGit, oid: str) -> dict[str, BaseEntry]:
    entries = base_tree(repo, oid)
    for path in entries:
        if any(part.casefold() in {"", ".", "..", ".git"} for part in path.split("/")):
            raise PrecheckError("git の管理用または不正なパスが木に含まれます")
    return entries


def _check_store(location: StateLocation, evaluator: Evaluator) -> None:
    check_entries(location.path)
    if read_marker(location.path) != location:
        raise ConfigError("状態の置き場が変わりました")
    if any(overlaps(location.path, path) for path in evaluator.protected):
        raise ConfigError("状態の置き場が評価器のリポジトリと重なります")


def relative_path(step_id: str) -> str:
    if not re.fullmatch("step-[0-9a-f]{32}", step_id):
        raise ConfigError("作業ツリー用の step_id が不正です")
    return f"w/{step_id}"


def _directory(path: Path) -> os.stat_result:
    if not check_directory(path):
        raise ConfigError(f"ディレクトリがありません: {path}")
    return path.lstat()


def _check_registrations(repo: RepoGit, root: Path, *, expected: int) -> None:
    # remove は管理ディレクトリの ID でなくパスから登録を選ぶ。同じ場所に複数の登録があれば触らない。
    records = repo.run("worktree", "list", "--porcelain", "-z")
    count = sum(
        Path(os.fsdecode(record.removeprefix(b"worktree "))) == root
        for record in records.split(b"\0") if record.startswith(b"worktree ")
    )
    if count != expected:
        raise ConfigError("同じ場所を指す作業ツリーの登録数が一致しません")


def _registration(root: Path, evaluator: Evaluator, base: str) -> Candidate:
    # walk_worktree はルートの .git を大小文字を区別せず除く。別名の項目が紛れていないか先に見る。
    if [p.name for p in root.iterdir() if p.name.casefold() == ".git"] != [".git"]:
        raise ConfigError("作業ツリーの .git が不正です")
    parent = evaluator.common_dir / "worktrees"
    _directory(parent)
    admin = parent / root.name
    _directory(admin)
    for path in (root / ".git", admin / "gitdir", admin / "commondir", admin / "HEAD", admin / "index"):
        if check_file(path) is None:
            raise ConfigError(f"作業ツリーの管理ファイルがありません: {path.name}")
    candidate = validate_candidate(root, evaluator)
    if candidate.git_dir != admin or (admin / "HEAD").read_bytes().strip() != base.encode("ascii"):
        raise ConfigError("作業ツリーの登録または基準の detached HEAD が変わりました")
    return candidate


@dataclass(frozen=True, slots=True)
class OwnedWorktree:
    location: StateLocation
    evaluator: Evaluator
    repo: RepoGit
    base: str
    candidate: Candidate
    root_stat: os.stat_result
    admin_stat: os.stat_result

    def identity(self) -> str:
        # Windows のファイル ID はイベントの整数の上限（符号付き 64 ビット）を超え得る。
        return f"{self.root_stat.st_dev}:{self.root_stat.st_ino}/{self.admin_stat.st_dev}:{self.admin_stat.st_ino}"

    def check(self) -> None:
        _check_store(self.location, self.evaluator)
        root = self.candidate.root
        _directory(root.parent)
        if not os.path.samestat(self.root_stat, _directory(root)):
            raise ConfigError("作業ツリーが別のディレクトリに変わりました")
        _directory(self.candidate.git_dir.parent)
        if not os.path.samestat(self.admin_stat, _directory(self.candidate.git_dir)):
            raise ConfigError("作業ツリーの管理ディレクトリが変わりました")
        if _registration(root, self.evaluator, self.base) != self.candidate:
            raise ConfigError("作業ツリーの登録が変わりました")

    def remove(self) -> None:
        self.check()
        if walk_worktree(self.candidate.root).irregular:
            raise ConfigError("作業ツリー内にリンクなどがあります。掃除を中止します")
        _check_registrations(self.repo, self.candidate.root, expected=1)
        # 走査の間に起きた変更も確かめる。remove --force は index.lock や HEAD.lock を保護しない。
        self.check()
        if any(p.name.casefold().endswith(".lock") or p.name == "locked" for p in self.candidate.git_dir.iterdir()):
            raise ConfigError("作業ツリーに git のロックが残っています。掃除を中止します")
        _manage(self.repo, "remove", "--force", str(self.candidate.root))


def create_worktree(location: StateLocation, evaluator: Evaluator, base: str, step_id: str) -> OwnedWorktree:
    root = location.path / relative_path(step_id)
    _check_store(location, evaluator)
    repo = control_repo(evaluator, location)
    if not re.fullmatch("[0-9a-f]{40}", base) or repo.run("cat-file", "-t", base) != b"commit\n":
        raise ConfigError("基準にはコミットの ID を指定してください")
    checked_tree(repo, base)
    registrations = evaluator.common_dir / "worktrees"
    if check_directory(registrations) and check_directory(registrations / root.name):
        raise ConfigError("同じ ID の作業ツリーが既に登録されています")
    _check_registrations(repo, root, expected=0)
    if not check_directory(root.parent):
        root.parent.mkdir(mode=0o700)
    _directory(root.parent)
    root.mkdir(mode=0o700)
    identity = _directory(root)
    _manage(repo, "add", "--quiet", "--detach", str(root), base)
    # add の成否や同一性が不明な作業ツリーは残し、再開時に照合する。
    _check_store(location, evaluator)
    _directory(root.parent)
    if not os.path.samestat(identity, _directory(root)):
        raise ConfigError("作成中に作業ツリーのディレクトリが変わりました")
    candidate = _registration(root, evaluator, base)
    owned = OwnedWorktree(location, evaluator, repo, base, candidate, identity, _directory(candidate.git_dir))
    owned.check()
    return owned


def recover_worktree(
    location: StateLocation, evaluator: Evaluator, base: str, step_id: str, path: str, identity: str | None,
) -> OwnedWorktree | None:
    """既に掃除済みなら None。登録や所有を確定できないときは消さずに止める。"""
    _check_store(location, evaluator)
    if path != relative_path(step_id):
        raise ConfigError("記録された作業ツリーの相対パスが一致しません")
    repo = control_repo(evaluator, location)
    root = location.path / path
    admin = evaluator.common_dir / "worktrees" / root.name
    has_root = check_directory(root.parent) and check_directory(root)
    has_admin = check_directory(admin.parent) and check_directory(admin)
    _check_registrations(repo, root, expected=int(has_root))
    if not has_root and not has_admin:
        return None
    if not has_root or not has_admin or not identity:
        raise ConfigError("作業ツリーの所有を確認できません")
    candidate = _registration(root, evaluator, base)
    tree = OwnedWorktree(location, evaluator, repo, base, candidate, _directory(root), _directory(admin))
    if identity != tree.identity():
        raise ConfigError("作業ツリーの所有が一致しません")
    tree.check()
    return tree
