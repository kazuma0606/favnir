"""Worker の差分を一時 index で検証し、同じバイト列だけを候補へ適用する。"""

import io
import re
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from dele.resources.process import command
from dele.evaluator.workspace import GitError
from dele.precheck.cargo import ManifestError
from dele.precheck.model import PrecheckError
from dele.precheck.tree import BaseEntry, find_changes, walk_worktree
from dele.state.model import FailReason
from dele.worker.dependencies import LOCK, MANIFEST, DependencyTask
from dele.worker.worktree import OwnedWorktree, checked_tree


class PatchRejected(Exception):
    """候補による不合格。I/O 障害などはここに含めない。"""

    def __init__(self, reason: FailReason, message: str):
        super().__init__(message)
        self.reason = reason


_HUNK = re.compile(rb"@@ -\d+(?:,(\d{1,10}))? \+\d+(?:,(\d{1,10}))? @@")
_META = (b"index ", b"old mode ", b"similarity index ", b"dissimilarity index ", b"rename from ", b"copy from ")
_CHANGE = (b"new file mode ", b"deleted file mode ", b"new mode ", b"rename to ", b"copy to ")


def _complete_diff(data: bytes) -> bool:
    """git apply が読み飛ばす前後の文章や、末尾で途切れた別の差分を認めない。

    hunk の中では行数で区切る。削除行・追加行の本文も --- や +++ で始まり得る。
    パス、ファイルの内容、適用可能性そのものは git で検査する。
    """
    lines = io.BytesIO(data)
    metadata = in_hunks = pending = False
    for line in lines:
        if line in (b"\n", b"\r\n") or (in_hunks and line.startswith(b"\\ ")):
            continue
        if line.startswith(b"diff --git "):
            if pending:
                return False
            metadata, in_hunks, pending = True, False, True
            continue
        if metadata and line.startswith(_META):
            continue
        if metadata and line.startswith(_CHANGE):
            pending = False  # 改名やモードだけの変更には hunk がない。
            continue
        if line.startswith(b"--- "):
            if not lines.readline().startswith(b"+++ "):
                return False
            metadata, in_hunks, pending = False, True, False
            line = lines.readline()
        match = _HUNK.match(line)
        if not in_hunks or not match:
            return False
        old, new = int(match[1] or b"1"), int(match[2] or b"1")
        while old or new:
            body = lines.readline()
            if body.startswith(b"\\ "):
                continue
            if body[:1] not in (b"+", b"-", b" ", b"\n"):
                return False
            old -= int(not body.startswith(b"+"))
            new -= int(not body.startswith(b"-"))
            if old < 0 or new < 0:
                return False
    return not pending


def _input_error(status: int, stderr: bytes) -> bool:
    # Git は壊れた diff でも 128 を返す。LC_ALL=C の入力に関する診断だけを不合格に数える。
    if status not in (1, 128) or b"fatal:" in stderr:
        return False
    message = stderr.lower()
    return any(part in message for part in (
        b"corrupt patch", b"no valid patches", b"unrecognized input", b"invalid path", b"patch failed:",
        b"patch does not apply", b"patch fragment", b"git diff header", b"git-diff header", b"bad git-diff",
        b"does not exist in index", b"already exists in index", b"does not match index", b"invalid mode",
        b"does not match old mode", b"does not match new mode",
        b"beyond a symbolic link", b"lacks filename", b"invalid start of line", b"invalid file mode",
        b"invalid filename", b"patch with only garbage", b"unrecognized binary patch", b"without full index line",
    ))


def _git(
    tree: OwnedWorktree, *args: str, data: bytes | None = None, index: Path | None = None,
) -> bytes:
    repo, candidate = tree.repo, tree.candidate
    env = {**repo.env, "GIT_COMMON_DIR": str(repo.common_dir)}
    if index is not None:
        env["GIT_INDEX_FILE"] = str(index)
    try:
        result = command(
            [*repo.git, "--no-optional-locks", f"--git-dir={candidate.git_dir}", f"--work-tree={candidate.root}",
             "-c", "apply.ignoreWhitespace=false", *args],
            cwd=candidate.root, env=env, data=data, timeout=300,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        raise GitError(f"git {args[0]} を実行できません") from error
    if result.returncode:
        # ファイルとディレクトリの衝突は --check を通り、仮の index への追加時に初めて分かる。
        conflict = b"appears as both a file and as a directory" in result.stderr
        if index is not None and args[0] == "apply" and (
            ("--check" in args and _input_error(result.returncode, result.stderr)) or conflict
        ):
            raise PatchRejected(FailReason.PATCH_FAILED, "パッチの書式または基準に対する差分が不正です")
        detail = result.stderr[:1000].decode("utf-8", errors="replace").strip()
        raise GitError(f"git {args[0]} が終了コード {result.returncode} で失敗しました: {detail}")
    return result.stdout


def _oid(data: bytes) -> str:
    if not re.fullmatch(rb"[0-9a-f]{40}\n", data):
        raise GitError("git の出力が tree の ID ではありません")
    return data.rstrip().decode("ascii")


def _preview(tree: OwnedWorktree, patch: bytes) -> tuple[str, dict[str, BaseEntry]]:
    with TemporaryDirectory(dir=tree.candidate.root.parent) as tmp:
        index = Path(tmp) / "index"
        _git(tree, "read-tree", tree.base, index=index)
        _git(tree, "apply", "--check", "--cached", "--whitespace=nowarn", "-", data=patch, index=index)
        if not _complete_diff(patch):
            raise PatchRejected(FailReason.PATCH_FAILED, "差分の外の文章または未完の差分があります")
        _git(tree, "apply", "--cached", "--whitespace=nowarn", "-", data=patch, index=index)
        oid = _oid(_git(tree, "write-tree", index=index))
    try:
        return oid, checked_tree(tree.repo, oid)
    except PrecheckError as error:
        raise PatchRejected(FailReason.PATCH_FAILED, "パッチに扱えないファイルまたはパスがあります") from error


def _verify(tree: OwnedWorktree, oid: str, files: dict[str, BaseEntry]) -> None:
    tree.check()
    if _oid(_git(tree, "write-tree")) != oid:
        raise GitError("候補の index が期待した木と一致しません")
    root = tree.candidate.root
    actual = walk_worktree(root)
    if actual.irregular or find_changes(files, actual, root):
        raise GitError("作業ツリーのファイルが期待した木と一致しません")


def verify_applied(tree: OwnedWorktree, oid: str) -> None:
    """評価に渡す直前に、無視されたファイルも含めて適用時の木と照合する。"""
    _verify(tree, oid, checked_tree(tree.repo, oid))


def _controlled(path: str) -> bool:
    parts = path.casefold().split("/")
    return len(parts) >= 2 and parts[0] == "versions" and (
        parts[1] == "roadmap" or parts[-1] in {"spec.md", "plan.md", "tasks.md"}
    )


def _approved_blobs(
    tree: OwnedWorktree, before: dict[str, BaseEntry], files: dict[str, BaseEntry], task: DependencyTask,
) -> dict[str, bytes]:
    changes = {path for path in before.keys() | files.keys() if before.get(path) != files.get(path)}
    if changes != {MANIFEST, LOCK} or any(
        path not in files or files[path].mode != "100644" or files[path].size > 1024 * 1024 for path in changes
    ):
        raise PatchRejected(FailReason.PATCH_FAILED, "v110.1.0 では fav の Cargo.toml と Cargo.lock の内容だけを変更します")
    data = {path: tree.repo.blob(files[path].oid) for path in changes}
    try:
        task.check(data[MANIFEST], data[LOCK])
    except ManifestError as error:
        # TOML の診断には入力の一部が入る。イベントには固定した理由だけを残す。
        raise PatchRejected(FailReason.PATCH_FAILED, "指定した 3 件の依存の削除と lock の整理に一致しません") from error
    return data


def apply_patch(tree: OwnedWorktree, patch: bytes, *, task: DependencyTask | None = None) -> str:
    """成功時に返す木は基準とパッチだけから作る。後で評価が書き換えたファイルは含まない。"""
    tree.check()
    try:
        text = patch.decode("utf-8")
    except UnicodeDecodeError as error:
        raise PatchRejected(FailReason.PATCH_FAILED, "パッチが UTF-8 ではありません") from error
    if not text.strip():
        raise PatchRejected(FailReason.NO_CHANGE, "パッチが空です")
    if b"\0" in patch or re.search(rb"(?m)^GIT binary patch\r?$", patch):
        raise PatchRejected(FailReason.PATCH_FAILED, "バイナリパッチは扱えません")
    if not text.lstrip("\r\n").startswith(("diff --git ", "--- ")):
        raise PatchRejected(FailReason.PATCH_FAILED, "unified diff が必要です")

    expected, files = _preview(tree, patch)
    original = _oid(tree.repo.run("rev-parse", f"{tree.base}^{{tree}}"))
    if original == expected:
        raise PatchRejected(FailReason.NO_CHANGE, "基準と同じ木です")
    before = checked_tree(tree.repo, original)
    if any(_controlled(path) and before.get(path) != files.get(path) for path in before.keys() | files.keys()):
        raise PatchRejected(FailReason.PATCH_FAILED, "ロードマップと版の手順書は Worker が変更できません")
    approved = _approved_blobs(tree, before, files, task) if task is not None else None
    _verify(tree, original, before)
    if approved is None:
        for options in (("--check",), ()):
            _git(tree, "apply", *options, "--index", "--whitespace=nowarn", "-", data=patch)
    else:
        # Git が解釈した最終的な二つの blob のみを反映し、途中の rename などを実ファイルに作用させない。
        for path, data in approved.items():
            (tree.candidate.root / path).write_bytes(data)
        _git(tree, "read-tree", expected)
    _verify(tree, expected, files)
    return expected
