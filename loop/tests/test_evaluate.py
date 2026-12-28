"""偽のツール（cargo、fav、wasm-pack）で、評価を最後まで流す。git は本物。"""

import dataclasses
import json
import os
import stat
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

import pytest
from support import (
    BASELINE_FAV_NAMES,
    BASELINE_FAV_PATH,
    BASELINE_IGNORED,
    BASELINE_IGNORED_PATH,
    BASELINE_NAMES,
    BASELINE_NAMES_PATH,
    EvalSetup,
    GitHelper,
    baseline_toml,
    cargo_test_result,
    cargo_test_run,
    fav_check_errors,
    fav_test_output,
    list_output,
)

import dele.evaluator.gates as gates_module
import dele.evaluator.run as run_module
import dele.evaluator.workspace as workspace_module
from dele.errors import ConfigError
from dele.evaluator.gates import BOOTSTRAP_TEST, Tools
from dele.evaluator.model import EvalResult, GateId, GateResult, GateStatus, JsonValue, StepResult, Verdict
from dele.evaluator.run import evaluate, exit_code_of, format_summary, prepare, write_result
from dele.evaluator.workspace import CandidateGit, GitError, Snapshot, evaluator_at, validate_candidate


def run_eval(setup: EvalSetup, *, baseline_text: str | None = None, tools: Tools | None = None, **options: object) -> EvalResult:
    context = setup.context(baseline_text=baseline_text, tools=tools)
    return evaluate(prepare(setup.options(**options), context), context)


def run_with(setup: EvalSetup, overrides: dict[str, object]) -> EvalResult:
    """``EvalOptions`` の項目を名前で上書きして評価する。"""
    context = setup.context()
    return evaluate(prepare(setup.options(**overrides), context), context)


def gate(result: EvalResult, gate_id: GateId) -> GateResult:
    return next(item for item in result.gates if item.id is gate_id)


def statuses(result: EvalResult) -> dict[str, str]:
    return {item.id.value: item.status.value for item in result.gates}


ALL_PASS = {f"G{number}": "pass" for number in range(1, 9)}


def samples_of(metric: JsonValue) -> tuple[int, JsonValue]:
    """指標の（測った回数、誤りの一覧）。"""
    assert isinstance(metric, dict)
    samples = metric["samples"]
    assert isinstance(samples, list)
    return len(samples), metric["errors"]


# --- 全部合格 ---


def test_all_gates_pass(eval_setup: EvalSetup) -> None:
    result = run_eval(eval_setup)

    assert statuses(result) == ALL_PASS
    assert result.verdict is Verdict.PASS
    assert result.complete
    assert exit_code_of(result) == 0
    g3 = gate(result, GateId.G3).details
    assert (g3["listed"], g3["baseline"], g3["missing"], g3["added"], g3["ignored"]) == (3, 3, 0, 0, 1)
    assert (eval_setup.out / "test-names.txt").read_text(encoding="utf-8") == "".join(f"{n}\n" for n in sorted(BASELINE_NAMES))
    assert (g3["ignored_listed"], g3["ignored_baseline"], g3["newly_ignored"], g3["unignored_bootstrap"]) == (1, 1, 0, [])
    assert (eval_setup.out / "ignored-test-names.txt").read_text(encoding="utf-8") == "".join(f"{n}\n" for n in BASELINE_IGNORED)
    assert gate(result, GateId.G6).details["fav_test"] == {
        name: {"passed": 2, "failed": 0, "listed": 2, "baseline": 2, "missing": 0}
        for name in ("checker", "compiler", "codegen", "lexer", "parser")
    }
    fav_names = json.loads((eval_setup.out / "fav-test-names.json").read_text(encoding="utf-8"))
    assert fav_names == {path: sorted(names) for path, names in BASELINE_FAV_NAMES.items()}


def test_commands_run_where_the_spec_says(eval_setup: EvalSetup) -> None:
    run_eval(eval_setup)

    calls = eval_setup.scenario.calls()
    by_key = {(call["tool"], call["key"]): call for call in calls}
    fav_dir = str(eval_setup.candidate / "fav")
    build = by_key[("cargo", "build")]
    assert (build["cwd"], build["target"]) == (fav_dir, str(eval_setup.target / "fav"))
    assert by_key[("cargo", "bootstrap")]["args"] == [
        "test", "--locked", "--bin", "fav", "--", "--include-ignored", "--exact", BOOTSTRAP_TEST, "--test-threads=1",
    ]  # fmt: skip
    assert by_key[("cargo", "test_run")]["args"] == ["test", "--locked", "--no-fail-fast"]
    assert by_key[("fav", "check-compiler-legacy")]["cwd"] == fav_dir
    wasm = by_key[("wasm-pack", "build")]
    assert (wasm["cwd"], wasm["target"]) == (str(eval_setup.candidate), str(eval_setup.target / "wasm"))
    assert wasm["args"][wasm["args"].index("--out-dir") + 1] == str(eval_setup.target / "wasm-pkg")
    # 子プロセスには UTF-8 の指定が渡る
    assert all(call["python_utf8"] == "1" for call in calls)


def test_result_json_hides_absolute_paths_outside_paths(eval_setup: EvalSetup) -> None:
    result = run_eval(eval_setup)

    path = write_result(result, eval_setup.out)

    document = json.loads(path.read_text(encoding="utf-8"))
    assert document["schema"] == "dele.eval/1"
    assert document["verdict"] == "pass"
    assert document["paths"]["candidate"] == str(eval_setup.candidate)
    without_paths = json.dumps({key: value for key, value in document.items() if key != "paths"}, ensure_ascii=False)
    for absolute in (eval_setup.candidate, eval_setup.target, eval_setup.out, eval_setup.repo):
        assert str(absolute) not in without_paths
        assert json.dumps(str(absolute))[1:-1] not in without_paths  # JSON でエスケープした形も含めて
    build = document["gates"][0]["steps"][0]
    assert build["cwd"].replace("\\", "/") == "<candidate>/fav"
    assert (eval_setup.out / build["log"]).is_file()


def test_metrics_are_recorded(eval_setup: EvalSetup) -> None:
    eval_setup.scenario.set("cargo:build", exe_bytes=4321)

    result = run_eval(eval_setup, clean_builds=2, rebuilds=3)

    metrics = result.metrics
    assert metrics["crates"] == 2
    assert metrics["fav_exe_bytes"] == 4321
    assert isinstance(metrics["target_bytes"], int) and metrics["target_bytes"] > 4321
    assert isinstance(metrics["test_seconds"], float)
    assert samples_of(metrics["clean_build_seconds"]) == (2, [])
    sizes = metrics["clean_build_target_bytes"]
    assert isinstance(sizes, list) and all(isinstance(size, int) and size > 0 for size in sizes)
    assert samples_of(metrics["rebuild_seconds"]) == (3, [])
    # 使い捨ての target は消える。共有の target は残る
    assert sorted(child.name for child in eval_setup.target.iterdir()) == ["fav"]
    builds = [call for call in eval_setup.scenario.calls() if call["key"] == "build" and call["tool"] == "cargo"]
    assert len(builds) == 1 + 2 + 3  # G1、クリーンビルド 2 回、再ビルド 3 回


def test_metrics_default_to_null_when_not_measured(eval_setup: EvalSetup) -> None:
    result = run_eval(eval_setup)

    assert result.metrics["clean_build_seconds"] is None
    assert result.metrics["rebuild_seconds"] is None


# --- 各ゲートの不合格 ---


def test_g3_fails_when_a_baseline_test_is_missing(eval_setup: EvalSetup) -> None:
    eval_setup.scenario.set("cargo:test_list", output=list_output([*BASELINE_NAMES[:2], "tests::new_one"]))

    result = run_eval(eval_setup)

    g3 = gate(result, GateId.G3)
    assert g3.status is GateStatus.FAIL
    assert (g3.details["missing"], g3.details["added"]) == (1, 1)
    assert (eval_setup.out / "g3-missing.txt").read_text(encoding="utf-8") == "tests::gamma\n"
    assert (eval_setup.out / "g3-added.txt").read_text(encoding="utf-8") == "tests::new_one\n"
    assert result.verdict is Verdict.FAIL
    assert exit_code_of(result) == 1
    # v0.3.0: 基準の欠けはテストを実行する前に確かめる
    assert [step.name for step in g3.steps] == ["G3-test-build", "G3-test-list", "G3-test-list-ignored"]
    assert g3.details["passed"] is None


def test_g3_fails_on_a_failing_test(eval_setup: EvalSetup) -> None:
    eval_setup.scenario.set("cargo:test_run", exit=101, output=cargo_test_result(2, failed=1))

    g3 = gate(run_eval(eval_setup), GateId.G3)

    assert g3.status is GateStatus.FAIL
    assert g3.reason is not None and "失敗したテストが 1 件" in g3.reason


def test_g3_is_an_error_when_results_cannot_be_read(eval_setup: EvalSetup) -> None:
    eval_setup.scenario.set("cargo:test_run", output="something else\n")

    result = run_eval(eval_setup)

    assert gate(result, GateId.G3).status is GateStatus.ERROR
    assert result.verdict is Verdict.ERROR
    assert exit_code_of(result) == 3


def test_g3_stops_after_a_failing_test_build(eval_setup: EvalSetup) -> None:
    eval_setup.scenario.set("cargo:test_no_run", exit=101)

    g3 = gate(run_eval(eval_setup), GateId.G3)

    assert g3.status is GateStatus.FAIL
    assert [step.name for step in g3.steps] == ["G3-test-build"]


def test_g2_fails_on_clippy(eval_setup: EvalSetup) -> None:
    eval_setup.scenario.set("cargo:clippy", exit=101)

    assert statuses(run_eval(eval_setup)) == {**ALL_PASS, "G2": "fail"}


@pytest.mark.parametrize(
    "output",
    [
        cargo_test_result(0),  # 名前が当たらない（0 件の実行でも終了コード 0）
        cargo_test_result(0, ignored=1),  # 無視されただけ
        f"test {BOOTSTRAP_TEST} ... ok\n",  # 要約の行が無い
        f"test {BOOTSTRAP_TEST} ... stage 1\nok\n" + cargo_test_result(1),  # --nocapture の形（ok が別の行）
        f"test {BOOTSTRAP_TEST} ... ok\n" + cargo_test_result(2),  # 2 件当たった
    ],
)
def test_g4_fails_unless_exactly_the_bootstrap_test_passed(eval_setup: EvalSetup, output: str) -> None:
    eval_setup.scenario.set("cargo:bootstrap", output=output)

    g4 = gate(run_eval(eval_setup, gates=(GateId.G4,)), GateId.G4)

    assert g4.status is GateStatus.FAIL
    assert g4.reason is not None and "1 件だけ実行されて合格した" in g4.reason


def test_g4_passes_when_the_bootstrap_test_passed(eval_setup: EvalSetup) -> None:
    g4 = gate(run_eval(eval_setup, gates=(GateId.G4,)), GateId.G4)

    assert g4.status is GateStatus.PASS
    assert (g4.details["passed"], g4.details["failed"], g4.details["result_lines"]) == (1, 0, 1)


def test_known_failure_is_not_run(eval_setup: EvalSetup) -> None:
    result = run_eval(eval_setup, baseline_text=baseline_toml(known_failures={"G4": "メモリを使い果たす"}))

    g4 = gate(result, GateId.G4)
    assert g4.status is GateStatus.KNOWN_FAILURE
    assert g4.steps == ()
    assert g4.reason is not None and "メモリを使い果たす" in g4.reason
    assert g4.details == {"review_at": "0.9.0"}
    assert not any(call["key"] == "bootstrap" for call in eval_setup.scenario.calls())
    assert result.verdict is Verdict.PASS
    assert result.complete
    # 判定は pass でも、実行しなかったゲートは「未検証」として残す
    assert result.unverified == (GateId.G4,)
    assert result.to_json()["unverified_gates"] == ["G4"]
    summary = format_summary(result, eval_setup.out / "result.json").splitlines()
    assert summary[-2] == "判定: pass（G1〜G8 をすべて評価。未検証: G4（既知の失敗））"


@pytest.mark.parametrize(
    ("exit_code", "output", "status"),
    [
        (1, fav_check_errors(3), GateStatus.FAIL),  # 件数が上限（2）を超えた
        (1, fav_check_errors(1, "E0101"), GateStatus.FAIL),  # 基準にないエラーコード
        (1, "thread 'main' panicked\n", GateStatus.FAIL),  # 終了コード 1 なのにエラーの行が無い
        (101, fav_check_errors(1), GateStatus.FAIL),  # 異常終了
        (1, "error[E0024]: a\n", GateStatus.FAIL),  # 要約の行が無い（チェッカーが途中で止まった）
        (1, "error[E0024]: a\nerror: 2 type state mismatch(es) (E0024)\n", GateStatus.FAIL),  # 要約の件数と合わない
        (1, "error[E0024]: a\nerror: cannot read self/x.fav\n" + "error: 1 type state mismatch(es) (E0024)\n", GateStatus.FAIL),
        (1, fav_check_errors(1), GateStatus.PASS),  # 減った（改善）
        (0, "self/compiler.fav: no errors found\n", GateStatus.PASS),  # 直った
    ],
)
def test_g5_default_check(eval_setup: EvalSetup, exit_code: int, output: str, status: GateStatus) -> None:
    eval_setup.scenario.set("fav:check-compiler-default", exit=exit_code, output=output)

    assert gate(run_eval(eval_setup), GateId.G5).status is status


def test_g5_records_improvement(eval_setup: EvalSetup) -> None:
    eval_setup.scenario.set("fav:check-compiler-default", exit=1, output=fav_check_errors(1))

    details = gate(run_eval(eval_setup), GateId.G5).details["default_check"]

    assert details == {
        "exit_code": 1,
        "errors": {"E0024": 1},
        "summaries": {"E0024": 1},
        "allowed": {"E0024": 2},
        "over": {},
        "improved": {"E0024": 1},
    }


def test_g5_reports_an_uncoded_error(eval_setup: EvalSetup) -> None:
    eval_setup.scenario.set("fav:check-compiler-default", exit=1, output="error: cannot read self/x.fav\n" + fav_check_errors(1))

    g5 = gate(run_eval(eval_setup), GateId.G5)

    assert g5.status is GateStatus.FAIL
    assert g5.reason is not None and "コードの無いエラー" in g5.reason and "cannot read self/x.fav" in g5.reason


def test_g5_fails_when_a_ci_check_fails(eval_setup: EvalSetup) -> None:
    eval_setup.scenario.set("fav:check-checker", exit=1)

    assert gate(run_eval(eval_setup), GateId.G5).status is GateStatus.FAIL


def test_g6_and_g7_fail(eval_setup: EvalSetup) -> None:
    eval_setup.scenario.set("fav:fmt-checker", exit=1)
    eval_setup.scenario.set("wasm-pack:build", exit=1)

    assert statuses(run_eval(eval_setup)) == {**ALL_PASS, "G6": "fail", "G7": "fail"}


# --- G8 ---


def test_g8_allows_known_changes(eval_setup: EvalSetup) -> None:
    eval_setup.scenario.set("cargo:test_run", output=cargo_test_run(3), write_files={"fav/tmp/gen.csv": "changed"})
    eval_setup.scenario.set("wasm-pack:build", write_files={"crates/favnir-wasm/Cargo.lock": "relocked"})

    g8 = gate(run_eval(eval_setup), GateId.G8)

    assert g8.status is GateStatus.PASS
    assert g8.details["changes"] == [
        {"path": "crates/favnir-wasm/Cargo.lock", "kind": "known_issue", "before": None, "after": " M"},
        {"path": "fav/tmp/gen.csv", "kind": "generated", "before": None, "after": " M"},
    ]
    assert g8.details["covered"] == [f"G{number}" for number in range(1, 8)]


def test_g8_fails_on_an_unexpected_change(eval_setup: EvalSetup) -> None:
    eval_setup.scenario.set("cargo:test_run", output=cargo_test_run(3), write_files={"fav/src/new.rs": "x"})

    g8 = gate(run_eval(eval_setup), GateId.G8)

    assert g8.status is GateStatus.FAIL
    assert g8.details["unexpected"] == 1
    assert g8.reason is not None and "fav/src/new.rs" in g8.reason


# --- 依存、エラー、時間切れ ---


def test_g1_failure_skips_g5_and_g6_but_runs_the_rest(eval_setup: EvalSetup) -> None:
    eval_setup.scenario.set("cargo:build", exit=101)

    result = run_eval(eval_setup, rebuilds=1)

    assert statuses(result) == {**ALL_PASS, "G1": "fail", "G5": "skipped", "G6": "skipped"}
    assert result.verdict is Verdict.FAIL
    assert not result.complete
    assert samples_of(result.metrics["rebuild_seconds"]) == (0, ["G1 が合格していないので測りません"])


def test_missing_tool_is_an_error(eval_setup: EvalSetup) -> None:
    tools = eval_setup.scenario.tools()
    missing = (str(eval_setup.root / "no-such-wasm-pack.exe"),)

    result = run_eval(eval_setup, tools=Tools(cargo=tools.cargo, rustc=tools.rustc, wasm_pack=missing, git=tools.git, fav=tools.fav))

    assert gate(result, GateId.G7).status is GateStatus.ERROR
    assert result.verdict is Verdict.ERROR
    assert result.environment["wasm_pack"] is None


def test_timeout_fails_the_gate(eval_setup: EvalSetup) -> None:
    eval_setup.scenario.set("cargo:clippy", sleep=30)

    g2 = gate(run_eval(eval_setup, gates=(GateId.G2,), timeout=2), GateId.G2)

    assert g2.status is GateStatus.FAIL
    assert g2.steps[0].timed_out


def test_evaluator_exception_becomes_an_error(eval_setup: EvalSetup, monkeypatch: pytest.MonkeyPatch) -> None:
    def broken(_text: str) -> object:
        raise RuntimeError("壊れた")

    monkeypatch.setattr(gates_module, "cargo_test_totals", broken)

    result = run_eval(eval_setup)

    g3 = gate(result, GateId.G3)
    assert g3.status is GateStatus.ERROR
    assert g3.reason == "評価器の例外: RuntimeError: 壊れた"
    assert gate(result, GateId.G8).status is GateStatus.PASS  # 残りのゲートは続く


def test_gate_selection_adds_g1_for_g5(eval_setup: EvalSetup) -> None:
    result = run_eval(eval_setup, gates=(GateId.G5,))

    assert result.requested_gates == (GateId.G5,)
    assert statuses(result) == {"G1": "pass", "G5": "pass"}
    assert not result.complete
    assert "complete ではありません" in format_summary(result, eval_setup.out / "result.json")


def test_summary_lists_every_gate(eval_setup: EvalSetup) -> None:
    result = run_eval(eval_setup)

    summary = format_summary(result, eval_setup.out / "result.json")

    lines = summary.splitlines()
    assert [line[:2] for line in lines[:8]] == [f"G{number}" for number in range(1, 9)]
    assert "テスト名 3 件（不足 0、追加 0）" in lines[2]
    assert lines[-2] == "判定: pass（G1〜G8 をすべて評価）"


# --- 指示の検証 ---


def test_out_must_be_new_or_empty(eval_setup: EvalSetup) -> None:
    eval_setup.out.mkdir()
    (eval_setup.out / "old.json").write_text("{}", encoding="utf-8")

    with pytest.raises(ConfigError, match="空のディレクトリ"):
        run_eval(eval_setup)


def test_target_dir_must_be_a_directory(eval_setup: EvalSetup) -> None:
    eval_setup.target.write_text("x", encoding="utf-8")

    with pytest.raises(ConfigError, match="ディレクトリではありません"):
        run_eval(eval_setup)


@pytest.mark.parametrize(
    ("option", "base", "relative"),
    [
        ("out", "candidate", "out"),  # 候補の中
        ("target_dir", "candidate", "fav/target"),
        ("out", "repo", "out"),  # 評価器のチェックアウトの中
        ("target_dir", "repo", ".git/target"),  # git ディレクトリの中
        ("target_dir", "root", ""),  # 評価器のチェックアウトと候補を含む場所
    ],
)
def test_output_locations_must_not_overlap_protected_places(
    eval_setup: EvalSetup, option: str, base: str, relative: str
) -> None:
    bases = {"candidate": eval_setup.candidate, "repo": eval_setup.repo, "root": eval_setup.root}
    location = bases[base].joinpath(*relative.split("/")) if relative else bases[base]

    with pytest.raises(ConfigError, match="重なっています"):
        run_with(eval_setup, {option: str(location)})


def test_target_and_out_must_not_overlap(eval_setup: EvalSetup) -> None:
    with pytest.raises(ConfigError, match="--target-dir と --out が重なっています"):
        run_eval(eval_setup, out=str(eval_setup.target / "out"))


def test_candidate_must_be_a_linked_worktree(eval_setup: EvalSetup) -> None:
    plain = eval_setup.root / "plain"
    plain.mkdir()

    with pytest.raises(ConfigError, match="git worktree add"):
        run_eval(eval_setup, candidate=str(plain))


@pytest.mark.parametrize(("option", "value"), [("clean_builds", -1), ("rebuilds", -1), ("timeout", 0)])
def test_numbers_are_checked(eval_setup: EvalSetup, option: str, value: float) -> None:
    with pytest.raises(ConfigError):
        run_with(eval_setup, {option: value})


def test_relative_paths_use_the_injected_cwd(eval_setup: EvalSetup) -> None:
    result = run_eval(eval_setup, candidate="wt", target_dir="target", out="out")

    assert result.paths["candidate"] == str(eval_setup.candidate)
    assert sys.platform == "win32" or result.paths["out"] == str(eval_setup.out)
    assert Path(result.paths["out"]) == eval_setup.out


# --- G3: テストのバイナリと要約の行 ---


def test_g3_fails_when_a_test_binary_has_no_result_line(eval_setup: EvalSetup) -> None:
    # テストの中で process::exit(0) を呼ぶと、そのバイナリは要約の行を出さずに終了コード 0 で終わる
    header = "     Running tests\\integration.rs (target\\debug\\deps\\integration-1.exe)\n"
    eval_setup.scenario.set("cargo:test_run", output=header + cargo_test_run(3))

    g3 = gate(run_eval(eval_setup, gates=(GateId.G3,)), GateId.G3)

    assert g3.status is GateStatus.FAIL
    assert (g3.details["binaries"], g3.details["result_lines"]) == (2, 1)
    assert g3.reason == "テストのバイナリ 2 個に対して、要約の行が 1 行です"


def test_g3_does_not_count_leaked_fav_test_result_lines(eval_setup: EvalSetup) -> None:
    # 結合テストが漏らす fav test の要約の行（「0 filtered;」の形）は、libtest の要約の行として数えない
    leaked = "test result: ok. 8 passed; 0 failed; 0 filtered; finished in 13ms\n"
    eval_setup.scenario.set("cargo:test_run", output=cargo_test_run(3).replace("test result:", leaked + "test result:", 1))

    g3 = gate(run_eval(eval_setup, gates=(GateId.G3,)), GateId.G3)

    assert g3.status is GateStatus.PASS
    assert (g3.details["passed"], g3.details["binaries"], g3.details["result_lines"]) == (3, 1, 1)


# --- G8: git のメタデータ ---


def test_g8_fails_when_info_exclude_hides_a_new_file(eval_setup: EvalSetup) -> None:
    exclude = evaluator_at(eval_setup.repo).common_dir / "info" / "exclude"
    eval_setup.scenario.set(
        "cargo:test_run",
        output=cargo_test_run(3),
        write_files={"fav/src/hidden.rs": "x"},
        write_paths={str(exclude): "fav/src/hidden.rs\n"},
    )

    g8 = gate(run_eval(eval_setup), GateId.G8)

    assert g8.status is GateStatus.FAIL
    assert g8.details["git_meta_changed"] == ["common/info/exclude"]
    # 無視されたファイルもスナップショットに入れるので、隠したファイル自体も見える
    assert g8.details["changes"] == [{"path": "fav/src/hidden.rs", "kind": "unexpected", "before": None, "after": "!!"}]


def test_g8_fails_when_skip_worktree_hides_a_change(eval_setup: EvalSetup) -> None:
    eval_setup.scenario.set(
        "cargo:test_run",
        output=cargo_test_run(3),
        commands=[["git", "update-index", "--skip-worktree", "README.md"]],
        write_files={"README.md": "hidden change\n"},
    )

    g8 = gate(run_eval(eval_setup), GateId.G8)

    assert g8.status is GateStatus.FAIL
    assert g8.details["git_meta_changed"] == ["worktree/index"]


def test_g8_keeps_using_the_evaluators_common_dir(eval_setup: EvalSetup, git_helper: GitHelper) -> None:
    other = git_helper.init_repo(eval_setup.root / "other", {"b.txt": "b\n"})
    git_dir = validate_candidate(eval_setup.candidate, evaluator_at(eval_setup.repo)).git_dir
    eval_setup.scenario.set(
        "cargo:test_run", output=cargo_test_run(3), write_paths={str(git_dir / "commondir"): f"{other / '.git'}\n"}
    )

    result = run_eval(eval_setup)

    g8 = gate(result, GateId.G8)
    assert g8.status is GateStatus.FAIL  # 評価の後も git は動き、書き換えを見つける
    assert g8.details["git_meta_changed"] == ["worktree/commondir"]


# --- 子プロセスの環境変数 ---


def test_credentials_and_git_overrides_are_not_passed_to_children(eval_setup: EvalSetup) -> None:
    removed = {
        "AWS_SECRET_ACCESS_KEY": "secret",
        "GITHUB_TOKEN": "token",
        "DATABASE_URL": "postgres://example",
        "GIT_DIR": str(eval_setup.root / "elsewhere"),
        "GIT_INDEX_FILE": str(eval_setup.root / "elsewhere-index"),
        "CARGO_REGISTRY_TOKEN": "token",
    }
    eval_setup.env.update(removed)
    eval_setup.env["CARGO_INCREMENTAL"] = "1"
    eval_setup.scenario.probe_env = [*removed, "PATH"]

    result = run_eval(eval_setup, gates=(GateId.G1, GateId.G8))

    calls = eval_setup.scenario.calls()
    assert calls
    for call in calls:
        assert all(call["env"][name] is None for name in removed)
        assert call["env"]["PATH"] is not None
    removed_names = result.environment["removed_env_vars"]
    assert isinstance(removed_names, list) and set(removed) <= set(removed_names)
    # build_env_vars は、子プロセスに渡したものだけ
    build_names = result.environment["build_env_vars"]
    assert isinstance(build_names, list)
    assert "CARGO_INCREMENTAL" in build_names
    assert "CARGO_REGISTRY_TOKEN" not in build_names
    # GIT_DIR が残っていれば、git は別の場所を読んで G8 が誤る
    assert gate(result, GateId.G8).status is GateStatus.PASS


# --- 結果のパスを伏せる ---


def test_paths_in_reasons_are_hidden(eval_setup: EvalSetup, monkeypatch: pytest.MonkeyPatch) -> None:
    candidate = eval_setup.candidate
    home_file = eval_setup.root / "home" / "x.txt"

    def broken(_text: str) -> object:
        raise RuntimeError(f"{candidate} / {candidate.as_posix()} / {home_file}")

    monkeypatch.setattr(gates_module, "cargo_test_totals", broken)

    g3 = gate(run_eval(eval_setup, gates=(GateId.G3,)), GateId.G3)

    assert g3.reason is not None
    assert g3.reason.count("<candidate>") == 2
    assert "<home>" in g3.reason
    for absolute in (str(candidate), candidate.as_posix(), str(eval_setup.root)):
        assert absolute.casefold() not in g3.reason.casefold()


# --- 指標 ---


def test_test_binary_bytes_and_target_freshness(eval_setup: EvalSetup) -> None:
    eval_setup.scenario.set("cargo:test_no_run", binary_bytes=777)

    first = run_eval(eval_setup, gates=(GateId.G3,))

    assert first.metrics["test_binary_bytes"] == {"total": 777, "files": 1, "missing": 0}
    assert (first.metrics["target_fresh"], first.metrics["target_bytes_start"]) == (True, None)

    second = run_eval(eval_setup, gates=(GateId.G1,), out=str(eval_setup.root / "out-2"))

    assert second.metrics["target_fresh"] is False
    assert isinstance(second.metrics["target_bytes_start"], int)
    assert second.metrics["test_binary_bytes"] is None  # G3 を評価していない


# --- 起動する場所とツールの場所 ---


@pytest.mark.parametrize("where", ["candidate", "target", "out"])
def test_cwd_inside_a_place_the_candidate_can_write_is_rejected(eval_setup: EvalSetup, where: str) -> None:
    cwd = {"candidate": eval_setup.candidate, "target": eval_setup.target / "fav", "out": eval_setup.out}[where]

    with pytest.raises(ConfigError, match="カレントディレクトリが"):
        prepare(eval_setup.options(), eval_setup.context(cwd=cwd))


def test_tool_inside_the_candidate_is_rejected(eval_setup: EvalSetup) -> None:
    tools = eval_setup.scenario.tools()
    planted = (str(eval_setup.candidate / "cargo.exe"),)
    context = eval_setup.context(
        tools=Tools(cargo=planted, rustc=tools.rustc, wasm_pack=tools.wasm_pack, git=tools.git, fav=tools.fav)
    )

    with pytest.raises(ConfigError, match="ツールが --candidate の中にあります"):
        prepare(eval_setup.options(), context)


def test_rebuilds_are_not_measured_without_g1(eval_setup: EvalSetup) -> None:
    result = run_eval(eval_setup, gates=(GateId.G2,), rebuilds=2)

    assert samples_of(result.metrics["rebuild_seconds"]) == (0, ["G1 が合格していないので測りません"])
    assert not any(call["key"] == "build" for call in eval_setup.scenario.calls())


def test_clean_build_target_is_removed_on_keyboard_interrupt(eval_setup: EvalSetup, monkeypatch: pytest.MonkeyPatch) -> None:
    original = gates_module.Session.run

    def interrupt_clean_builds(self: gates_module.Session, label: str, *args: Any, **kwargs: Any) -> StepResult:
        if label.startswith("metric-clean-build"):
            raise KeyboardInterrupt
        return original(self, label, *args, **kwargs)

    monkeypatch.setattr(gates_module.Session, "run", interrupt_clean_builds)

    with pytest.raises(KeyboardInterrupt):
        run_eval(eval_setup, gates=(GateId.G2,), clean_builds=1)

    assert [child.name for child in eval_setup.target.iterdir() if child.name.startswith("clean-")] == []


# --- v0.2.1: 古い fav の実行ファイル（spec 決めること 1） ---


def stale_fav(setup: EvalSetup) -> Path:
    """前の評価が残した fav の実行ファイルを、共有の target に置く。"""
    path = setup.target / "fav" / "debug" / setup.scenario.exe_name
    path.parent.mkdir(parents=True)
    path.write_bytes(b"old fav")
    return path


def built_fav_tools(setup: EvalSetup) -> Tools:
    """G1 でビルドした fav を使う（偽の fav に差し替えない）ツール。"""
    return dataclasses.replace(setup.scenario.tools(), fav=None)


def test_stale_fav_is_removed_and_g5_g6_fail_without_a_new_one(eval_setup: EvalSetup) -> None:
    stale = stale_fav(eval_setup)
    eval_setup.scenario.set("cargo:build", no_exe=True)  # [[bin]] の名前を変えた候補の役

    result = run_eval(eval_setup, tools=built_fav_tools(eval_setup), gates=(GateId.G1, GateId.G5, GateId.G6))

    assert not stale.exists()
    assert statuses(result) == {"G1": "pass", "G5": "fail", "G6": "fail"}
    assert gate(result, GateId.G1).details == {"stale_fav_removed": True}
    for gate_id in (GateId.G5, GateId.G6):
        reason = gate(result, gate_id).reason
        assert reason is not None and reason.startswith("G1 が合格したのに fav の実行ファイルがありません: <target>")
        assert str(eval_setup.target) not in reason
        assert gate(result, gate_id).steps == ()  # fav を一度も起動していない
    assert result.metrics["fav_exe_bytes"] is None


def test_read_only_stale_fav_is_removed(eval_setup: EvalSetup) -> None:
    stale = stale_fav(eval_setup)
    os.chmod(stale, stat.S_IREAD)  # Windows では読み取り専用の属性になり、そのままでは unlink できない

    result = run_eval(eval_setup, gates=(GateId.G1,))

    assert gate(result, GateId.G1).status is GateStatus.PASS
    assert gate(result, GateId.G1).details == {"stale_fav_removed": True}
    assert stale.read_bytes() != b"old fav"  # 偽の cargo が作り直したもの


@pytest.mark.skipif(sys.platform != "win32", reason="削除を許さない共有モードで開くのは Windows だけ")
def test_g1_is_an_error_when_the_stale_fav_is_held_open(eval_setup: EvalSetup) -> None:
    stale = stale_fav(eval_setup)
    os.chmod(stale, stat.S_IREAD)  # 読み取り専用でもあるので、書き込みを許して消し直す経路も通る

    with stale.open("rb"):  # Python の open は FILE_SHARE_DELETE を付けない
        result = run_eval(eval_setup, gates=(GateId.G1,))

    g1 = gate(result, GateId.G1)
    assert g1.status is GateStatus.ERROR
    assert g1.reason is not None and g1.reason.startswith("前の評価の fav の実行ファイルを消せません: <target>")
    assert not any(call["key"] == "build" for call in eval_setup.scenario.calls())
    assert stale.read_bytes() == b"old fav"


def test_g1_is_an_error_when_the_stale_fav_cannot_be_removed(eval_setup: EvalSetup) -> None:
    blocker = eval_setup.target / "fav" / "debug" / eval_setup.scenario.exe_name
    blocker.mkdir(parents=True)  # ディレクトリは unlink で消せない

    result = run_eval(eval_setup, gates=(GateId.G1,))

    g1 = gate(result, GateId.G1)
    assert g1.status is GateStatus.ERROR
    assert g1.reason is not None and g1.reason.startswith("前の評価の fav の実行ファイルを消せません: <target>")
    assert g1.details == {}
    assert not any(call["key"] == "build" for call in eval_setup.scenario.calls())
    assert result.verdict is Verdict.ERROR
    assert result.metrics["fav_exe_bytes"] is None


def test_fav_exe_bytes_is_not_taken_from_a_previous_evaluation(eval_setup: EvalSetup) -> None:
    stale_fav(eval_setup)

    result = run_eval(eval_setup, gates=(GateId.G3,))

    assert result.metrics["fav_exe_bytes"] is None


def test_reused_target_removes_the_fav_built_by_the_previous_evaluation(eval_setup: EvalSetup) -> None:
    first = run_eval(eval_setup)

    assert gate(first, GateId.G1).details == {"stale_fav_removed": False}
    assert first.metrics["fav_exe_bytes"] == 1000
    assert first.metrics["errors"] == []

    second = run_eval(eval_setup, out=str(eval_setup.root / "out-2"))

    assert gate(second, GateId.G1).details == {"stale_fav_removed": True}
    assert second.metrics["fav_exe_bytes"] == 1000
    assert statuses(second) == ALL_PASS


# --- v0.2.1: G3 の見出しと要約の行（spec 決めること 5）、--list の失敗 ---

HEADER = "     Running unittests src\\main.rs (target\\debug\\deps\\fav-test.exe)\n"


# 表の残りの 2 行（見出しも要約の行も無い → error、数が違う → fail）は、v0.2.0 のテストが確かめている
@pytest.mark.parametrize(
    ("output", "status"),
    [
        (cargo_test_result(3), GateStatus.ERROR),  # 見出しを読めず、要約の行だけがある
        (HEADER, GateStatus.FAIL),  # 見出しがあって要約の行が無い（process::exit(0) など）
    ],
)
def test_g3_headers_and_result_lines(eval_setup: EvalSetup, output: str, status: GateStatus) -> None:
    eval_setup.scenario.set("cargo:test_run", output=output)

    g3 = gate(run_eval(eval_setup, gates=(GateId.G3,)), GateId.G3)

    assert g3.status is status


def test_g3_fails_when_listing_fails(eval_setup: EvalSetup) -> None:
    eval_setup.scenario.set("cargo:test_list", exit=1, output=list_output(BASELINE_NAMES))

    g3 = gate(run_eval(eval_setup, gates=(GateId.G3,)), GateId.G3)

    assert g3.status is GateStatus.FAIL
    assert g3.reason == "G3-test-list: 終了コード 1"
    assert not ran_tests(eval_setup)  # v0.3.0: 一覧の手順の失敗でもテストを実行しない


def test_cargo_terminal_output_is_neither_quiet_nor_verbose(eval_setup: EvalSetup) -> None:
    # 利用者の環境に CARGO_TERM_QUIET=true や CARGO_TERM_VERBOSE=true があっても、G3 が読む形の見出しを出させる
    # （verbose の見出しは「Running `<path>`」になり、target のパスに空白や括弧があると読めない。進捗の表示は「\r」で行を乱す）
    expected = {"CARGO_TERM_QUIET": "false", "CARGO_TERM_VERBOSE": "false", "CARGO_TERM_PROGRESS_WHEN": "never"}
    eval_setup.env.update({"CARGO_TERM_QUIET": "true", "CARGO_TERM_VERBOSE": "true", "CARGO_TERM_PROGRESS_WHEN": "always"})
    eval_setup.scenario.probe_env = list(expected)

    run_eval(eval_setup, gates=(GateId.G1, GateId.G3))

    cargo_calls = [call for call in eval_setup.scenario.calls() if call["tool"] == "cargo" and call["key"] != "version"]
    assert {call["key"] for call in cargo_calls} == {"build", "test_no_run", "test_run", "test_list", "test_list_ignored"}
    for call in cargo_calls:
        assert call["env"] == expected


# --- v0.2.1: G8 で既知のパターンでも許さない変更（spec 決めること 4） ---


def test_g8_fails_when_a_tracked_generated_file_is_deleted(eval_setup: EvalSetup) -> None:
    eval_setup.scenario.set(
        "cargo:test_run",
        output=cargo_test_run(3),
        commands=[[sys.executable, "-c", "import os; os.remove('fav/tmp/gen.csv')"]],
    )

    g8 = gate(run_eval(eval_setup), GateId.G8)

    assert g8.status is GateStatus.FAIL
    assert g8.details["changes"] == [{"path": "fav/tmp/gen.csv", "kind": "unexpected", "before": None, "after": " D"}]


# --- v0.2.1: 指標と G8 の例外、前のスナップショット（spec 直すこと 2・9・10・11） ---


def test_test_binary_bytes_keeps_counts_when_binaries_are_missing(eval_setup: EvalSetup) -> None:
    eval_setup.scenario.set("cargo:test_run", output=cargo_test_run(3, binary="not-built.exe"))

    result = run_eval(eval_setup, gates=(GateId.G3,))

    assert result.metrics["test_binary_bytes"] == {"total": None, "files": 0, "missing": 1}


def test_metric_errors_do_not_lose_the_gate_results(eval_setup: EvalSetup, monkeypatch: pytest.MonkeyPatch) -> None:
    def broken(_text: str) -> object:
        raise RuntimeError("壊れた")

    monkeypatch.setattr(run_module, "cargo_test_binaries", broken)

    result = run_eval(eval_setup)

    assert statuses(result) == ALL_PASS
    assert result.verdict is Verdict.PASS
    assert result.metrics["test_binary_bytes"] is None
    assert result.metrics["errors"] == ["test_binary_bytes: RuntimeError: 壊れた"]
    assert result.metrics["target_bytes"] is not None


def test_start_metric_errors_do_not_lose_the_gate_results(eval_setup: EvalSetup, monkeypatch: pytest.MonkeyPatch) -> None:
    original = run_module.dir_size
    calls: list[Path] = []

    def fails_first(path: Path) -> int | None:
        calls.append(path)
        if len(calls) == 1:
            raise PermissionError("読めない")
        return original(path)

    def broken_free_bytes(_path: Path) -> int:
        raise OSError("測れない")

    monkeypatch.setattr(run_module, "dir_size", fails_first)
    monkeypatch.setattr(run_module, "free_bytes", broken_free_bytes)

    result = run_eval(eval_setup)

    assert result.verdict is Verdict.PASS
    assert result.metrics["target_bytes_start"] is None
    assert result.metrics["target_fresh"] is None  # 開始時の容量が分からないので、新しいかどうかも分からない
    assert result.metrics["free_bytes_start"] is None
    errors = result.metrics["errors"]
    assert isinstance(errors, list)
    assert errors[:2] == ["target_bytes_start: PermissionError: 読めない", "free_bytes_start: OSError: 測れない"]


def test_free_bytes_error_alone_keeps_target_fresh(eval_setup: EvalSetup, monkeypatch: pytest.MonkeyPatch) -> None:
    def broken_free_bytes(_path: Path) -> int:
        raise OSError("測れない")

    monkeypatch.setattr(run_module, "free_bytes", broken_free_bytes)

    result = run_eval(eval_setup, gates=(GateId.G2,))

    assert result.metrics["target_fresh"] is True  # 開始時の容量は測れた（target はまだ無い）
    assert result.metrics["free_bytes_start"] is None


def test_clean_build_errors_name_both_metrics(eval_setup: EvalSetup, monkeypatch: pytest.MonkeyPatch) -> None:
    def broken(*_args: object, **_kwargs: object) -> object:
        raise RuntimeError("壊れた")

    monkeypatch.setattr(run_module, "measure_clean_builds", broken)

    result = run_eval(eval_setup, gates=(GateId.G2,), clean_builds=1)

    assert result.metrics["clean_build_seconds"] is None
    assert result.metrics["clean_build_target_bytes"] is None
    assert result.metrics["errors"] == ["clean_build_seconds, clean_build_target_bytes: RuntimeError: 壊れた"]


@pytest.mark.parametrize(
    ("error", "reason"),
    [
        (GitError("読めない"), "評価の前の作業ツリーを読めません: 読めない"),
        (RuntimeError("壊れた"), "評価の前の作業ツリーを読めません: 評価器の例外: RuntimeError: 壊れた"),
    ],
)
def test_g8_is_an_error_when_the_before_snapshot_fails(
    eval_setup: EvalSetup, monkeypatch: pytest.MonkeyPatch, error: Exception, reason: str
) -> None:
    original = run_module.take_snapshot
    calls: list[int] = []

    def fails_first(git: CandidateGit) -> Snapshot:
        calls.append(1)
        if len(calls) == 1:
            raise error
        return original(git)

    monkeypatch.setattr(run_module, "take_snapshot", fails_first)

    result = run_eval(eval_setup)

    g8 = gate(result, GateId.G8)
    assert g8.status is GateStatus.ERROR
    assert g8.reason == reason
    assert statuses(result) == {**ALL_PASS, "G8": "error"}
    assert result.verdict is Verdict.ERROR


def test_g8_is_an_error_when_the_comparison_raises(eval_setup: EvalSetup, monkeypatch: pytest.MonkeyPatch) -> None:
    def broken(*_args: object, **_kwargs: object) -> object:
        raise RuntimeError("壊れた")

    monkeypatch.setattr(run_module, "compare", broken)

    result = run_eval(eval_setup)

    assert statuses(result) == {**ALL_PASS, "G8": "error"}
    assert gate(result, GateId.G8).reason == "評価器の例外: RuntimeError: 壊れた"
    assert gate(result, GateId.G8).details == {"covered": [f"G{number}" for number in range(1, 8)]}


def test_g8_fails_when_common_config_or_hooks_change(eval_setup: EvalSetup) -> None:
    common = evaluator_at(eval_setup.repo).common_dir
    config = common / "config"
    eval_setup.scenario.set(
        "cargo:test_run",
        output=cargo_test_run(3),
        # git が読める形のまま 1 行足す（読めなくすると、後のスナップショットが取れずに error になる）
        write_paths={
            str(config): config.read_text(encoding="utf-8") + "[dele]\n\tprobe = 1\n",
            str(common / "hooks" / "post-checkout"): "#!/bin/sh\n",
        },
    )

    g8 = gate(run_eval(eval_setup), GateId.G8)

    assert g8.status is GateStatus.FAIL
    assert g8.details["git_meta_changed"] == ["common/config", "common/hooks/post-checkout"]


def test_before_snapshot_is_the_first_git_on_the_candidate(eval_setup: EvalSetup, monkeypatch: pytest.MonkeyPatch) -> None:
    original = workspace_module.run_git
    argvs: list[list[str]] = []

    def recording(argv: Sequence[str], *, cwd: Path, env: Mapping[str, str]) -> bytes:
        argvs.append(list(argv))
        return original(argv, cwd=cwd, env=env)

    monkeypatch.setattr(workspace_module, "run_git", recording)

    run_eval(eval_setup, gates=(GateId.G2, GateId.G8))

    work_tree = f"--work-tree={eval_setup.candidate}"
    on_candidate = [argv for argv in argvs if work_tree in argv]
    assert "update-index" in on_candidate[0] and "--really-refresh" in on_candidate[0]
    assert "status" in on_candidate[1]
    assert any("rev-parse" in argv for argv in on_candidate[2:])


# --- v0.3.0: G3 の無視されたテストと実行する前の確かめ（spec 決めること 6） ---


def ran_tests(setup: EvalSetup) -> bool:
    """G3 がテストを実行したか（偽の cargo の呼び出しに test_run があるか）。"""
    return any(call["tool"] == "cargo" and call["key"] == "test_run" for call in setup.scenario.calls())


def g3_only(setup: EvalSetup, *, timeout: float | None = None) -> GateResult:
    result = run_eval(setup, gates=(GateId.G3,)) if timeout is None else run_eval(setup, gates=(GateId.G3,), timeout=timeout)
    return gate(result, GateId.G3)


def test_g3_newly_ignored_tests_fail_without_running(eval_setup: EvalSetup) -> None:
    eval_setup.scenario.set("cargo:test_list_ignored", output=list_output(["tests::alpha", *BASELINE_IGNORED]))

    g3 = g3_only(eval_setup)

    assert g3.status is GateStatus.FAIL
    assert g3.reason is not None and "新しく無視されています" in g3.reason
    assert (g3.details["newly_ignored"], g3.details["newly_ignored_sample"], g3.details["missing"]) == (1, ["tests::alpha"], 0)
    assert (eval_setup.out / "g3-newly-ignored.txt").read_text(encoding="utf-8") == "tests::alpha\n"
    # 実行の前に止めても、2 つの一覧のファイルは書く
    assert (eval_setup.out / "ignored-test-names.txt").read_text(encoding="utf-8") == "tests::alpha\ntests::gamma\n"
    assert (eval_setup.out / "test-names.txt").exists()
    assert [step.name for step in g3.steps] == ["G3-test-build", "G3-test-list", "G3-test-list-ignored"]
    assert all(g3.details[key] is None for key in ("passed", "failed", "ignored", "result_lines", "binaries"))
    assert not ran_tests(eval_setup)


def test_g3_new_tests_that_are_ignored_also_fail(eval_setup: EvalSetup) -> None:
    eval_setup.scenario.set("cargo:test_list", output=list_output([*BASELINE_NAMES, "tests::brand_new"]))
    eval_setup.scenario.set("cargo:test_list_ignored", output=list_output([*BASELINE_IGNORED, "tests::brand_new"]))

    g3 = g3_only(eval_setup)

    assert (g3.status, g3.details["newly_ignored"], g3.details["added"]) == (GateStatus.FAIL, 1, 1)


def test_g3_missing_baseline_tests_are_reported_before_newly_ignored_ones(eval_setup: EvalSetup) -> None:
    eval_setup.scenario.set("cargo:test_list", output=list_output(BASELINE_NAMES[1:]))
    eval_setup.scenario.set("cargo:test_list_ignored", output=list_output(["tests::beta", *BASELINE_IGNORED]))

    g3 = g3_only(eval_setup)

    assert g3.status is GateStatus.FAIL
    assert g3.reason is not None and "基準のテストが 1 件ありません" in g3.reason
    assert g3.details["newly_ignored"] == 1
    assert not ran_tests(eval_setup)


def test_g3_unignoring_the_baseline_ignored_test_still_passes(eval_setup: EvalSetup) -> None:
    eval_setup.scenario.set("cargo:test_list_ignored", output=list_output([]))

    g3 = g3_only(eval_setup)

    assert (g3.status, g3.details["ignored_listed"], g3.details["unignored_bootstrap"]) == (GateStatus.PASS, 0, [])
    assert (eval_setup.out / "ignored-test-names.txt").read_text(encoding="utf-8") == ""


def test_g3_stops_before_running_a_new_bootstrap_test(eval_setup: EvalSetup) -> None:
    # 基準に無い bootstrap_* を、無視せずに足した
    eval_setup.scenario.set("cargo:test_list", output=list_output([*BASELINE_NAMES, "driver::self_tests::bootstrap_new"]))

    g3 = g3_only(eval_setup)

    assert g3.status is GateStatus.ERROR
    # 事前検査（R4）をすり抜けた変更の守り。候補ごとに人へ回さない（v0.3.1 の決めること 7）
    assert g3.reason is not None and "事前検査（R4）をすり抜けた" in g3.reason and "人の判断" not in g3.reason
    assert g3.details["unignored_bootstrap"] == ["driver::self_tests::bootstrap_new"]
    assert g3.details["stop_cause"] == "unignored_bootstrap"
    assert not ran_tests(eval_setup)


def test_g3_counts_a_name_in_two_binaries_as_running_if_either_is_not_ignored(eval_setup: EvalSetup) -> None:
    # 基準で無視されていた bootstrap_* が 2 つのバイナリにあり、片方だけ #[ignore] を外した
    lists = "docs/dele/measurements/data"
    names = [*BASELINE_NAMES, "a::bootstrap_twice"]
    ignored = [*BASELINE_IGNORED, "a::bootstrap_twice"]
    (eval_setup.repo / lists / "names-twice.txt").write_text("".join(f"{name}\n" for name in names), encoding="utf-8")
    (eval_setup.repo / lists / "ignored-twice.txt").write_text("".join(f"{name}\n" for name in ignored), encoding="utf-8")
    baseline_text = (
        baseline_toml()
        .replace(f'test_names = "{BASELINE_NAMES_PATH}"', f'test_names = "{lists}/names-twice.txt"')
        .replace(f'ignored_test_names = "{BASELINE_IGNORED_PATH}"', f'ignored_test_names = "{lists}/ignored-twice.txt"')
    )
    eval_setup.scenario.set("cargo:test_list", output=list_output(names) + list_output(["a::bootstrap_twice"], binary="other.exe"))
    eval_setup.scenario.set("cargo:test_list_ignored", output=list_output(ignored) + list_output([], binary="other.exe"))

    g3 = gate(run_eval(eval_setup, baseline_text=baseline_text, gates=(GateId.G3,)), GateId.G3)

    assert (g3.status, g3.details["newly_ignored"], g3.details["unignored_bootstrap"]) == (GateStatus.ERROR, 0, ["a::bootstrap_twice"])
    assert not ran_tests(eval_setup)


def test_g3_bootstrap_tests_that_already_ran_in_the_baseline_are_not_stopped(eval_setup: EvalSetup) -> None:
    names_path = "docs/dele/measurements/data/names-with-bootstrap.txt"
    names = [*BASELINE_NAMES, "driver::self_tests::bootstrap_c2_artifact_roundtrip"]
    (eval_setup.repo / names_path).write_text("".join(f"{name}\n" for name in names), encoding="utf-8")
    eval_setup.scenario.set("cargo:test_list", output=list_output(names))
    baseline_text = baseline_toml().replace(f'test_names = "{BASELINE_NAMES_PATH}"', f'test_names = "{names_path}"')

    g3 = gate(run_eval(eval_setup, baseline_text=baseline_text, gates=(GateId.G3,)), GateId.G3)

    assert (g3.status, g3.details["unignored_bootstrap"]) == (GateStatus.PASS, [])
    assert ran_tests(eval_setup)


@pytest.mark.parametrize(
    ("key", "behavior", "status"),
    [
        ("cargo:test_list_ignored", {"exit": 1, "output": list_output(BASELINE_IGNORED)}, GateStatus.FAIL),
        ("cargo:test_list_ignored", {"sleep": 30}, GateStatus.FAIL),  # 時間切れ（v0.2.1 の実行の手順と同じく fail）
        # 見出しが無い（形が違う）
        ("cargo:test_list", {"output": "".join(f"{name}: test\n" for name in BASELINE_NAMES) + "\n3 tests, 0 benchmarks\n"}, GateStatus.ERROR),
        # 最後の行の合計と名前の行の数が違う
        ("cargo:test_list", {"output": list_output(BASELINE_NAMES).replace("3 tests", "4 tests")}, GateStatus.ERROR),
        # 無視されたテストの一覧が空（見出しも最後の行も無い。0 行どうしの一致で合格にしない）
        ("cargo:test_list_ignored", {"output": ""}, GateStatus.ERROR),
        # 見出しの数と最後の行の数が違う
        ("cargo:test_list_ignored", {"output": list_output(BASELINE_IGNORED) + list_output([], binary="b.exe").split("\n")[0] + "\n"}, GateStatus.ERROR),
    ],
)
def test_g3_listing_problems_stop_before_running(
    eval_setup: EvalSetup, key: str, behavior: dict[str, object], status: GateStatus
) -> None:
    eval_setup.scenario.set(key, **behavior)

    g3 = g3_only(eval_setup, timeout=2)

    assert g3.status is status
    assert not ran_tests(eval_setup)


# --- v0.3.0: G6 の .fav のテスト名（spec 決めること 7） ---


def test_g6_fails_when_a_baseline_fav_test_is_missing(eval_setup: EvalSetup) -> None:
    eval_setup.scenario.set("fav:test-lexer", output=fav_test_output("self/lexer.fav", ["lexer one"]))

    g6 = gate(run_eval(eval_setup, gates=(GateId.G6,)), GateId.G6)

    assert g6.status is GateStatus.FAIL
    assert g6.reason is not None and "基準の .fav のテストが 1 件ありません" in g6.reason
    lexer = g6.details["fav_test"]
    assert isinstance(lexer, dict)
    assert lexer["lexer"] == {"passed": 1, "failed": 0, "listed": 1, "baseline": 2, "missing": 1}
    assert (eval_setup.out / "g6-missing.txt").read_text(encoding="utf-8") == "self/lexer.fav\tlexer two\n"


@pytest.mark.parametrize(
    "output",
    [
        "PASS  lexer one (self/lexer.fav)  (1ms)\nPASS  lexer two (self/lexer.fav)  (1ms)\n",  # 要約の行が無い
        fav_test_output("self/lexer.fav", BASELINE_FAV_NAMES["self/lexer.fav"]) * 2,  # 要約の行が 2 行
        "PASS  lexer one (self/lexer.fav)  (1ms)\n\ntest result: ok. 2 passed; 0 failed; 0 filtered; finished in 1ms\n",  # 行の数が違う
    ],
)
def test_g6_is_an_error_when_fav_test_output_cannot_be_read(eval_setup: EvalSetup, output: str) -> None:
    eval_setup.scenario.set("fav:test-lexer", output=output)

    g6 = gate(run_eval(eval_setup, gates=(GateId.G6,)), GateId.G6)

    assert g6.status is GateStatus.ERROR
    assert g6.reason is not None and "self/lexer.fav" in g6.reason


def test_g6_is_an_error_when_the_baseline_lacks_a_file(eval_setup: EvalSetup) -> None:
    fav_path = "docs/dele/measurements/data/fav-without-parser.json"
    partial = {path: list(names) for path, names in BASELINE_FAV_NAMES.items() if path != "self/parser.fav"}
    (eval_setup.repo / fav_path).write_text(json.dumps(partial), encoding="utf-8")
    baseline_text = baseline_toml().replace(f'fav_test_names = "{BASELINE_FAV_PATH}"', f'fav_test_names = "{fav_path}"')

    g6 = gate(run_eval(eval_setup, baseline_text=baseline_text, gates=(GateId.G6,)), GateId.G6)

    assert g6.status is GateStatus.ERROR
    assert g6.reason is not None and "self/parser.fav がありません" in g6.reason


def test_g6_writes_the_names_even_when_a_step_fails(eval_setup: EvalSetup) -> None:
    eval_setup.scenario.set("fav:test-lexer", exit=1, output=fav_test_output("self/lexer.fav", ["lexer one", "lexer two"], failed=("lexer two",)))

    g6 = gate(run_eval(eval_setup, gates=(GateId.G6,)), GateId.G6)

    assert g6.status is GateStatus.FAIL
    names = json.loads((eval_setup.out / "fav-test-names.json").read_text(encoding="utf-8"))
    assert names["self/lexer.fav"] == ["lexer one", "lexer two"]


# --- v0.3.0: evaluator の項目（spec 決めること 9） ---


def test_evaluator_info_counts_and_watches_the_new_lists(eval_setup: EvalSetup) -> None:
    (eval_setup.repo / BASELINE_IGNORED_PATH).write_text("tests::gamma\ntests::other\n", encoding="utf-8")

    result = run_eval(eval_setup, gates=(GateId.G2,))

    info = result.to_json()["evaluator"]
    assert isinstance(info, dict)
    assert (info["baseline_ignored_test_names"], info["baseline_fav_test_names"]) == (2, 10)
    assert info["dirty"] == [BASELINE_IGNORED_PATH]


def test_rebuild_with_no_compilation_does_not_count_fast_noop(eval_setup: EvalSetup) -> None:
    eval_setup.scenario.set("cargo:build", compiled=False, output="   Compiling fav_extra v1.0\n")
    result = run_eval(eval_setup, gates=(GateId.G1,), rebuilds=2)
    count, errors = samples_of(result.metrics["rebuild_seconds"])
    assert count == 0
    assert isinstance(errors, list) and len(errors) == 2
    assert all("Compiling fav v" in str(error) for error in errors)


def test_unignored_bootstrap_in_invalid_listing_is_not_attributed_to_candidate(eval_setup: EvalSetup) -> None:
    name = "driver::self_tests::bootstrap_new"
    listing = list_output([*BASELINE_NAMES, name]).replace("4 tests", "5 tests")
    eval_setup.scenario.set("cargo:test_list", output=listing)
    g3 = g3_only(eval_setup)
    assert g3.status == GateStatus.ERROR and g3.details["unignored_bootstrap"] == [name]
    assert "stop_cause" not in g3.details and not ran_tests(eval_setup)


def test_failed_cleanup_in_g1_does_not_turn_a_locked_fav_into_a_g3_failure(eval_setup: EvalSetup) -> None:
    stale = eval_setup.target / "fav" / "debug" / eval_setup.scenario.exe_name
    stale.mkdir(parents=True)
    eval_setup.scenario.set("cargo:test_build", exit=101)

    result = run_eval(eval_setup, gates=(GateId.G1, GateId.G3))

    assert statuses(result) == {"G1": "error", "G3": "error"}
    assert not gate(result, GateId.G3).steps and result.verdict is Verdict.ERROR
    assert not any(call["key"] == "test_build" for call in eval_setup.scenario.calls())


@pytest.mark.parametrize("gate_id", [GateId.G1, GateId.G3])
def test_deps_executable_lock_is_an_environment_error_before_the_build(
    eval_setup: EvalSetup, monkeypatch: pytest.MonkeyPatch, gate_id: GateId,
) -> None:
    from dele.resources import windows

    locked = eval_setup.target / "fav" / "debug" / "deps" / "fav-abc123.exe"
    locked.parent.mkdir(parents=True)
    locked.write_bytes(b"locked")
    (locked.parent / "other.exe").write_bytes(b"other")
    checked: list[Path] = []

    def busy(path: Path) -> None:
        checked.append(path)
        raise PermissionError

    monkeypatch.setattr(windows, "_probe_binary", busy)
    context = dataclasses.replace(eval_setup.context(), platform="win32")
    result = evaluate(prepare(eval_setup.options(gates=(gate_id,)), context), context)
    assert checked == [locked] and locked.read_bytes() == b"locked"
    assert result.verdict == Verdict.ERROR and not gate(result, gate_id).steps
    assert gate(result, gate_id).status == GateStatus.ERROR


@pytest.mark.skipif(sys.platform != "win32", reason="Windows の共有モード")
def test_windows_deps_share_lock_blocks_until_the_handle_is_closed(tmp_path: Path) -> None:
    from dele.resources.windows import check_binaries

    exe = tmp_path / "deps" / "fav-ff.exe"
    exe.parent.mkdir()
    exe.write_bytes(b"original")
    with exe.open("rb"), pytest.raises(PermissionError):
        check_binaries(tmp_path, include_main=False)
    check_binaries(tmp_path, include_main=False)
    assert exe.read_bytes() == b"original"


def test_earlier_failure_survives_following_gate_environment_error(eval_setup: EvalSetup) -> None:
    (eval_setup.target / "fav" / "debug" / eval_setup.scenario.exe_name).mkdir(parents=True)
    eval_setup.scenario.set("cargo:clippy", exit=101)
    result = run_eval(eval_setup, gates=(GateId.G1, GateId.G2, GateId.G3))
    assert statuses(result) == {"G1": "error", "G2": "fail", "G3": "error"}
    assert result.verdict is Verdict.FAIL


def test_limit_after_failure_keeps_completed_gates_without_a_final_verdict(
    eval_setup: EvalSetup, monkeypatch: pytest.MonkeyPatch,
) -> None:
    from dele.resources.budget import ResourceStop

    eval_setup.scenario.set("cargo:build", exit=101)
    cargo = gates_module.Session.cargo

    def limited(session: gates_module.Session, label: str, *args: str) -> StepResult:
        if label == "G2-clippy":
            raise ResourceStop("memory", "メモリ上限", limit=True)
        return cargo(session, label, *args)

    monkeypatch.setattr(gates_module.Session, "cargo", limited)
    with pytest.raises(ResourceStop) as error:
        run_eval(eval_setup, gates=(GateId.G1, GateId.G2, GateId.G3))
    stop = run_module.write_stop(error.value, eval_setup.out, "1" * 64)
    assert json.loads(stop.read_bytes())["completed_gates"] == {"G1": "fail"}
    assert not (eval_setup.out / "result.json").exists()
