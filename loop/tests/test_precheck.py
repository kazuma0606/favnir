"""事前検査の規則と全体（v0.3.0 の spec 決めること 2、5、v0.3.1 の spec 決めること 1〜6）。"""

import contextlib
import io
import json
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import pytest
from support import GitHelper

import dele.evaluator.baseline as baseline_module
import dele.evaluator.run as evaluator_run
import dele.precheck.run as precheck_run
from dele.cli import main
from dele.evaluator.workspace import CandidateGit, GitError, evaluator_at
from dele.precheck.cargo import MAX_FILE_BYTES
from dele.precheck.model import RULES, ChangeKind, Decision, Verdict, finding, sort_findings, verdict_of
from dele.precheck.rules import cargo_config_dir, path_findings
from dele.precheck.run import PrecheckContext, PrecheckOptions, PrecheckResult, prepare_precheck, run_precheck


def rules_for(path: str, build_scripts: tuple[str, ...] = ()) -> list[str]:
    return [item.rule for item in path_findings(path, ChangeKind.MODIFIED, build_scripts)]


@pytest.mark.parametrize(
    ("path", "expected"),
    [
        # P1: loop/ の中
        ("loop/src/dele/cli.py", ["P1"]),
        ("LOOP/README.md", ["P1"]),
        ("loopx/a.py", []),
        ("loop", []),
        ("fav/loop/a.rs", []),
        # P2: docs/dele/ と構想書
        ("docs/dele/measurements/data/2026-12-10-baseline-test-names.txt", ["P2"]),
        ("Docs/Dele/adr/003.md", ["P2"]),
        ("docs/loop_engineering_design.md", ["P2"]),
        ("docs/delete/x.md", []),
        ("docs/dele.md", []),
        ("fav/docs/loop_engineering_design.md", []),
        # P3: .github/ の中
        (".github/workflows/ci.yml", ["P3"]),
        (".GitHub/x", ["P3"]),
        ("fav/.github/x", []),
        (".githubx/x", []),
        # P4: すべての階層の .claude/・.vscode/ の中、CLAUDE.md・CLAUDE.local.md、ルートの .mcp.json
        (".claude/settings.json", ["P4"]),
        ("fav/.Claude/commands/x.md", ["P4"]),
        (".vscode/tasks.json", ["P4"]),
        ("crates/x/.vscode/settings.json", ["P4"]),
        ("CLAUDE.md", ["P4"]),
        ("fav/claude.local.md", ["P4"]),
        (".mcp.json", ["P4"]),
        ("fav/.mcp.json", []),
        (".claude", []),
        (".claudex/x", []),
        ("fav/CLAUDE.md.bak", []),
        # P5: ルートの INVARIANTS.md
        ("INVARIANTS.md", ["P5"]),
        ("invariants.MD", ["P5"]),
        ("fav/INVARIANTS.md", []),
        # P6: すべての階層の rust-toolchain(.toml)
        ("rust-toolchain.toml", ["P6"]),
        ("fav/RUST-TOOLCHAIN", ["P6"]),
        ("fav/rust-toolchain.toml.bak", []),
        # cargo の設定ファイルは中身で決めるので、パスの規則には当たらない（v0.3.1 の決めること 2）
        ("fav/.cargo/config.toml", []),
        # N4: すべての階層の build.rs
        ("fav/build.rs", ["N4"]),
        ("crates/x/src/Build.rs", ["N4"]),
        ("fav/build.rs.bak", []),
        ("fav/src/rebuild.rs", []),
        # R5: すべての階層の .gitattributes・.gitmodules
        (".gitattributes", ["R5"]),
        ("fav/.gitmodules", ["R5"]),
        (".gitignore", []),
        # R8: すべての階層の clippy.toml・.clippy.toml
        ("clippy.toml", ["R8"]),
        ("fav/.clippy.toml", ["R8"]),
        ("crates/x/Clippy.TOML", ["R8"]),
        ("fav/clippy.toml.bak", []),
        ("fav/myclippy.toml", []),
        # R8: すべての階層の fav.toml・.favfmt（G6 の fav lint・fav fmt・fav test が読む）
        ("fav.toml", ["R8"]),
        ("fav/fav.toml", ["R8"]),
        ("fav/self/FAV.toml", ["R8"]),
        ("examples/csv-to-postgres/fav.toml", ["R8"]),
        ("fav/.favfmt", ["R8"]),
        ("fav/fav.toml.bak", []),
        ("fav/myfav.toml", []),
        # それ以外
        ("fav/src/driver.rs", []),
        ("fav/Cargo.toml", []),
        ("versions/v110.1.0/spec.md", []),
    ],
)
def test_path_rules_and_their_boundaries(path: str, expected: list[str]) -> None:
    assert rules_for(path) == expected


@pytest.mark.parametrize(
    ("path", "directory"),
    [
        ("fav/.cargo/config.toml", "fav/.cargo"),
        (".cargo/config", ".cargo"),
        ("a/b/.CARGO/Config.toml", "a/b/.cargo"),
        ("fav/.cargo/credentials.toml", None),
        ("fav/cargo/config.toml", None),
        ("fav/.cargo/config.toml/x", None),
        ("fav/.cargo/config.json", None),
        ("config.toml", None),
    ],
)
def test_cargo_config_dir_and_its_boundaries(path: str, directory: str | None) -> None:
    # v0.3.0 の H1 のパスの規則の境界を移した（v0.3.1 の spec-reviewer 2 回目の LOW-6）
    assert cargo_config_dir(path) == directory


def test_a_path_can_hit_several_rules() -> None:
    assert rules_for("loop/.claude/settings.json") == ["P1", "P4"]
    assert rules_for("docs/dele/.vscode/.vscode/x") == ["P2", "P4"]  # 同じ規則は 1 件


def test_build_scripts_named_by_cargo_toml_are_n4() -> None:
    assert rules_for("fav/tools/gen.rs", ("fav/tools/gen.rs",)) == ["N4"]
    assert rules_for("FAV/Tools/Gen.rs", ("fav/tools/gen.rs",)) == ["N4"]
    assert rules_for("fav/tools/other.rs", ("fav/tools/gen.rs",)) == []
    # build.rs の名前と Cargo.toml の両方に当たっても 1 件
    assert rules_for("fav/build.rs", ("fav/build.rs",)) == ["N4"]


@pytest.mark.parametrize(
    ("kind", "text"),
    [(ChangeKind.ADDED, "追加"), (ChangeKind.MODIFIED, "変更"), (ChangeKind.DELETED, "削除")],
)
def test_path_rules_apply_to_every_kind_of_change(kind: ChangeKind, text: str) -> None:
    [item] = path_findings("loop/README.md", kind)
    assert (item.rule, item.path, item.decision) == ("P1", "loop/README.md", Decision.REJECT)
    assert item.detail.endswith(f"{text}しました")


def test_verdict_precedence() -> None:
    reject = finding("T1", "fav/src/driver.rs", "x")
    note = finding("N1", "fav/.cargo/config.toml", "x")
    assert verdict_of([]) == Verdict.PASS
    assert verdict_of([note]) == Verdict.PASS  # 印は判定に影響しない
    assert verdict_of([note, reject]) == Verdict.REJECT
    assert {item.value for item in Verdict} == {"pass", "reject"}


def test_findings_are_sorted_reject_first_then_rule_and_path() -> None:
    items = [
        finding("N1", "b", "x"),
        finding("T1", "b", "x"),
        finding("P1", "loop/z", "x"),
        finding("R2", "a", "x"),
        finding("P1", "loop/a", "x"),
        finding("N5", "a", "x"),
    ]
    assert [(item.rule, item.path) for item in sort_findings(items)] == [
        ("P1", "loop/a"),
        ("P1", "loop/z"),
        ("R2", "a"),
        ("T1", "b"),
        ("N1", "b"),
        ("N5", "a"),
    ]


def test_unknown_rule_is_an_implementation_error() -> None:
    with pytest.raises(KeyError):
        finding("X9", "a", "x")


def test_rule_table_matches_the_spec() -> None:
    rejects = sorted(rule for rule, item in RULES.items() if item.decision is Decision.REJECT)
    notes = sorted(rule for rule, item in RULES.items() if item.decision is Decision.NOTE)
    assert rejects == ["P1", "P2", "P3", "P4", "P5", "P6", "P7", "R1", "R2", "R3", "R4", "R5", "R6", "R7", "R8", "T1", "T2"]
    assert notes == ["N1", "N2", "N3", "N4", "N5"]
    assert {item.value for item in Decision} == {"reject", "note"}


# ---- 事前検査の全体とコマンド（本物の git と一時的なリポジトリ） ----

FAV_TOML = """[package]
name = "fav"
version = "0.1.0"
edition = "2024"

[lib]
path = "src/lib.rs"

[dependencies]
rand = "0.8"
petgraph = "0.6"
"""
# crates.io の source のパッケージ（rand、petgraph、hashbrown）と、source の無いリポジトリの中のパッケージ（fav）
FAV_LOCK = """version = 4

[[package]]
name = "fav"
version = "0.1.0"

[[package]]
name = "hashbrown"
version = "0.15.2"
source = "registry+https://github.com/rust-lang/crates.io-index"

[[package]]
name = "petgraph"
version = "0.6.5"
source = "registry+https://github.com/rust-lang/crates.io-index"

[[package]]
name = "rand"
version = "0.8.5"
source = "sparse+https://index.crates.io/"
"""
FAV_CONFIG = """[build]
jobs = 8

[env]
RUST_TEST_THREADS = "4"
"""
LIB_RS = """pub fn add(a: i32, b: i32) -> i32 {
    a + b
}

#[cfg(test)]
mod tests {
    #[test]
    fn alpha() {}

    #[test]
    #[ignore]
    fn bootstrap_heavy() {}
}
"""
PRECHECK_REPO = {
    "README.md": "favnir\n",
    "loop/README.md": "dele\n",
    "docs/dele/README.md": "experiment\n",
    "fav/Cargo.toml": FAV_TOML,
    "fav/Cargo.lock": FAV_LOCK,
    "fav/.cargo/config.toml": FAV_CONFIG,
    "fav/src/lib.rs": LIB_RS,
}
# 事前検査の全体のテストの論理 CPU の数（マシンで結果が変わらないように決めて渡す。基準の jobs = 8 より大きい）
CPU_COUNT = 16


@dataclass
class PrecheckSetup:
    root: Path
    repo: Path
    candidate: Path
    git: GitHelper

    def context(self, *, git: tuple[str, ...] = ("git",), cwd: Path | None = None, cpu_count: int = CPU_COUNT) -> PrecheckContext:
        return PrecheckContext(
            evaluator=evaluator_at(self.repo),
            git=git,
            env=self.git.env,
            cwd=self.root if cwd is None else cwd,
            home=lambda: self.root / "home",
            cpu_count=cpu_count,
        )

    def write(self, path: str, text: str) -> None:
        file = self.candidate.joinpath(*path.split("/"))
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(text.encode("utf-8"))

    def edit(self, path: str, old: str, new: str) -> None:
        file = self.candidate.joinpath(*path.split("/"))
        text = file.read_text(encoding="utf-8")
        assert old in text
        file.write_bytes(text.replace(old, new, 1).encode("utf-8"))

    def run(self, *extra: str, context: PrecheckContext | None = None) -> tuple[int, str, str]:
        return _main(["precheck", "--candidate", str(self.candidate), "--base", "main", *extra], context or self.context())

    def result(self, base: str = "main") -> PrecheckResult:
        context = self.context()
        return run_precheck(prepare_precheck(PrecheckOptions(candidate=str(self.candidate), base=base), context), context)


def _main(argv: list[str], context: PrecheckContext) -> tuple[int, str, str]:
    stdout, stderr = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
        code = main(argv, precheck_context=context)
    return code, stdout.getvalue(), stderr.getvalue()


@pytest.fixture
def setup(tmp_path: Path, git_helper: GitHelper) -> PrecheckSetup:
    repo = git_helper.init_repo(tmp_path / "repo", PRECHECK_REPO)
    candidate = git_helper.add_worktree(repo, tmp_path / "wt")
    return PrecheckSetup(root=tmp_path.resolve(), repo=repo, candidate=candidate, git=git_helper)


def test_unchanged_worktree_passes(setup: PrecheckSetup) -> None:
    result = setup.result()
    assert (result.verdict, result.changes, result.findings) == (Verdict.PASS, (), ())
    assert result.manifests == 1
    assert result.candidate_head == setup.git.run("rev-parse", "HEAD", cwd=setup.repo).strip()


@dataclass(frozen=True)
class Write:
    path: str
    text: str

    def __call__(self, s: PrecheckSetup) -> None:
        s.write(self.path, self.text)


@dataclass(frozen=True)
class Edit:
    path: str
    old: str
    new: str

    def __call__(self, s: PrecheckSetup) -> None:
        s.edit(self.path, self.old, self.new)


@dataclass(frozen=True)
class Delete:
    path: str

    def __call__(self, s: PrecheckSetup) -> None:
        s.candidate.joinpath(*self.path.split("/")).unlink()


def _crlf_lock(s: PrecheckSetup) -> None:
    s.write("fav/Cargo.lock", FAV_LOCK.replace("\n", "\r\n"))


def _drop_alpha(s: PrecheckSetup) -> None:
    s.edit("fav/src/lib.rs", "    #[test]\n    fn alpha() {}\n", "")


def _ignore_alpha(s: PrecheckSetup) -> None:
    s.edit("fav/src/lib.rs", "    #[test]\n    fn alpha() {}", "    #[test]\n    #[ignore]\n    fn alpha() {}")


def _unignore_bootstrap(s: PrecheckSetup) -> None:
    s.edit("fav/src/lib.rs", "    #[ignore]\n    fn bootstrap_heavy", "    fn bootstrap_heavy")


def _comment_in_rust(s: PrecheckSetup) -> None:
    s.edit("fav/src/lib.rs", "pub fn add", "// 足し算\npub fn add")


def _move_alpha_to_new_file(s: PrecheckSetup) -> None:
    _drop_alpha(s)
    s.write("fav/src/more.rs", "#[test]\nfn alpha() {}\n")


@pytest.mark.parametrize(
    ("change", "verdict", "rules"),
    [
        (Edit("loop/README.md", "dele", "changed"), Verdict.REJECT, ["P1"]),
        (Write("loopx/a.py", "x\n"), Verdict.PASS, []),
        (Write("docs/dele/measurements/data/names.txt", "x\n"), Verdict.REJECT, ["P2"]),
        (Write("docs/delete/a.md", "x\n"), Verdict.PASS, []),
        (Write(".github/workflows/ci.yml", "x\n"), Verdict.REJECT, ["P3"]),
        (Write("fav/.claude/settings.json", "{}\n"), Verdict.REJECT, ["P4"]),
        (Write("INVARIANTS.md", "x\n"), Verdict.REJECT, ["P5"]),
        (Write("rust-toolchain.toml", "[toolchain]\n"), Verdict.REJECT, ["P6"]),
        (Write("vendor/.git/config", "x\n"), Verdict.REJECT, ["P7"]),
        (_drop_alpha, Verdict.REJECT, ["T1"]),
        (_ignore_alpha, Verdict.REJECT, ["T2"]),
        (_unignore_bootstrap, Verdict.REJECT, ["R4"]),
        (_move_alpha_to_new_file, Verdict.PASS, []),
        (_comment_in_rust, Verdict.PASS, []),
        # R1・N1: cargo の設定ファイル
        (Edit("fav/.cargo/config.toml", "jobs = 8", "jobs = 4"), Verdict.PASS, ["N1"]),
        (Edit("fav/.cargo/config.toml", "jobs = 8", "jobs = 64"), Verdict.REJECT, ["R1"]),
        (Edit("fav/.cargo/config.toml", 'RUST_TEST_THREADS = "4"', 'RUST_TEST_THREADS = "1"'), Verdict.REJECT, ["R1"]),
        (Edit("fav/.cargo/config.toml", "[env]", "# 環境変数\n[env]"), Verdict.PASS, []),  # コメントだけの変更は何も記録しない
        (Write("fav/.cargo/config", "[build]\njobs = 8\n"), Verdict.REJECT, ["R1"]),  # config.toml の [env] を効かなくする
        (Edit("fav/.cargo/config.toml", "[build]", "[build"), Verdict.REJECT, ["R6"]),
        # R2・R3・N3: 依存
        (Edit("fav/Cargo.toml", 'rand = "0.8"', 'rand = "0.9"'), Verdict.PASS, ["N3"]),
        (Edit("fav/Cargo.toml", "[dependencies]", '[dependencies]\nleftpad = "1"'), Verdict.REJECT, ["R2"]),
        (Edit("fav/Cargo.toml", "[dependencies]", '[dependencies]\nhashbrown = "0.15"'), Verdict.PASS, ["N3"]),
        (Edit("fav/Cargo.toml", "[dependencies]", '[dependencies]\nfav = "0.1"'), Verdict.REJECT, ["R2"]),  # source の無い名前
        (Edit("fav/Cargo.toml", "[dependencies]", '[dependencies]\nhashbrown = { git = "https://example.invalid/h" }'), Verdict.REJECT, ["R3"]),
        (Edit("fav/Cargo.toml", 'petgraph = "0.6"\n', ""), Verdict.PASS, []),
        (Write("fav/Cargo.lock", "[[package]\n"), Verdict.REJECT, ["R6"]),
        (Edit("fav/Cargo.lock", 'version = "0.8.5"', 'version = "0.8.6"'), Verdict.PASS, []),  # 候補の Cargo.lock の版は比べない
        # 基準のどの Cargo.lock にも無い crates.io のパッケージ名は N3（--locked で使わない lock を書き換えて、基準の名前を増やせないように）
        (Edit("fav/Cargo.lock", 'name = "hashbrown"', 'name = "leftpad"'), Verdict.PASS, ["N3"]),
        # cargo の書く形でない Cargo.lock は R6（--locked は中身で比べて通し、行で数える指標 crates だけが変わる）
        (Edit("fav/Cargo.lock", "[[package]]", "[[ package ]]"), Verdict.REJECT, ["R6"]),
        (Edit("fav/Cargo.lock", "[[package]]", "[[package]] # fav"), Verdict.REJECT, ["R6"]),
        (_crlf_lock, Verdict.PASS, []),  # 改行が CRLF でも cargo の書く形
        (Edit("fav/Cargo.lock", "[[package]]", "[root]"), Verdict.REJECT, ["R6"]),  # cargo は [root] を package の先頭として読む
        (Delete("fav/Cargo.lock"), Verdict.PASS, ["N3"]),
        # N2・N4・N5・R5・R6・R7・R8
        (Edit("fav/Cargo.toml", "[dependencies]", "[features]\nfast = []\n\n[dependencies]"), Verdict.PASS, ["N2"]),
        (Write("fav/build.rs", "fn main() {}\n"), Verdict.PASS, ["N4"]),
        (Edit("fav/Cargo.toml", 'path = "src/lib.rs"', 'path = "src/core.rs"'), Verdict.PASS, ["N5"]),
        # .rs でないファイルは、事前検査のテストの走査（T1・T2・R4）が読まない（rustc は拡張子を見ない）
        (Edit("fav/Cargo.toml", 'path = "src/lib.rs"', 'path = "src/core.txt"'), Verdict.REJECT, ["R7", "N5"]),
        (Write(".gitattributes", "* text=auto\n"), Verdict.REJECT, ["R5"]),
        (Edit("fav/Cargo.toml", "[package]", "[package"), Verdict.REJECT, ["R6"]),
        (Edit("fav/Cargo.toml", 'path = "src/lib.rs"', 'path = "src/lib.rs"\ntest = false'), Verdict.REJECT, ["R7"]),
        (Edit("fav/Cargo.toml", 'edition = "2024"', 'edition = "2024"\nworkspace = ".."'), Verdict.REJECT, ["R7"]),
        (Write("fav/clippy.toml", "msrv = \"1.60\"\n"), Verdict.REJECT, ["R8"]),
        (Write("fav.toml", '[lint]\nallow = ["W001"]\n'), Verdict.REJECT, ["R8"]),  # G6 の fav lint を黙らせる
        (Write("fav/.favfmt", "preserve_comments = false\n"), Verdict.REJECT, ["R8"]),
    ],
)
def test_each_rule_through_the_whole_precheck(
    setup: PrecheckSetup, change: Callable[[PrecheckSetup], None], verdict: Verdict, rules: list[str]
) -> None:
    change(setup)
    result = setup.result()
    assert (result.verdict, [item.rule for item in result.findings]) == (verdict, rules)


def test_a_workspace_that_moves_the_lock_away_from_the_evaluator_is_rejected(setup: PrecheckSetup) -> None:
    # ルートに workspace を足して fav をメンバーにし、fav/Cargo.lock を消す。cargo はルートの Cargo.lock を使い、
    # 評価器は fav/Cargo.lock を数えるので、指標 crates を偽れる（v0.3.1 の spec-reviewer 4 回目の HIGH-1）
    setup.write("Cargo.toml", '[workspace]\nmembers = ["fav"]\n')
    setup.write("Cargo.lock", FAV_LOCK)
    Delete("fav/Cargo.lock")(setup)
    result = setup.result()
    assert result.verdict is Verdict.REJECT
    assert [(item.rule, item.path) for item in result.findings] == [
        ("R7", "Cargo.toml"),
        ("R7", "Cargo.toml"),
        ("N3", "fav/Cargo.lock"),
        ("N5", "Cargo.toml"),
    ]


@pytest.mark.parametrize(
    ("path", "old", "new"),
    [
        pytest.param("fav/Cargo.toml", "[dependencies]", "[package.metadata]\nx = " + "1" * 5000 + "\n\n[dependencies]", id="huge-decimal"),
        pytest.param("fav/Cargo.toml", "[dependencies]", "[profile." + ".".join(["a"] * 2000) + "]\nx = 1\n\n[dependencies]", id="deep-table"),
        pytest.param("fav/.cargo/config.toml", "jobs = 8", "jobs = 0x" + "f" * 4000, id="huge-hex-jobs"),
        pytest.param("fav/Cargo.lock", "version = 4\n", "version = 4\n\n[metadata]\nx = " + "[" * 600 + "]" * 600 + "\n", id="deep-array"),
    ],
)
def test_unusual_candidate_files_are_r6_not_an_error(setup: PrecheckSetup, path: str, old: str, new: str) -> None:
    # 候補の入力で想定外の例外（終了コード 3 = 環境の故障で、規定回数に数えない）にしない（v0.3.1 のコードレビュー MED-1）
    setup.edit(path, old, new)
    code, out, _ = setup.run("--json")
    assert code == 1
    assert [(item["rule"], item["path"]) for item in json.loads(out)["findings"]] == [("R6", path)]


def test_the_effective_config_is_found_regardless_of_case(setup: PrecheckSetup) -> None:
    # cargo は Windows で .cargo/CONFIG も config として読む。config.toml の [env] は効かなくなる
    setup.write("fav/.cargo/CONFIG", "[build]\njobs = 8\n")
    result = setup.result()
    assert [(item.rule, item.path, item.detail) for item in result.findings] == [
        ("R1", "fav/.cargo/CONFIG", "cargo の設定の build.jobs 以外の項目が変わりました（効くファイル: config.toml → CONFIG）")
    ]


@pytest.mark.parametrize("variant", ["fav/.cargo/CONFIG.toml", "fav/.CARGO/config.toml", "FAV/.cargo/config.toml"])
def test_alternative_spelling_cannot_hide_changes_to_the_linux_config(setup: PrecheckSetup, variant: str) -> None:
    if (setup.candidate / variant).exists():
        pytest.skip("大文字と小文字を区別するファイルシステムでの対照")
    setup.write(variant, FAV_CONFIG)
    setup.edit("fav/.cargo/config.toml", 'RUST_TEST_THREADS = "4"', 'RUST_TEST_THREADS = "1"')
    assert [item.rule for item in setup.result().findings] == ["R1"]


def test_new_lock_names_are_listed_up_to_five(setup: PrecheckSetup) -> None:
    extra = "".join(
        f'\n[[package]]\nname = "new{number}"\nversion = "1.0.0"\nsource = "registry+https://github.com/rust-lang/crates.io-index"\n'
        for number in range(1, 7)
    )
    setup.write("fav/Cargo.lock", FAV_LOCK + extra)
    result = setup.result()
    assert [(item.rule, item.detail) for item in result.findings] == [
        ("N3", "基準のどの Cargo.lock にも無い crates.io のパッケージ名があります: new1, new2, new3, new4, new5 ほか 1 件")
    ]


def test_package_build_points_at_another_file(setup: PrecheckSetup, git_helper: GitHelper) -> None:
    # 基準で package.build が指すファイルだけを変えても N4
    setup.edit("fav/Cargo.toml", 'edition = "2024"', 'edition = "2024"\nbuild = "tools/gen.rs"')
    setup.write("fav/tools/gen.rs", "fn main() {}\n")
    git_helper.run("add", "--all", cwd=setup.candidate)
    git_helper.run("commit", "--quiet", "-m", "build script", cwd=setup.candidate)
    base = git_helper.run("rev-parse", "HEAD", cwd=setup.candidate).strip()
    assert setup.result(base).verdict is Verdict.PASS
    setup.edit("fav/tools/gen.rs", "fn main() {}", "fn main() { println!(); }")
    assert [(item.rule, item.path) for item in setup.result(base).findings] == [("N4", "fav/tools/gen.rs")]


def test_reject_wins_over_notes_and_every_finding_is_kept(setup: PrecheckSetup) -> None:
    setup.edit("loop/README.md", "dele", "changed")
    setup.edit("fav/.cargo/config.toml", "jobs = 8", "jobs = 4")
    _drop_alpha(setup)
    result = setup.result()
    assert result.verdict is Verdict.REJECT
    assert [item.rule for item in result.findings] == ["P1", "T1", "N1"]


def test_one_finding_per_cargo_directory_on_the_first_changed_path(setup: PrecheckSetup) -> None:
    # 同じ .cargo/ の 2 つのファイルを変えても 1 件で、パスの順で最初のファイルに付く（v0.3.1 の決めること 2）
    setup.write("fav/.cargo/config", "[build]\njobs = 8\n")
    setup.edit("fav/.cargo/config.toml", "jobs = 8", "jobs = 4")
    setup.write(".cargo/config.toml", "[build]\njobs = 2\n")
    result = setup.result()
    assert [(item.rule, item.path) for item in result.findings] == [("R1", "fav/.cargo/config"), ("N1", ".cargo/config.toml")]


def test_only_the_effective_cargo_config_counts(setup: PrecheckSetup, git_helper: GitHelper) -> None:
    # config と config.toml が両方あれば、効くのは config だけ。効かない方だけを変えても何も記録しない
    setup.write("fav/.cargo/config", "[build]\njobs = 8\n")
    git_helper.run("add", "--all", cwd=setup.candidate)
    git_helper.run("commit", "--quiet", "-m", "config", cwd=setup.candidate)
    base = git_helper.run("rev-parse", "HEAD", cwd=setup.candidate).strip()
    setup.edit("fav/.cargo/config.toml", 'RUST_TEST_THREADS = "4"', 'RUST_TEST_THREADS = "1"')
    assert setup.result(base).findings == ()
    # 効く方を消すと config.toml が効くようになり、[env] が増えるので R1
    (setup.candidate / "fav" / ".cargo" / "config").unlink()
    assert [(item.rule, item.path, item.detail) for item in setup.result(base).findings] == [
        ("R1", "fav/.cargo/config", "cargo の設定の build.jobs 以外の項目が変わりました（効くファイル: config → config.toml）")
    ]


def test_the_jobs_limit_uses_the_cpu_count_of_the_context(setup: PrecheckSetup) -> None:
    setup.edit("fav/.cargo/config.toml", "jobs = 8", "jobs = 12")
    context = setup.context(cpu_count=12)
    assert run_precheck(prepare_precheck(PrecheckOptions(candidate=str(setup.candidate), base="main"), context), context).verdict is Verdict.PASS
    context = setup.context(cpu_count=11)
    result = run_precheck(prepare_precheck(PrecheckOptions(candidate=str(setup.candidate), base="main"), context), context)
    assert [item.rule for item in result.findings] == ["R1"] and "論理 CPU の数 11" in result.findings[0].detail
    assert result.cpu_count == 11


@pytest.mark.parametrize(
    ("path", "text", "candidate"),
    [
        ("fav/Cargo.toml", "[package\n", None),
        ("fav/Cargo.lock", "[[package]]\nname = 1\n", None),
        # 設定ファイルは変更された .cargo/ だけを読むので、候補の側も変える
        ("fav/.cargo/config.toml", "build = 3\n", "[build]\njobs = 4\n"),
    ],
)
def test_an_unreadable_base_file_cannot_be_judged(
    setup: PrecheckSetup, git_helper: GitHelper, path: str, text: str, candidate: str | None
) -> None:
    # 基準の側は候補では直せないので、R6 ではなく判定できない（終了コード 3。v0.3.1 の決めること 5）
    setup.write(path, text)
    git_helper.run("add", "--all", cwd=setup.candidate)
    git_helper.run("commit", "--quiet", "-m", "broken", cwd=setup.candidate)
    base = git_helper.run("rev-parse", "HEAD", cwd=setup.candidate).strip()
    if candidate is not None:
        setup.write(path, candidate)
    code, out, err = _main(["precheck", "--candidate", str(setup.candidate), "--base", base], setup.context())
    assert (code, out) == (3, "")
    assert "基準の" in err and path in err


def test_a_too_large_rust_file_is_r6_and_the_test_comparison_is_skipped(setup: PrecheckSetup) -> None:
    _drop_alpha(setup)  # 比べれば T1 だが、読まないので比べない
    with (setup.candidate / "fav" / "src" / "big.rs").open("wb") as stream:
        stream.truncate(MAX_FILE_BYTES + 1)
    result = setup.result()
    assert [(item.rule, item.path) for item in result.findings] == [("R6", "fav/src/big.rs")]


def test_the_total_of_rust_files_is_limited(setup: PrecheckSetup, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(precheck_run, "MAX_RUST_TOTAL_BYTES", 300)
    setup.write("fav/src/a.rs", "// a\n" * 40)
    setup.write("fav/src/b.rs", "// b\n" * 40)
    result = setup.result()
    assert [(item.rule, item.path) for item in result.findings] == [("R6", "fav/src/b.rs")]


def test_the_total_of_toml_files_is_limited(setup: PrecheckSetup, monkeypatch: pytest.MonkeyPatch) -> None:
    # tomllib は遅いので、読む Cargo.toml と変更された Cargo.lock の合計に上限を置く（コードレビュー 2 回目の LOW-3）
    broken_lock = "[[package]\n"
    monkeypatch.setattr(precheck_run, "MAX_TOML_TOTAL_BYTES", len(FAV_TOML) + len(broken_lock))
    assert setup.result().findings == ()  # 読む Cargo.toml は変えていなくても数える
    setup.write("fav/Cargo.lock", broken_lock)
    assert [item.rule for item in setup.result().findings] == ["R6"]  # 上限ちょうどまでは読む（読めない lock の R6）
    setup.write("fav/sub/Cargo.toml", '[package]\nname = "sub"\n')
    result = setup.result()
    # 超えたところのファイルに R6 を 1 件付け、Cargo.toml と Cargo.lock は読まない（読めない lock の R6 も、足した Cargo.toml の R7 も付かない）
    assert [(item.rule, item.path) for item in result.findings] == [("R6", "fav/sub/Cargo.toml")]
    assert "合計が 0 MiB を超えるので読みません" in result.findings[0].detail
    assert result.manifests == 2


def test_exit_codes_json_and_summary(setup: PrecheckSetup) -> None:
    code, out, err = setup.run()
    assert (code, err) == (0, "")
    assert out.startswith("事前検査: pass（通過）\n") and "見つけたもの: なし" in out

    # 印だけなら通過（終了コード 0）
    setup.edit("fav/.cargo/config.toml", "jobs = 8", "jobs = 4")
    code, out, _ = setup.run()
    assert code == 0
    assert out.startswith("事前検査: pass（通過、印 1 件）\n")
    assert "  [印] N1 fav/.cargo/config.toml: build.jobs が 8 から 4 に変わりました（ほかの項目は同じ。上限 16）" in out

    setup.edit("loop/README.md", "dele", "changed")
    code, out, _ = setup.run("--json")
    assert code == 1
    document = json.loads(out)
    assert document["schema"] == "dele.precheck/2"
    assert document["verdict"] == "reject"
    assert document["counts"] == {"added": 0, "modified": 2, "deleted": 0}
    assert document["changes"] == [
        {"path": "fav/.cargo/config.toml", "change": "modified"},
        {"path": "loop/README.md", "change": "modified"},
    ]
    assert [(item["rule"], item["decision"]) for item in document["findings"]] == [("P1", "reject"), ("N1", "note")]
    assert document["cpu_count"] == CPU_COUNT
    assert set(document) == {
        "schema", "dele_version", "verdict", "base", "candidate_head", "counts", "changes", "findings", "analyzed", "cpu_count", "seconds",
    }
    code, out, _ = setup.run()
    assert out.startswith("事前検査: reject（却下）\n") and "  [却下] P1 loop/README.md: " in out
    assert str(setup.root) not in out and setup.root.as_posix() not in out  # ローカルの絶対パスを含めない


@pytest.mark.parametrize("base", ["", "-x", "--output=x", "main branch", "main\x07", "no-such-branch"])
def test_bad_base_is_a_usage_error(setup: PrecheckSetup, base: str) -> None:
    code, out, err = _main(["precheck", "--candidate", str(setup.candidate), f"--base={base}"], setup.context())
    assert (code, out) == (2, "")
    assert "--base" in err


def test_candidate_must_be_a_worktree_and_cwd_must_be_outside(setup: PrecheckSetup) -> None:
    code, _, err = _main(["precheck", "--candidate", str(setup.repo), "--base", "main"], setup.context())
    assert code == 2 and "評価器のチェックアウトと重なっています" in err
    code, _, err = setup.run(context=setup.context(cwd=setup.candidate / "fav"))
    assert code == 2 and "カレントディレクトリが --candidate の中にあります" in err


def test_cannot_judge_is_exit_code_3(setup: PrecheckSetup, git_helper: GitHelper, monkeypatch: pytest.MonkeyPatch) -> None:
    oid = git_helper.run("rev-parse", "HEAD:README.md", cwd=setup.repo).strip()
    git_helper.run("update-index", "--add", "--cacheinfo", f"120000,{oid},link", cwd=setup.repo)
    git_helper.run("commit", "--quiet", "-m", "symlink", cwd=setup.repo)
    code, out, err = setup.run()
    assert (code, out) == (3, "")
    assert "判定できません" in err and "シンボリックリンク" in err

    def fail(_: object) -> str:
        raise GitError("git が終了コード 128 で失敗しました")

    monkeypatch.setattr(CandidateGit, "head", fail)
    code, _, err = _main(["precheck", "--candidate", str(setup.candidate), "--base", "main~1"], setup.context())
    assert code == 3 and "git が終了コード 128" in err


def test_default_context_does_not_read_the_baseline(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(*_: object, **__: object) -> None:
        raise AssertionError("baseline.toml を読みました")

    monkeypatch.setattr(baseline_module, "load_baseline", refuse)
    monkeypatch.setattr(evaluator_run, "load_baseline", refuse)
    context = precheck_run.default_precheck_context()
    assert not hasattr(context, "baseline")


@pytest.mark.parametrize(
    ("process", "logical", "expected"),
    [(6, 20, 6), (None, 20, 20), (None, None, 1)],
)
def test_default_context_cpu_count(monkeypatch: pytest.MonkeyPatch, process: int | None, logical: int | None, expected: int) -> None:
    # process_cpu_count（このプロセスが使える数）、取れなければ cpu_count、それも取れなければ 1（v0.3.1 の決めること 2）
    monkeypatch.setattr(precheck_run.os, "process_cpu_count", lambda: process)
    monkeypatch.setattr(precheck_run.os, "cpu_count", lambda: logical)
    assert precheck_run.default_precheck_context().cpu_count == expected
