"""事前検査の全体（v0.3.0 の spec 決めること 5）。

候補の作業ツリーを基準のコミットと比べ、規則の表で「却下 / 人の判断ゲートへ / 通過」を決める。候補のコードは実行しない。
``baseline.toml`` は読まない（基準の誤りや見直しの時期で事前検査まで止まらないように）。結果は標準出力にだけ書き、ファイルは書かない。
"""

import os
import sys
import time
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from dele import __version__
from dele.errors import ConfigError
from dele.evaluator.environ import filtered_env, find_executable
from dele.evaluator.model import JsonObject
from dele.evaluator.run import check_launch_location, path_arg, tool_paths
from dele.evaluator.workspace import Candidate, CandidateGit, Evaluator, GitError, locate_evaluator, validate_candidate
from dele.paths import HomeGetter
from dele.precheck.cargo import MAX_FILE_BYTES, compare_manifests
from dele.precheck.model import SCHEMA, ChangeKind, Finding, PrecheckError, Verdict, finding, sort_findings, verdict_of
from dele.precheck.rules import path_findings
from dele.precheck.rust import RustTest, compare_tests, rust_tests
from dele.precheck.tree import BaseEntry, Change, RepoGit, base_tree, find_changes, walk_worktree

# 読む候補の側の .rs の合計の上限（決めること 3）
MAX_RUST_TOTAL_BYTES = 256 * 1024 * 1024
_MANIFEST_NAME = "cargo.toml"
_EXIT_CODES = {Verdict.PASS: 0, Verdict.REJECT: 1, Verdict.HUMAN: 4}
_VERDICT_TEXT = {Verdict.PASS: "通過", Verdict.REJECT: "却下", Verdict.HUMAN: "人の判断ゲートへ"}
_DECISION_TEXT = {"reject": "却下", "human": "人"}


@dataclass(frozen=True)
class PrecheckContext:
    """事前検査の文脈。評価の文脈と違って基準（``baseline.toml``）を持たない。"""

    evaluator: Evaluator
    git: tuple[str, ...]
    env: Mapping[str, str]
    cwd: Path
    home: HomeGetter


@dataclass(frozen=True)
class PrecheckOptions:
    """CLI から受け取る、未検証の指示。"""

    candidate: str
    base: str


@dataclass(frozen=True)
class PrecheckRequest:
    """検証済みの指示。``base`` はコミットの ID に解決したもの。"""

    candidate: Candidate
    base: str


@dataclass(frozen=True)
class PrecheckResult:
    verdict: Verdict
    base: str
    candidate_head: str
    changes: tuple[Change, ...]
    findings: tuple[Finding, ...]
    rust_files: int
    manifests: int
    seconds: float

    def counts(self) -> dict[str, int]:
        return {kind.value: sum(1 for change in self.changes if change.kind is kind) for kind in ChangeKind}

    def to_json(self) -> JsonObject:
        """結果の JSON（スキーマ ``dele.precheck/1``）。パスは候補のルートからの相対パスだけ。"""
        return {
            "schema": SCHEMA,
            "dele_version": __version__,
            "verdict": self.verdict.value,
            "base": self.base,
            "candidate_head": self.candidate_head,
            "counts": {key: value for key, value in self.counts().items()},
            "changes": [{"path": _encodable(change.path), "change": change.kind.value} for change in self.changes],
            "findings": [
                {"rule": item.rule, "decision": item.decision.value, "path": _encodable(item.path), "detail": _encodable(item.detail)}
                for item in self.findings
            ],
            "analyzed": {"rust_files": self.rust_files, "manifests": self.manifests},
            "seconds": self.seconds,
        }


def default_precheck_context() -> PrecheckContext:
    """実際の環境から事前検査の文脈を組み立てる（``baseline.toml`` は読まない）。"""
    evaluator = locate_evaluator()
    env = dict(os.environ)
    git = find_executable("git", env, platform=sys.platform)
    return PrecheckContext(
        evaluator=evaluator,
        git=("git",) if git is None else (str(git),),
        env=env,
        cwd=Path.cwd(),
        home=Path.home,
    )


def prepare_precheck(options: PrecheckOptions, context: PrecheckContext) -> PrecheckRequest:
    """指示を検証し、基準をコミットの ID に解決する。誤りは :class:`ConfigError`。"""
    base = options.base
    if not base or base.startswith("-") or any(char.isspace() or not char.isprintable() for char in base):
        raise ConfigError(f"--base には、- で始まらず、空白や制御文字を含まないリビジョンを指定してください: {base!r}")
    candidate_path = path_arg(options.candidate, what="--candidate", cwd=context.cwd, home=context.home)
    candidate = validate_candidate(candidate_path, context.evaluator)
    check_launch_location(context.cwd, tool_paths([context.git]), (("--candidate", candidate.root),))
    try:
        commit = _repo_git(context).resolve_commit(base)
    except GitError as error:
        raise ConfigError(f"--base をコミットに解決できません: {base}") from error
    return PrecheckRequest(candidate=candidate, base=commit)


def _repo_git(context: PrecheckContext) -> RepoGit:
    return RepoGit(git=context.git, common_dir=context.evaluator.common_dir, env=filtered_env(context.env)[0])


def run_precheck(request: PrecheckRequest, context: PrecheckContext) -> PrecheckResult:
    """事前検査を実行する。判定できなければ :class:`~dele.precheck.model.PrecheckError` か ``GitError``。"""
    started = time.monotonic()
    repo = _repo_git(context)
    candidate = request.candidate
    head = CandidateGit(git=context.git, candidate=candidate, common_dir=context.evaluator.common_dir, env=repo.env).head()
    base = base_tree(repo, request.base)
    worktree = walk_worktree(candidate.root)
    changes = find_changes(base, worktree, candidate.root)

    findings: list[Finding] = [finding("P7", path, _irregular_text(path)) for path in worktree.irregular]

    base_manifests = {path: repo.blob(entry.oid) for path, entry in base.items() if _is_manifest(path)}
    candidate_manifests = {
        path: _read(candidate.root, path, MAX_FILE_BYTES + 1) for path in worktree.files if _is_manifest(path)
    }
    manifests = compare_manifests(base_manifests, candidate_manifests)
    findings.extend(manifests.findings)

    for change in changes:
        findings.extend(path_findings(change.path, change.kind, manifests.build_scripts))

    rust_changes = [change for change in changes if change.path.casefold().endswith(".rs")]
    findings.extend(_rust_findings(rust_changes, base, worktree.files, candidate.root, repo))

    ordered = sort_findings(findings)
    return PrecheckResult(
        verdict=verdict_of(ordered),
        base=request.base,
        candidate_head=head,
        changes=tuple(changes),
        findings=tuple(ordered),
        rust_files=len(rust_changes),
        manifests=len(base_manifests.keys() | candidate_manifests.keys()),
        seconds=round(time.monotonic() - started, 2),
    )


def _is_manifest(path: str) -> bool:
    return path.rsplit("/", 1)[-1].casefold() == _MANIFEST_NAME


def _irregular_text(path: str) -> str:
    if path.rsplit("/", 1)[-1].casefold() == ".git":
        return "ルート以外の .git です"
    return "通常のファイルでないもの（リンク、再解析ポイント、Windows で予約された名前など）です"


def _rust_findings(
    changes: list[Change], base: Mapping[str, BaseEntry], sizes: Mapping[str, int], root: Path, repo: RepoGit
) -> list[Finding]:
    """変更された ``.rs`` のテストを比べる（T1、T2、H5）。候補の側が大きすぎれば H7 にし、比べ方は全体を飛ばす。

    名前で数えるので、一部のファイルを読まずに比べると数が狂う（読まなかったファイルのテストが消えたように見える）。
    """
    too_large: list[Finding] = []
    total = 0
    over_total = False
    for change in changes:
        size = sizes.get(change.path)
        if size is None:
            continue
        if size > MAX_FILE_BYTES:
            too_large.append(finding("H7", change.path, f"{_mib(MAX_FILE_BYTES)} MiB を超える .rs ファイルは読みません"))
            continue
        total += size
        if total > MAX_RUST_TOTAL_BYTES and not over_total:
            over_total = True  # 合計を超えたところのファイルに 1 件だけ
            too_large.append(finding("H7", change.path, f"変更された .rs の合計が {_mib(MAX_RUST_TOTAL_BYTES)} MiB を超えるので読みません"))
    if too_large:
        return too_large

    before: list[tuple[str, RustTest]] = []
    after: list[tuple[str, RustTest]] = []
    for change in changes:
        if change.path in base:
            before.extend((change.path, test) for test in rust_tests(_text(repo.blob(base[change.path].oid))))
        if change.path in sizes:
            after.extend((change.path, test) for test in rust_tests(_text(_read(root, change.path, sizes[change.path] + 1))))
    return compare_tests(before, after)


def _mib(size: int) -> int:
    return size // (1024 * 1024)


def _text(data: bytes) -> str:
    # rustc は UTF-8 のソースしか受け付けないので、読めないバイトは置き換える（そういう候補は G1 で落ちる）
    return data.decode("utf-8", errors="replace")


def _read(root: Path, path: str, limit: int) -> bytes:
    """候補のファイルを ``limit`` バイトまで読む（大きさを見てから読む間に大きくなっても、読む量を抑える）。"""
    try:
        with root.joinpath(*path.split("/")).open("rb") as stream:
            return stream.read(limit)
    except OSError as error:
        raise PrecheckError(f"作業ツリーのファイルを読めません（{path}）: {error.strerror or error}") from error


def exit_code_of(result: PrecheckResult) -> int:
    return _EXIT_CODES[result.verdict]


def format_precheck_summary(result: PrecheckResult) -> str:
    counts = result.counts()
    lines = [
        f"事前検査: {result.verdict.value}（{_VERDICT_TEXT[result.verdict]}）",
        f"基準: {result.base}",
        f"候補の HEAD: {result.candidate_head}",
        f"変更: 追加 {counts['added']}、変更 {counts['modified']}、削除 {counts['deleted']}",
        f"読んだもの: 変更された .rs {result.rust_files} 個、Cargo.toml {result.manifests} 個（{result.seconds:g} 秒）",
    ]
    if not result.findings:
        lines.append("見つけたもの: なし")
    else:
        lines.append(f"見つけたもの: {len(result.findings)} 件")
        lines.extend(
            f"  [{_DECISION_TEXT[item.decision.value]}] {item.rule} {_printable(item.path)}: {_printable(item.detail)}" for item in result.findings
        )
    return "\n".join(lines)


def _encodable(text: str) -> str:
    """UTF-8 で書けない文字（Windows のファイル名に入り得る、対になっていないサロゲート）を ``\\udXXX`` にする。"""
    return text.encode("utf-8", errors="backslashreplace").decode("utf-8")


def _printable(text: str) -> str:
    """要約に書くパスと内容の制御文字を ``\\xNN`` などにする（候補が付けたファイルの名前で端末を乱さない）。"""
    return "".join(char if char.isprintable() else char.encode("unicode_escape").decode("ascii") for char in _encodable(text))
