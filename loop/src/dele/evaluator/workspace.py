"""評価器のチェックアウトと候補の作業ツリー（spec 決めること 2）、G8 のスナップショット（spec §6）。

候補は、評価器と同じリポジトリの linked worktree に限る。候補の ``.git`` は git を使わずに読んで確かめ、
以後、候補に対する git はすべて ``--git-dir`` と ``--work-tree`` と ``GIT_COMMON_DIR`` を明示して実行する。
評価中に候補のコードが ``.git`` ファイルや ``commondir`` を書き換えても、git の実行先は変わらない。

ただし git は実行のたびに、git ディレクトリの中身（``HEAD``、``index``、``config`` など）を読む。
候補のコードはそれらも書き換えられるので、G8 では主なメタデータのファイルのハッシュも前後で比べる。
共通の git ディレクトリへの書き換えは、評価の後も人のチェックアウトに残る（防げない。G8 で検出するだけ）。
"""

import hashlib
import shutil
import stat
import subprocess
import tempfile
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from enum import StrEnum
from pathlib import Path, PurePosixPath

from dele.errors import ConfigError
from dele.paths import find_git_dirs, find_repo_root, normalize, overlaps, read_gitdir_pointer, read_pointer_text

_GIT_TIMEOUT_SECONDS = 300
_HASH_CHUNK = 1024 * 1024
UNREADABLE = "unreadable"
# G8 で前後のハッシュを比べる git のメタデータ（候補の git ディレクトリと、共通の git ディレクトリ）
_WORKTREE_META = ("HEAD", "commondir", "gitdir", "config.worktree", "index")
_COMMON_META = ("config", "config.worktree", "info/exclude", "packed-refs")
# 既知のパターン（generated、known_issues）に当たるパスで、評価の後の状態として許すもの（v0.2.1 の spec 決めること 4）。
# 状態の 2 文字の XY のうち Y（作業ツリーの側）だけを見る。X（index の側）の変更は、index のハッシュで別に検出する
_KNOWN_WHOLE_STATES = frozenset({"??", "!!"})
_KNOWN_WORKTREE_STATES = frozenset({"M", " "})


class GitError(Exception):
    """git の実行に失敗した（評価器が判断できない）。"""


@dataclass(frozen=True)
class Evaluator:
    """評価器のチェックアウト。``git_dirs`` の最後が共通の git ディレクトリ。"""

    root: Path
    git_dirs: tuple[Path, ...]

    @property
    def common_dir(self) -> Path:
        return self.git_dirs[-1]

    @property
    def protected(self) -> tuple[Path, ...]:
        """守る対象（ルート、git ディレクトリ、共通の git ディレクトリ）。"""
        return (self.root, *self.git_dirs)


def evaluator_at(root: Path) -> Evaluator:
    """``root`` を評価器のチェックアウトとして扱う（git ディレクトリは ``.git`` から読む）。"""
    normalized = normalize(root, what="評価器のチェックアウト")
    git_dirs = find_git_dirs(normalized)
    if not git_dirs:
        raise ConfigError(f"評価器のチェックアウトに .git がありません: {normalized}")
    return Evaluator(root=normalized, git_dirs=git_dirs)


def locate_evaluator() -> Evaluator:
    """このパッケージのファイルの位置から、評価器のチェックアウトを探す。見つからなければ :class:`ConfigError`。"""
    root = find_repo_root(Path(__file__).resolve().parent)
    if root is None:
        raise ConfigError("評価器のチェックアウトが見つかりません。dele はリポジトリのチェックアウトから実行してください")
    return evaluator_at(root)


def check_loop_source(evaluator: Evaluator) -> None:
    """リポジトリ内の .venv に別の wheel があっても、固定したソースと取り違えない。"""
    expected = evaluator.root / "loop" / "src" / "dele" / "evaluator" / "workspace.py"
    if Path(__file__).resolve() != expected:
        raise ConfigError("制御ループは固定するチェックアウトの loop/src から起動してください")


@dataclass(frozen=True)
class Candidate:
    """検証済みの候補の作業ツリー。``dot_git`` は検証した時点の ``.git`` ファイルの中身。"""

    root: Path
    git_dir: Path
    dot_git: bytes


def validate_candidate(root: Path, evaluator: Evaluator) -> Candidate:
    """候補が評価器と同じリポジトリの linked worktree であることを確かめる。git は起動しない。

    ``root`` は正規化した絶対パスで渡す。
    """
    for protected in evaluator.protected:
        if overlaps(root, protected):
            raise ConfigError(f"候補が評価器のチェックアウトと重なっています（候補: {root}、評価器の側: {protected}）")
    dot_git = root / ".git"
    if dot_git.is_symlink() or not dot_git.is_file():
        raise ConfigError(
            f"候補は git worktree add で作った作業ツリーにしてください（.git がファイルではありません）: {root}"
        )
    try:
        data = dot_git.read_bytes()
    except OSError as error:
        raise ConfigError(f"{dot_git} を読めません: {error.strerror or error}") from error
    git_dir = normalize(read_gitdir_pointer(dot_git), what="候補の git ディレクトリ")

    worktrees = evaluator.common_dir / "worktrees"
    if git_dir.parent != worktrees or not git_dir.is_dir():
        raise ConfigError(
            f"候補が評価器と同じリポジトリの worktree ではありません（git ディレクトリ: {git_dir}、期待: {worktrees} の下）"
        )
    back = _pointer_path(git_dir / "gitdir", base=git_dir)
    if back != normalize(dot_git, what="候補の .git"):
        raise ConfigError(f"候補の git ディレクトリが別の作業ツリーを指しています（{back}）")
    common = _pointer_path(git_dir / "commondir", base=git_dir)
    if common != evaluator.common_dir:
        raise ConfigError(f"候補の共通の git ディレクトリが評価器のものと違います（{common}）")
    return Candidate(root=root, git_dir=git_dir, dot_git=data)


def _pointer_path(path: Path, *, base: Path) -> Path:
    target = Path(read_pointer_text(path))
    return normalize(target if target.is_absolute() else base / target, what=str(path))


def run_git(argv: Sequence[str], *, cwd: Path, env: Mapping[str, str]) -> bytes:
    """git を実行して標準出力をバイトで返す。失敗は :class:`GitError`。"""
    try:
        completed = subprocess.run(
            list(argv),
            cwd=cwd,
            env=dict(env),
            stdin=subprocess.DEVNULL,
            capture_output=True,
            timeout=_GIT_TIMEOUT_SECONDS,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        raise GitError(f"git を実行できません: {error}") from error
    if completed.returncode != 0:
        stderr = completed.stderr.decode("utf-8", errors="replace").strip()
        raise GitError(f"git が終了コード {completed.returncode} で失敗しました: {stderr}")
    return completed.stdout


@dataclass(frozen=True)
class CandidateGit:
    """候補に対する git。``--git-dir`` と ``--work-tree`` を明示し、候補の ``.git`` ファイルを読ませない。"""

    git: tuple[str, ...]
    candidate: Candidate
    common_dir: Path
    env: Mapping[str, str]

    def _run(self, *args: str) -> bytes:
        argv = [
            *self.git,
            "--no-optional-locks",  # git status が index を書き換えないように
            f"--git-dir={self.candidate.git_dir}",
            f"--work-tree={self.candidate.root}",
            "-c",
            "core.fsmonitor=false",
            *args,
        ]
        # commondir のファイルより優先される。GIT_* は呼び出し側で消してある（environ.py）
        env = {**self.env, "GIT_COMMON_DIR": str(self.common_dir)}
        return run_git(argv, cwd=self.candidate.root, env=env)

    def head(self) -> str:
        return self._run("rev-parse", "HEAD").decode("utf-8").strip()

    def status_entries(self) -> list[tuple[str, str]]:
        """``git status`` の各行の（状態の 2 文字、パス）。パスは ``/`` 区切り。

        無視されたファイルも 1 つずつ並べる（``!!``）。``*`` だけの ``.gitignore`` を新しいディレクトリに置く、
        既定の excludes を書き換える、といった方法で、評価中に作ったファイルを隠せないようにするため。
        """
        index = self.candidate.git_dir / "index"
        try:
            if not stat.S_ISREG(index.lstat().st_mode):
                raise GitError("候補の index が通常ファイルではありません")
            with tempfile.TemporaryDirectory(prefix="dele-index-") as tmp:
                copied = Path(tmp) / "index"
                shutil.copyfile(index, copied)
                git = replace(self, env={**self.env, "GIT_INDEX_FILE": str(copied)})
                git._run("update-index", "-q", "--really-refresh")
                output = git._run(
                    "status", "--porcelain=v1", "-z", "--untracked-files=all", "--ignored=traditional", "--no-renames"
                )
        except OSError as error:
            raise GitError(f"候補の index を複製できません: {error}") from error
        return parse_porcelain_z(output)

    def tracked_digests(self) -> dict[str, str | None]:
        # stat が全く変わらない場合は refresh でも変更を見落とす。status とは独立に読む。
        paths = self._run("ls-files", "-z", "--cached").decode("utf-8", errors="surrogateescape")
        root = self.candidate.root
        result: dict[str, str | None] = {}
        for name in paths.split("\0"):
            if not name:
                continue
            path = root.joinpath(*name.split("/"))
            if not path.is_relative_to(root) or ".." in path.parts:
                raise GitError("追跡パスが作業ツリーの外です")
            result[name] = _worktree_digest(root, path)
        return result


def parse_porcelain_z(output: bytes) -> list[tuple[str, str]]:
    """``git status --porcelain=v1 -z --no-renames`` の出力を読む。UTF-8 として読めないバイトは ``surrogateescape`` で保つ。"""
    entries: list[tuple[str, str]] = []
    for record in output.split(b"\0"):
        if record == b"":
            continue
        if len(record) < 4 or record[2:3] != b" ":
            raise GitError(f"git status の出力の形が違います: {record!r}")
        entries.append((record[:2].decode("ascii"), record[3:].decode("utf-8", errors="surrogateescape")))
    return entries


def evaluator_state(evaluator: Evaluator, *, watched: Sequence[str], git: Sequence[str], env: Mapping[str, str]) -> tuple[str, list[str]]:
    """評価器のチェックアウトのコミットと、``watched``（``/`` 区切りの相対パス）の下の未コミットの変更。"""
    root = str(evaluator.root)
    commit = run_git([*git, "--no-optional-locks", "-C", root, "rev-parse", "HEAD"], cwd=evaluator.root, env=env).decode("utf-8").strip()
    output = run_git(
        [
            *git,
            "--no-optional-locks",
            "-C",
            root,
            "status",
            "--porcelain=v1",
            "-z",
            "--untracked-files=all",
            "--no-renames",
            "--",
            *watched,
        ],
        cwd=evaluator.root,
        env=env,
    )
    return commit, [path for _, path in parse_porcelain_z(output)]


class ChangeKind(StrEnum):
    """G8 の変更の分類。"""

    GENERATED = "generated"
    KNOWN_ISSUE = "known_issue"
    UNEXPECTED = "unexpected"


@dataclass(frozen=True)
class Snapshot:
    """作業ツリーのある時点の状態。

    - ``entries``: パス →（状態の 2 文字、中身の SHA-256。ファイルが無ければ None、読めなければ ``UNREADABLE``）
    - ``dot_git``: 候補の ``.git`` ファイルの中身（読めなければ None）
    - ``git_meta``: git のメタデータのファイル（``worktree/HEAD``、``common/config`` など）→ SHA-256
    """

    entries: Mapping[str, tuple[str, str | None]]
    dot_git: bytes | None
    git_meta: Mapping[str, str | None]
    tracked: Mapping[str, str | None] = field(default_factory=dict[str, str | None])


@dataclass(frozen=True)
class Change:
    path: str
    kind: ChangeKind
    before: str | None
    after: str | None


@dataclass(frozen=True)
class HygieneReport:
    changes: tuple[Change, ...]
    dot_git_changed: bool
    git_meta_changed: tuple[str, ...]

    @property
    def unexpected(self) -> tuple[Change, ...]:
        return tuple(change for change in self.changes if change.kind is ChangeKind.UNEXPECTED)

    @property
    def clean(self) -> bool:
        return not self.unexpected and not self.dot_git_changed and not self.git_meta_changed


def take_snapshot(git: CandidateGit) -> Snapshot:
    """候補の作業ツリーのスナップショットを取る。

    変更されたファイル・未追跡のファイル・無視されたファイルの中身のハッシュ、``.git`` ファイル、git のメタデータのハッシュ。
    """
    root = git.candidate.root
    entries: dict[str, tuple[str, str | None]] = {}
    for status, path in git.status_entries():
        entries[path] = (status, _worktree_digest(root, root.joinpath(*path.split("/"))))
    return Snapshot(
        entries=entries,
        dot_git=_read_or_none(root / ".git"),
        git_meta=git_metadata(git.candidate.git_dir, git.common_dir),
        tracked=git.tracked_digests(),
    )


def _worktree_digest(root: Path, path: Path) -> str | None:
    for part in path.relative_to(root).parts[:-1]:
        root /= part
        if root.is_symlink() or root.is_junction():
            return UNREADABLE
    return _file_digest(path)


def _collect_refs(common: Path, directory: Path, meta: dict[str, str | None]) -> None:
    name = f"common/{directory.relative_to(common).as_posix()}"
    try:
        if directory.is_symlink() or directory.is_junction():
            meta[name] = UNREADABLE
        elif directory.is_dir():
            for entry in directory.iterdir():
                _collect_refs(common, entry, meta)
        elif directory.exists():
            meta[name] = _file_digest(directory) or UNREADABLE
    except OSError:
        meta[name] = UNREADABLE


def git_metadata(git_dir: Path, common_dir: Path) -> dict[str, str | None]:
    """git のメタデータのファイルのハッシュ。``hooks/`` は中のファイルをすべて含める。"""
    meta: dict[str, str | None] = {}
    for name in _WORKTREE_META:
        meta[f"worktree/{name}"] = _file_digest(git_dir.joinpath(*name.split("/")))
    for name in _COMMON_META:
        meta[f"common/{name}"] = _file_digest(common_dir.joinpath(*name.split("/")))
    _collect_refs(common_dir, common_dir / "refs", meta)
    hooks = common_dir / "hooks"
    try:
        hook_files = sorted(entry.name for entry in hooks.iterdir())
    except OSError:
        hook_files = []
    for name in hook_files:
        meta[f"common/hooks/{name}"] = _file_digest(hooks / name)
    return meta


def compare(before: Snapshot, after: Snapshot, *, generated: Sequence[str], known_issues: Sequence[str]) -> HygieneReport:
    """前後のスナップショットを比べ、変わったパスを分類する。

    ``generated`` と ``known_issues`` に当たるパスでも、評価の後の状態が :func:`_known_after_state` でなければ ``unexpected``。
    """
    changes: list[Change] = []
    for path in sorted(set(before.entries) | set(after.entries) | set(before.tracked) | set(after.tracked)):
        old = before.entries.get(path)
        new = after.entries.get(path)
        content = after.tracked.get(path)
        if (old == new and (new is None or new[1] != UNREADABLE)
                and before.tracked.get(path) == content and content != UNREADABLE):
            # 読めないファイルは、前後で同じでも変更として扱う（中身を確かめられないため）
            continue
        kind = classify(path, generated=generated, known_issues=known_issues)
        if kind is not ChangeKind.UNEXPECTED and new is not None and not _known_after_state(new[0]):
            # 既知のパターンでも、追跡中のファイルの削除（` D`）や種類の変更（` T`）などは許さない
            kind = ChangeKind.UNEXPECTED
        changes.append(
            Change(path=path, kind=kind, before=None if old is None else old[0], after=None if new is None else new[0])
        )
    meta_names = sorted(set(before.git_meta) | set(after.git_meta))
    meta_changed = tuple(
        name
        for name in meta_names
        if before.git_meta.get(name) != after.git_meta.get(name) or after.git_meta.get(name) == UNREADABLE
    )
    return HygieneReport(changes=tuple(changes), dot_git_changed=before.dot_git != after.dot_git, git_meta_changed=meta_changed)


def _known_after_state(status: str) -> bool:
    """既知のパターンに当たるパスで、評価の後の状態として許すものか（``??``、``!!``、作業ツリーの側が ``M`` か空白）。"""
    return status in _KNOWN_WHOLE_STATES or status[1:2] in _KNOWN_WORKTREE_STATES


def classify(path: str, *, generated: Sequence[str], known_issues: Sequence[str]) -> ChangeKind:
    """``/`` 区切りのパスを、``baseline.toml`` のパターンで分類する（``**`` は任意の深さ）。"""
    posix = PurePosixPath(path)
    if any(posix.full_match(pattern) for pattern in generated):
        return ChangeKind.GENERATED
    if any(posix.full_match(pattern) for pattern in known_issues):
        return ChangeKind.KNOWN_ISSUE
    return ChangeKind.UNEXPECTED


def _file_digest(path: Path) -> str | None:
    """中身の SHA-256。ファイルでなければ（無い、ディレクトリ、リンク）None、読めなければ ``UNREADABLE``。"""
    if path.is_symlink() or not path.is_file():
        return None
    digest = hashlib.sha256()
    try:
        with path.open("rb") as file:
            while chunk := file.read(_HASH_CHUNK):
                digest.update(chunk)
    except OSError:
        return UNREADABLE
    return digest.hexdigest()


def _read_or_none(path: Path) -> bytes | None:
    try:
        return path.read_bytes()
    except OSError:
        return None
