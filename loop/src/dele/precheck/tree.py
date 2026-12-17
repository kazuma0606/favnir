"""基準のコミットの木と、候補の作業ツリーの比べ方（v0.3.0 の spec 決めること 1）。

git の index、``git status``、``.gitignore`` は使わない。作業ツリーのファイルそのものを、基準の木の blob と比べる。
大きさが違えば読まずに変更とし、同じなら ``blob <大きさ>\\0`` と中身のバイト列から blob の ID を計算して比べる
（フィルターや改行の変換をかけない）。読む量は基準のファイルの大きさで抑えられる。
"""

import hashlib
import ntpath
import os
import stat
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path

from dele.evaluator.workspace import run_git
from dele.precheck.model import ChangeKind, PrecheckError

_REGULAR_MODES = frozenset({"100644", "100755"})
_HASH_BY_LENGTH = {40: "sha1", 64: "sha256"}


@dataclass(frozen=True)
class BaseEntry:
    """基準の木の 1 ファイル。"""

    mode: str
    oid: str
    size: int


@dataclass(frozen=True)
class Change:
    """基準の木と比べた変更。``path`` は ``/`` 区切りの相対パス。"""

    path: str
    kind: ChangeKind


@dataclass(frozen=True)
class Worktree:
    """辿った作業ツリー。``files`` は通常のファイルの大きさ、``irregular`` は通常のファイルでないもの（規則 P7）。"""

    files: Mapping[str, int]
    irregular: tuple[str, ...]


@dataclass(frozen=True)
class RepoGit:
    """共通の git ディレクトリに対して読むだけの git（``rev-parse``、``ls-tree``、``cat-file``）。"""

    git: tuple[str, ...]
    common_dir: Path
    env: Mapping[str, str]

    def run(self, *args: str) -> bytes:
        argv = [*self.git, "--no-optional-locks", f"--git-dir={self.common_dir}", *args]
        return run_git(argv, cwd=self.common_dir, env=self.env)

    def resolve_commit(self, rev: str) -> str:
        """``rev`` をコミットの ID にする。解決できなければ :class:`~dele.evaluator.workspace.GitError`。"""
        commit = self.run("rev-parse", "--verify", "--quiet", f"{rev}^{{commit}}").decode("ascii", errors="replace").strip()
        if len(commit) not in _HASH_BY_LENGTH or any(char not in "0123456789abcdef" for char in commit):
            raise PrecheckError(f"git rev-parse の出力がコミットの ID ではありません: {commit!r}")
        return commit

    def blob(self, oid: str) -> bytes:
        return self.run("cat-file", "blob", oid)


def base_tree(git: RepoGit, commit: str) -> dict[str, BaseEntry]:
    """基準のコミットの木のファイル。

    シンボリックリンク、サブモジュール、大文字と小文字だけが違うパス、予約された名前（:func:`is_reserved_name`）があれば判定できない
    （どれも Windows の作業ツリーにそのまま置けず、変更の無い候補でも変更に見える）。
    """
    output = git.run("ls-tree", "-r", "-l", "-z", "--full-tree", commit)
    entries: dict[str, BaseEntry] = {}
    for record in output.split(b"\0"):
        if not record:
            continue
        meta, separator, raw_path = record.partition(b"\t")
        fields = meta.decode("ascii", errors="replace").split()
        if not separator or len(fields) != 4:
            raise PrecheckError(f"git ls-tree の出力を読めません: {record[:200]!r}")
        try:
            path = raw_path.decode("utf-8")
        except UnicodeDecodeError as error:
            raise PrecheckError(f"基準に UTF-8 でないパスがあります: {raw_path[:200]!r}") from error
        mode, kind, oid, size = fields
        if mode == "120000":
            raise PrecheckError(f"基準にシンボリックリンクがあります（{path}）")
        if mode == "160000":
            raise PrecheckError(f"基準にサブモジュールがあります（{path}）")
        if mode not in _REGULAR_MODES or kind != "blob" or not size.isdigit() or len(oid) not in _HASH_BY_LENGTH:
            raise PrecheckError(f"基準の木の項目を読めません（{path}: {mode} {kind} {size}）")
        if any(is_reserved_name(part) for part in path.split("/")):
            raise PrecheckError(f"基準に、Windows で予約された名前のパスがあります（{path}）")
        entries[path] = BaseEntry(mode=mode, oid=oid, size=int(size))
    _check_case_collisions(entries)
    return entries


def _check_case_collisions(paths: Iterable[str]) -> None:
    """大文字と小文字だけが違うパス（ディレクトリを含む）があれば :class:`PrecheckError`。Windows の作業ツリーには片方しか置けない。"""
    seen: dict[str, str] = {}
    for path in paths:
        parts = path.split("/")
        for depth in range(1, len(parts) + 1):
            prefix = "/".join(parts[:depth])
            other = seen.setdefault(prefix.casefold(), prefix)
            if other != prefix:
                raise PrecheckError(f"基準に、大文字と小文字だけが違うパスがあります（{other}、{prefix}）")


def is_reserved_name(name: str) -> bool:
    """Windows で予約された名前か（``con``、``aux.txt``、末尾が ``.`` や空白、``\\``・``/``・``:`` を含む名前、制御文字など）。

    Win32 のパスでは正しく開けない（装置を開く、末尾が落ちて別のファイルを指す、区切りやドライブ・代替データストリームとして読まれる）。
    ``ntpath.isreserved`` は 1 つの名前をさらに ``\\`` で分け、ドライブの部分を除いてから判定するので（``a\\b.txt``、``a:b`` が ``False``）、
    区切りと ``:`` は先に見る。``ntpath`` は純粋な Python なので、OS によらず同じ結果になる。
    """
    return any(char in name for char in "\\/:") or ntpath.isreserved(name)


def walk_worktree(root: Path) -> Worktree:
    """作業ツリーを辿る。ルートの ``.git`` は除く。リンクは辿らない。

    通常のファイルでないもの（シンボリックリンク、ジャンクション、そのほかの再解析ポイント、装置など）、ルート以外の ``.git``、
    予約された名前（:func:`is_reserved_name`。ディレクトリも）は、中に入らずに ``irregular`` に入れる。
    名前の判定は ``stat`` より前にする（予約された名前で装置を開かないため）。
    """
    files: dict[str, int] = {}
    irregular: list[str] = []
    stack: list[tuple[str, str]] = [("", str(root))]
    while stack:
        prefix, directory = stack.pop()
        try:
            with os.scandir(directory) as iterator:
                entries = list(iterator)
        except OSError as error:
            raise PrecheckError(f"作業ツリーを読めません（{prefix or '.'}）: {error.strerror or error}") from error
        for entry in entries:
            relative = f"{prefix}{entry.name}"
            folded = entry.name.casefold()
            if not prefix and folded == ".git":
                continue
            if folded == ".git" or is_reserved_name(entry.name):
                irregular.append(relative)
                continue
            try:
                info = entry.stat(follow_symlinks=False)
                link = entry.is_symlink() or entry.is_junction()
            except OSError as error:
                raise PrecheckError(f"作業ツリーのファイルを読めません（{relative}）: {error.strerror or error}") from error
            if link or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
                irregular.append(relative)
            elif stat.S_ISDIR(info.st_mode):
                stack.append((f"{relative}/", entry.path))
            elif stat.S_ISREG(info.st_mode):
                files[relative] = info.st_size
            else:
                irregular.append(relative)
    return Worktree(files=files, irregular=tuple(sorted(irregular)))


def find_changes(base: Mapping[str, BaseEntry], worktree: Worktree, root: Path) -> list[Change]:
    """基準の木と作業ツリーの変更（パスの順）。"""
    changes: list[Change] = []
    for path, entry in base.items():
        size = worktree.files.get(path)
        if size is None:
            changes.append(Change(path, ChangeKind.DELETED))
        elif size != entry.size or not _same_blob(root.joinpath(*path.split("/")), entry, path):
            changes.append(Change(path, ChangeKind.MODIFIED))
    changes.extend(Change(path, ChangeKind.ADDED) for path in worktree.files if path not in base)
    return sorted(changes, key=lambda change: change.path)


def _same_blob(file: Path, entry: BaseEntry, relative: str) -> bool:
    try:
        with file.open("rb") as stream:
            data = stream.read(entry.size + 1)
    except OSError as error:
        raise PrecheckError(f"作業ツリーのファイルを読めません（{relative}）: {error.strerror or error}") from error
    if len(data) != entry.size:
        return False
    digest = hashlib.new(_HASH_BY_LENGTH[len(entry.oid)])
    digest.update(b"blob %d\0" % entry.size)
    digest.update(data)
    return digest.hexdigest() == entry.oid
