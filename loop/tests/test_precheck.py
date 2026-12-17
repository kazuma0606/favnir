"""事前検査の規則と全体（v0.3.0 の spec 決めること 2、5）。"""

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
from dele.precheck.rules import path_findings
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
        # H1: すべての階層の .cargo/config(.toml)
        ("fav/.cargo/config.toml", ["H1"]),
        (".cargo/config", ["H1"]),
        ("a/b/.CARGO/Config.toml", ["H1"]),
        ("fav/.cargo/credentials.toml", []),
        ("fav/cargo/config.toml", []),
        ("fav/.cargo/config.toml/x", []),
        # H4: すべての階層の build.rs
        ("fav/build.rs", ["H4"]),
        ("crates/x/src/Build.rs", ["H4"]),
        ("fav/build.rs.bak", []),
        ("fav/src/rebuild.rs", []),
        # H6: すべての階層の .gitattributes・.gitmodules
        (".gitattributes", ["H6"]),
        ("fav/.gitmodules", ["H6"]),
        (".gitignore", []),
        # それ以外
        ("fav/src/driver.rs", []),
        ("fav/Cargo.toml", []),
        ("versions/v110.1.0/spec.md", []),
    ],
)
def test_path_rules_and_their_boundaries(path: str, expected: list[str]) -> None:
    assert rules_for(path) == expected


def test_a_path_can_hit_several_rules() -> None:
    assert rules_for("loop/.claude/settings.json") == ["P1", "P4"]
    assert rules_for("docs/dele/.vscode/.vscode/x") == ["P2", "P4"]  # 同じ規則は 1 件


def test_build_scripts_named_by_cargo_toml_are_h4() -> None:
    assert rules_for("fav/tools/gen.rs", ("fav/tools/gen.rs",)) == ["H4"]
    assert rules_for("FAV/Tools/Gen.rs", ("fav/tools/gen.rs",)) == ["H4"]
    assert rules_for("fav/tools/other.rs", ("fav/tools/gen.rs",)) == []
    # build.rs の名前と Cargo.toml の両方に当たっても 1 件
    assert rules_for("fav/build.rs", ("fav/build.rs",)) == ["H4"]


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
    human = finding("H1", "fav/.cargo/config.toml", "x")
    assert verdict_of([]) == Verdict.PASS
    assert verdict_of([human]) == Verdict.HUMAN
    assert verdict_of([human, reject]) == Verdict.REJECT


def test_findings_are_sorted_reject_first_then_rule_and_path() -> None:
    items = [
        finding("H1", "b", "x"),
        finding("T1", "b", "x"),
        finding("P1", "loop/z", "x"),
        finding("P1", "loop/a", "x"),
        finding("H8", "a", "x"),
    ]
    assert [(item.rule, item.path) for item in sort_findings(items)] == [
        ("P1", "loop/a"),
        ("P1", "loop/z"),
        ("T1", "b"),
        ("H1", "b"),
        ("H8", "a"),
    ]


def test_unknown_rule_is_an_implementation_error() -> None:
    with pytest.raises(KeyError):
        finding("X9", "a", "x")


def test_rule_table_matches_the_spec() -> None:
    rejects = sorted(rule for rule, item in RULES.items() if item.decision is Decision.REJECT)
    humans = sorted(rule for rule, item in RULES.items() if item.decision is Decision.HUMAN)
    assert rejects == ["P1", "P2", "P3", "P4", "P5", "P6", "P7", "T1", "T2"]
    assert humans == ["H1", "H2", "H3", "H4", "H5", "H6", "H7", "H8"]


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
    "fav/.cargo/config.toml": "[build]\njobs = 8\n",
    "fav/src/lib.rs": LIB_RS,
}


@dataclass
class PrecheckSetup:
    root: Path
    repo: Path
    candidate: Path
    git: GitHelper

    def context(self, *, git: tuple[str, ...] = ("git",), cwd: Path | None = None) -> PrecheckContext:
        return PrecheckContext(
            evaluator=evaluator_at(self.repo),
            git=git,
            env=self.git.env,
            cwd=self.root if cwd is None else cwd,
            home=lambda: self.root / "home",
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
        (_unignore_bootstrap, Verdict.HUMAN, ["H5"]),
        (_move_alpha_to_new_file, Verdict.PASS, []),
        (_comment_in_rust, Verdict.PASS, []),
        (Edit("fav/.cargo/config.toml", "jobs = 8", "jobs = 4"), Verdict.HUMAN, ["H1"]),
        (Edit("fav/Cargo.toml", "[dependencies]", "[features]\nfast = []\n\n[dependencies]"), Verdict.HUMAN, ["H2"]),
        (Edit("fav/Cargo.toml", 'rand = "0.8"', 'rand = "0.9"'), Verdict.HUMAN, ["H3"]),
        (Edit("fav/Cargo.toml", 'petgraph = "0.6"\n', ""), Verdict.PASS, []),
        (Write("fav/build.rs", "fn main() {}\n"), Verdict.HUMAN, ["H4"]),
        (Write(".gitattributes", "* text=auto\n"), Verdict.HUMAN, ["H6"]),
        (Edit("fav/Cargo.toml", "[package]", "[package"), Verdict.HUMAN, ["H7"]),
        (Edit("fav/Cargo.toml", 'path = "src/lib.rs"', 'path = "src/lib.rs"\ntest = false'), Verdict.HUMAN, ["H8"]),
    ],
)
def test_each_rule_through_the_whole_precheck(
    setup: PrecheckSetup, change: Callable[[PrecheckSetup], None], verdict: Verdict, rules: list[str]
) -> None:
    change(setup)
    result = setup.result()
    assert (result.verdict, [item.rule for item in result.findings]) == (verdict, rules)


def test_package_build_points_at_another_file(setup: PrecheckSetup, git_helper: GitHelper) -> None:
    # 基準で package.build が指すファイルだけを変えても H4
    setup.edit("fav/Cargo.toml", 'edition = "2024"', 'edition = "2024"\nbuild = "tools/gen.rs"')
    setup.write("fav/tools/gen.rs", "fn main() {}\n")
    git_helper.run("add", "--all", cwd=setup.candidate)
    git_helper.run("commit", "--quiet", "-m", "build script", cwd=setup.candidate)
    base = git_helper.run("rev-parse", "HEAD", cwd=setup.candidate).strip()
    assert setup.result(base).verdict is Verdict.PASS
    setup.edit("fav/tools/gen.rs", "fn main() {}", "fn main() { println!(); }")
    assert [(item.rule, item.path) for item in setup.result(base).findings] == [("H4", "fav/tools/gen.rs")]


def test_reject_wins_over_human_and_every_finding_is_kept(setup: PrecheckSetup) -> None:
    setup.edit("loop/README.md", "dele", "changed")
    setup.edit("fav/.cargo/config.toml", "jobs = 8", "jobs = 4")
    _drop_alpha(setup)
    result = setup.result()
    assert result.verdict is Verdict.REJECT
    assert [item.rule for item in result.findings] == ["P1", "T1", "H1"]


def test_a_too_large_rust_file_is_h7_and_the_test_comparison_is_skipped(setup: PrecheckSetup) -> None:
    _drop_alpha(setup)  # 比べれば T1 だが、読まないので比べない
    with (setup.candidate / "fav" / "src" / "big.rs").open("wb") as stream:
        stream.truncate(MAX_FILE_BYTES + 1)
    result = setup.result()
    assert [(item.rule, item.path) for item in result.findings] == [("H7", "fav/src/big.rs")]


def test_the_total_of_rust_files_is_limited(setup: PrecheckSetup, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(precheck_run, "MAX_RUST_TOTAL_BYTES", 300)
    setup.write("fav/src/a.rs", "// a\n" * 40)
    setup.write("fav/src/b.rs", "// b\n" * 40)
    result = setup.result()
    assert [(item.rule, item.path) for item in result.findings] == [("H7", "fav/src/b.rs")]


def test_exit_codes_json_and_summary(setup: PrecheckSetup) -> None:
    code, out, err = setup.run()
    assert (code, err) == (0, "")
    assert out.startswith("事前検査: pass（通過）\n") and "見つけたもの: なし" in out

    setup.edit("fav/.cargo/config.toml", "jobs = 8", "jobs = 4")
    code, out, _ = setup.run()
    assert code == 4
    assert "  [人] H1 fav/.cargo/config.toml: cargo の設定ファイルを変更しました" in out

    setup.edit("loop/README.md", "dele", "changed")
    code, out, _ = setup.run("--json")
    assert code == 1
    document = json.loads(out)
    assert document["schema"] == "dele.precheck/1"
    assert document["verdict"] == "reject"
    assert document["counts"] == {"added": 0, "modified": 2, "deleted": 0}
    assert document["changes"] == [
        {"path": "fav/.cargo/config.toml", "change": "modified"},
        {"path": "loop/README.md", "change": "modified"},
    ]
    assert [(item["rule"], item["decision"]) for item in document["findings"]] == [("P1", "reject"), ("H1", "human")]
    assert set(document) == {"schema", "dele_version", "verdict", "base", "candidate_head", "counts", "changes", "findings", "analyzed", "seconds"}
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
