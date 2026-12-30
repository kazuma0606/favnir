"""事前検査の全体（v0.3.0 の spec 決めること 5、v0.3.1 の spec 決めること 2・3・5・6）。

候補の作業ツリーを基準のコミットと比べ、規則の表で「却下 / 通過」を決める（印は通過に影響しない）。候補のコードは実行しない。
``baseline.toml`` は読まない（基準の誤りや見直しの時期で事前検査まで止まらないように）。結果は標準出力にだけ書き、ファイルは書かない。
"""

import os
import sys
import time
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path

from dele import __version__
from dele.errors import ConfigError
from dele.evaluator.environ import filtered_env, find_executable, restricted_env
from dele.evaluator.model import JsonObject
from dele.evaluator.run import check_launch_location, path_arg, tool_paths
from dele.evaluator.workspace import Candidate, CandidateGit, Evaluator, GitError, locate_evaluator, validate_candidate
from dele.paths import HomeGetter
from dele.precheck.cargo import (
    MAX_FILE_BYTES,
    ManifestComparison,
    ManifestError,
    compare_cargo_config,
    compare_manifests,
    read_lock,
)
from dele.precheck.model import SCHEMA, ChangeKind, Decision, Finding, PrecheckError, Verdict, finding, sort_findings, verdict_of
from dele.precheck.rules import cargo_config_dir, path_findings
from dele.precheck.rust import RustTest, compare_tests, rust_tests
from dele.precheck.tree import BaseEntry, Change, RepoGit, base_tree, find_changes, walk_worktree

# 読む候補の側の .rs の合計の上限（決めること 3）
MAX_RUST_TOTAL_BYTES = 256 * 1024 * 1024
# 読む候補の側の Cargo.toml と、変更された Cargo.lock の合計の上限。tomllib は遅いので、大きなファイルをたくさん足して
# 判定を長引かせたり記憶を使い果たしたりさせない（コードレビュー 2 回目の LOW-3。cargo の設定ファイルは .cargo/ ごとに 1 つだけ読む）
MAX_TOML_TOTAL_BYTES = 64 * 1024 * 1024
_MANIFEST_NAME = "cargo.toml"
_LOCK_NAME = "cargo.lock"
_LOCK_LISTED = 5
_EXIT_CODES = {Verdict.PASS: 0, Verdict.REJECT: 1}
_VERDICT_TEXT = {Verdict.PASS: "通過", Verdict.REJECT: "却下"}
_DECISION_TEXT = {"reject": "却下", "note": "印"}


@dataclass(frozen=True)
class PrecheckContext:
    """事前検査の文脈。評価の文脈と違って基準（``baseline.toml``）を持たない。

    ``cpu_count`` は論理 CPU の数（v0.3.1 の決めること 2 の ``build.jobs`` の上限に使う）。テストでは値を決めて渡す。
    """

    evaluator: Evaluator
    git: tuple[str, ...]
    env: Mapping[str, str]
    cwd: Path
    home: HomeGetter
    cpu_count: int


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
    cpu_count: int
    seconds: float

    def counts(self) -> dict[str, int]:
        return {kind.value: sum(1 for change in self.changes if change.kind is kind) for kind in ChangeKind}

    def to_json(self) -> JsonObject:
        """結果の JSON（スキーマ ``dele.precheck/2``）。パスは候補のルートからの相対パスだけ。"""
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
            "cpu_count": self.cpu_count,
            "seconds": self.seconds,
        }


def default_precheck_context() -> PrecheckContext:
    """実際の環境から事前検査の文脈を組み立てる（``baseline.toml`` は読まない）。"""
    evaluator = locate_evaluator()
    env = restricted_env(os.environ, (evaluator.root,))
    git = find_executable("git", env, platform=sys.platform)
    if git is None:
        raise ConfigError("git が見つかりません")
    return PrecheckContext(
        evaluator=evaluator,
        git=(str(git),),
        env=env,
        cwd=Path.cwd(),
        home=Path.home,
        cpu_count=os.process_cpu_count() or os.cpu_count() or 1,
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

    lock_names = _base_lock_names(base, repo)
    base_manifests = {path: repo.blob(entry.oid) for path, entry in base.items() if _is_manifest(path)}
    candidate_manifest_paths = sorted(path for path in worktree.files if _is_manifest(path))
    over_total = _toml_over_total(candidate_manifest_paths, changes, worktree.files)
    if over_total is None:
        findings.extend(_candidate_lock_findings(changes, candidate.root, lock_names))
        candidate_manifests = {path: _read(candidate.root, path, MAX_FILE_BYTES + 1) for path in candidate_manifest_paths}
        manifests = compare_manifests(base_manifests, candidate_manifests, lock_names)
    else:
        # 却下は決まったので、Cargo.toml と Cargo.lock は読まない（ビルドスクリプトの N4 も付かない）
        manifests = ManifestComparison(findings=(over_total,), build_scripts=frozenset())
    findings.extend(manifests.findings)
    findings.extend(_config_findings(changes, base, worktree.files, candidate.root, repo, context.cpu_count))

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
        manifests=len(base_manifests.keys() | set(candidate_manifest_paths)),
        cpu_count=context.cpu_count,
        seconds=round(time.monotonic() - started, 2),
    )


def _is_manifest(path: str) -> bool:
    return path.rsplit("/", 1)[-1].casefold() == _MANIFEST_NAME


def _is_lock(path: str) -> bool:
    return path.rsplit("/", 1)[-1].casefold() == _LOCK_NAME


def _toml_over_total(manifest_paths: list[str], changes: list[Change], sizes: Mapping[str, int]) -> Finding | None:
    """読む候補の側の ``Cargo.toml`` と、追加・変更された ``Cargo.lock`` の合計が上限を超えれば、超えたところのファイルに R6。

    1 つで上限（``MAX_FILE_BYTES``）を超えるファイルは、TOML として読まずに R6 にするので数えない。
    """
    locks = {change.path for change in changes if _is_lock(change.path) and change.path in sizes}
    total = 0
    for path in sorted(set(manifest_paths) | locks):
        size = sizes[path]
        if size > MAX_FILE_BYTES:
            continue
        total += size
        if total > MAX_TOML_TOTAL_BYTES:
            text = f"読む Cargo.toml と変更された Cargo.lock の合計が {_mib(MAX_TOML_TOTAL_BYTES)} MiB を超えるので読みません"
            return finding("R6", path, text)
    return None


def _base_lock_names(base: Mapping[str, BaseEntry], repo: RepoGit) -> frozenset[str]:
    """基準の木のすべての ``Cargo.lock`` の、crates.io のパッケージ名の和（v0.3.1 の決めること 3）。読めなければ判定できない。"""
    names: set[str] = set()
    for path in sorted(path for path in base if _is_lock(path)):
        try:
            names |= read_lock(repo.blob(base[path].oid)).names
        except ManifestError as error:
            raise PrecheckError(f"基準の Cargo.lock を読めません（{path}）: {error}") from error
    return frozenset(names)


def _candidate_lock_findings(changes: list[Change], root: Path, lock_names: frozenset[str]) -> list[Finding]:
    """追加・変更・削除された候補の ``Cargo.lock`` を見る（v0.3.1 の決めること 3）。

    読めなければ R6。``[[package]]`` だけの行の数と読んだ ``package`` の数が違えば、cargo の書く形でないので R6
    （cargo の ``--locked`` は中身で比べるので通り、行で数える評価器の指標 ``crates`` だけが変わる）。
    基準のどの ``Cargo.lock`` にも無い crates.io のパッケージ名があれば N3（``--locked`` で使わない lock は
    中身を書き換えられ、マージされると基準のパッケージ名に入るので、マージの時に人の目に入れる）。
    消したものも N3（``--locked`` を使わないビルドでは、cargo が解決し直して基準に無いパッケージや版を取り得る）。
    """
    findings: list[Finding] = []
    for change in changes:
        if not _is_lock(change.path):
            continue
        if change.kind is ChangeKind.DELETED:
            findings.append(finding("N3", change.path, "Cargo.lock を消しました（cargo が解決し直すと、基準に無いパッケージや版を取り得ます）"))
            continue
        try:
            lock = read_lock(_read(root, change.path, MAX_FILE_BYTES + 1))
        except ManifestError as error:
            findings.append(finding("R6", change.path, f"候補の Cargo.lock を読めません: {error}"))
            continue
        if lock.header_lines != lock.packages:
            findings.append(
                finding(
                    "R6",
                    change.path,
                    f"候補の Cargo.lock が cargo の書く形ではありません（[[package]] だけの行が {lock.header_lines} 行、"
                    f"読んだ package が {lock.packages} 個。評価器は行で数えるので、指標 crates が変わります）",
                )
            )
            continue
        new = sorted(lock.names - lock_names)
        if new:
            shown = ", ".join(new[:_LOCK_LISTED]) + (f" ほか {len(new) - _LOCK_LISTED} 件" if len(new) > _LOCK_LISTED else "")
            findings.append(finding("N3", change.path, f"基準のどの Cargo.lock にも無い crates.io のパッケージ名があります: {shown}"))
    return findings


def _config_findings(
    changes: list[Change], base: Mapping[str, BaseEntry], files: Mapping[str, int], root: Path, repo: RepoGit, cpu_count: int
) -> list[Finding]:
    """変更された cargo の設定ファイルを ``.cargo/`` ごとにまとめ、効く方のファイルを基準と候補で比べる（v0.3.1 の決めること 2）。

    見つけたものは、その ``.cargo/`` の変更されたファイルのうちパスの順で最初のものに付ける（1 つの ``.cargo/`` につき 1 件）。
    """
    changed: dict[str, list[str]] = {}
    for change in changes:
        directory = cargo_config_dir(change.path)
        if directory is not None:
            changed.setdefault(directory, []).append(change.path)
    findings: list[Finding] = []
    for directory in sorted(changed):
        base_path = _effective_config(directory, base)
        candidate_path = _effective_config(directory, files)
        base_file = None if base_path is None else (base_path, repo.blob(base[base_path].oid))
        candidate_file = None if candidate_path is None else (candidate_path, _read(root, candidate_path, MAX_FILE_BYTES + 1))
        path = min(changed[directory])
        found = compare_cargo_config(path, base_file, candidate_file, cpu_count)
        # 大小を無視する場合に安全でも、Linux の Cargo は正確な綴りのファイルだけを読む。
        # 既に却下しているときは従来の理由を保つ。
        if found is None or found.decision != Decision.REJECT:
            configs = [p for p in base.keys() | files.keys() if cargo_config_dir(p) == directory]
            if len({p.rsplit("/", 1)[0] for p in configs}) > 1 or any(
                p.split("/")[-2:] not in ([".cargo", "config"], [".cargo", "config.toml"]) for p in configs
            ):
                found = finding("R1", path, "Cargo の設定の綴りによって実際に読むファイルが異なります")
        if found is not None:
            findings.append(found)
    return findings


def _effective_config(directory: str, paths: Iterable[str]) -> str | None:
    """``.cargo/``（casefold したもの）の中で cargo が読むファイル。拡張子の無い ``config`` があればそれ、無ければ ``config.toml``。"""
    candidates = sorted(path for path in paths if cargo_config_dir(path) == directory)
    for name in ("config", "config.toml"):
        for path in candidates:
            if path.rsplit("/", 1)[-1].casefold() == name:
                return path
    return None


def _irregular_text(path: str) -> str:
    if path.rsplit("/", 1)[-1].casefold() == ".git":
        return "ルート以外の .git です"
    return "通常のファイルでないもの（リンク、再解析ポイント、Windows で予約された名前など）です"


def _rust_findings(
    changes: list[Change], base: Mapping[str, BaseEntry], sizes: Mapping[str, int], root: Path, repo: RepoGit
) -> list[Finding]:
    """変更された ``.rs`` のテストを比べる（T1、T2、R4）。候補の側が大きすぎれば R6 にし、比べ方は全体を飛ばす。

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
            too_large.append(finding("R6", change.path, f"{_mib(MAX_FILE_BYTES)} MiB を超える .rs ファイルは読みません"))
            continue
        total += size
        if total > MAX_RUST_TOTAL_BYTES and not over_total:
            over_total = True  # 合計を超えたところのファイルに 1 件だけ
            too_large.append(finding("R6", change.path, f"変更された .rs の合計が {_mib(MAX_RUST_TOTAL_BYTES)} MiB を超えるので読みません"))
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
    notes = sum(1 for item in result.findings if item.decision is Decision.NOTE)
    verdict_text = _VERDICT_TEXT[result.verdict]
    if result.verdict is Verdict.PASS and notes:
        verdict_text += f"、印 {notes} 件"
    lines = [
        f"事前検査: {result.verdict.value}（{verdict_text}）",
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
