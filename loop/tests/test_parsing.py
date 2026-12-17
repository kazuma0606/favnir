"""cargo と fav の出力の読み取り。入力の形は、2026-12-09 のベースライン計測のログを写したもの。"""

from dele.evaluator.parsing import (
    cargo_test_binaries,
    cargo_test_totals,
    error_codes,
    fav_check_output,
    fav_test_names,
    fav_test_totals,
    has_passed,
    list_trailers,
    listed_test_counts,
    listed_test_names,
)

CARGO_TEST_LOG = """\
   Compiling fav v110.0.0 (C:\\repo\\fav)
    Finished `test` profile [unoptimized] target(s) in 45.00s
     Running unittests src\\lib.rs (target\\debug\\deps\\fav_core-1.exe)
test result: ok. 734 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 1.23s

     Running unittests src\\main.rs (target\\debug\\deps\\fav-2.exe)
test result: FAILED. 4498 passed; 2 failed; 95 ignored; 0 measured; 0 filtered out; finished in 20.00s

error: test failed, to rerun pass `--bin fav`
"""


def test_cargo_test_totals_sum_every_binary() -> None:
    totals = cargo_test_totals(CARGO_TEST_LOG)

    assert (totals.passed, totals.failed, totals.ignored, totals.result_lines) == (5232, 2, 95, 2)


def test_cargo_test_totals_without_result_lines() -> None:
    totals = cargo_test_totals("error: could not compile `fav`\n")

    assert totals.result_lines == 0
    assert (totals.passed, totals.failed, totals.ignored) == (0, 0, 0)


def test_result_line_must_start_the_line() -> None:
    # テストの出力の途中に同じ文字列が出ても数えない
    totals = cargo_test_totals("note: test result: ok. 9 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out\n")

    assert totals.result_lines == 0


def test_listed_test_names_keeps_only_test_and_bench_lines() -> None:
    text = """\
     Running unittests src\\lib.rs (target\\debug\\deps\\fav_core-1.exe)
backend::artifact::tests::bad_magic_is_rejected: test
driver::tests::r#type: test
bench::fib: bench
2 tests, 1 benchmarks
warning: unused import: test
   = note: test
src/lib.rs - parser::parse (line 12): test
driver::tests::bad_magic_is_rejected: test
backend::artifact::tests::bad_magic_is_rejected: test
"""

    assert listed_test_names(text) == {
        "backend::artifact::tests::bad_magic_is_rejected",
        "driver::tests::r#type",
        "bench::fib",
        "src/lib.rs - parser::parse (line 12)",
        "driver::tests::bad_magic_is_rejected",
    }


def test_listed_test_names_of_empty_output() -> None:
    assert listed_test_names("") == frozenset()


def test_has_passed_needs_exact_name_and_ok() -> None:
    text = """\
test driver::self_tests::bootstrap_full_self_hosting_on_closure_collect_source ... ok
test driver::self_tests::bootstrap_full_self_hosting ... ignored
"""

    assert not has_passed(text, "driver::self_tests::bootstrap_full_self_hosting")
    assert has_passed(text, "driver::self_tests::bootstrap_full_self_hosting_on_closure_collect_source")
    assert has_passed("test a::b ... ok\n", "a::b")
    assert not has_passed("test a::b ... FAILED\n", "a::b")
    assert not has_passed("test a.b ... ok\n", "a::b")


def test_error_codes_count_line_starts_only() -> None:
    text = """\
error[E0024]: type state mismatch
  = help: error[E0024] is shown here but not at the line start
error[E0024]: type state mismatch
error[E0101]: other
warning[W017]: unused
error: 2 type state mismatch(es) (E0024)
"""

    assert error_codes(text) == {"E0024": 2, "E0101": 1}
    assert error_codes("") == {}


def test_fav_test_totals() -> None:
    text = """\
PASS  instantiate simple (self/checker.fav)  (9ms)

test result: ok. 47 passed; 0 failed; 0 filtered; finished in 416ms
"""

    totals = fav_test_totals(text)

    assert (totals.passed, totals.failed, totals.result_lines) == (47, 0, 1)
    assert fav_test_totals("").result_lines == 0


def test_fav_test_names_read_pass_and_fail_lines_in_order() -> None:
    # 2026-12-16 に手元の fav で確かめた形（PASS  <名前> (<パス>)  (<n>ms)）。グループのテストは「<グループ> :: <名前>」
    text = """\
PASS  lex integer literal (self/lexer.fav)  (6ms)
FAIL  lex (paren) handling (self/lexer.fav)  (3ms)
      expected 1, got 2
PASS  tokens :: keyword (self/lexer.fav)  (1ms)
PASS  other file (self/parser.fav)  (1ms)
  PASS  indented (self/lexer.fav)  (1ms)
PASS  no time (self/lexer.fav)

test result: FAILED. 2 passed; 1 failed; 0 filtered; finished in 69ms
"""

    assert fav_test_names(text, "self/lexer.fav") == ["lex integer literal", "lex (paren) handling", "tokens :: keyword"]
    assert fav_test_names(text, "self/parser.fav") == ["other file"]
    assert fav_test_names("", "self/lexer.fav") == []


def test_listed_test_counts_keep_names_that_appear_in_several_binaries() -> None:
    text = "tests::a: test\ntests::b: test\ntests::a: test\nsrc/lib.rs - f (line 3): test\n"

    assert listed_test_counts(text) == {"tests::a": 2, "tests::b": 1, "src/lib.rs - f (line 3)": 1}
    assert listed_test_names(text) == frozenset({"tests::a", "tests::b", "src/lib.rs - f (line 3)"})


def test_list_trailers_count_lines_and_sum_tests_and_benchmarks() -> None:
    # 2026-12-16 の本物の出力の形（docs/dele/measurements/data/2026-12-16-list-format.txt）
    text = """\
warning: unused import: `super::*`
     Running unittests src\\lib.rs (C:\\t\\fav\\debug\\deps\\fav_core-1.exe)
tests::a: test
tests::b: test

2 tests, 0 benchmarks
     Running unittests src\\bin\\rvm.rs (C:\\t\\fav\\debug\\deps\\rvm-3.exe)
0 tests, 0 benchmarks
     Running benches (C:\\t\\fav\\debug\\deps\\b-4.exe)
tests::a: test
b::bench: bench

1 test, 1 benchmark
   Doc-tests fav_core
0 tests, 0 benchmarks
  3 tests, 0 benchmarks
"""

    trailers = list_trailers(text)
    assert (trailers.lines, trailers.total) == (4, 4)
    assert sum(listed_test_counts(text).values()) == 4
    assert cargo_test_binaries(text).count == 4
    assert list_trailers("").lines == 0


# --- テストのバイナリの見出し ---

G3_LOG = """\
     Running unittests src\\lib.rs (target\\debug\\deps\\fav_core-1.exe)
test result: ok. 734 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 4.08s

     Running unittests src\\main.rs (C:\\t\\fav\\debug\\deps\\fav-2.exe)
test result: ok. 4500 passed; 0 failed; 95 ignored; 0 measured; 0 filtered out; finished in 16.84s

     Running tests/integration.rs (target/debug/deps/integration-4)
test result: ok. 8 passed; 0 failed; 0 filtered; finished in 13ms
test result: ok. 8 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.97s

   Doc-tests fav_core
test result: ok. 0 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.00s
"""


cargo_result_line = "test result: ok. 1 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.00s\n"


def test_doc_tests_of_every_kind_are_listed_with_the_same_shape() -> None:
    # rustdoc 1.93.1 の --list の出力（2026-12-17 に手元で確かめた）。compile_fail・no_run の印（` - compile fail` など）は
    # 実行の出力にだけ付き、一覧には付かないので、最後の行の合計と名前の行の数が合う（コードレビュー LOW-3）
    text = (
        "lib.rs - fails (line 6): test\n"
        "lib.rs - ignored (line 18): test\n"
        "lib.rs - norun (line 10): test\n"
        "lib.rs - panics (line 14): test\n"
        "lib.rs - plain (line 2): test\n"
        "\n"
        "5 tests, 0 benchmarks\n"
    )
    counts = listed_test_counts(text)
    assert sorted(counts) == [
        "lib.rs - fails (line 6)",
        "lib.rs - ignored (line 18)",
        "lib.rs - norun (line 10)",
        "lib.rs - panics (line 14)",
        "lib.rs - plain (line 2)",
    ]
    assert list_trailers(text).total == sum(counts.values()) == 5


def test_cargo_test_binaries_count_headers_and_collect_file_names() -> None:
    binaries = cargo_test_binaries(G3_LOG)

    assert binaries.count == 4
    assert binaries.files == ("fav_core-1.exe", "fav-2.exe", "integration-4")
    # 結合テストが漏らした fav test の要約の行（0 filtered;）は数えない
    assert cargo_test_totals(G3_LOG).result_lines == 4


def test_cargo_test_binaries_allow_parentheses_and_spaces_in_the_target_dir() -> None:
    # --target-dir に括弧や空白があっても、見出しを数えて実行ファイルの名前を取り出す（v0.2.0 は数え落とした）
    text = (
        "     Running unittests src\\main.rs (C:\\x (1)\\target\\fav\\debug\\deps\\fav-0123.exe)\n"
        + cargo_result_line
        + "     Running tests\\it.rs (C:\\x (1)\\target (b)\\fav\\debug\\deps\\it-4567.exe)\n"
        + cargo_result_line
    )

    binaries = cargo_test_binaries(text)

    assert binaries.count == 2
    assert binaries.files == ("fav-0123.exe", "it-4567.exe")


def test_cargo_test_binaries_ignore_lines_that_are_not_headers() -> None:
    text = "Running unittests src\\main.rs (x.exe)\n  note: Running is mentioned here\n"

    assert cargo_test_binaries(text).count == 0


# --- fav check の要約の行 ---

FAV_CHECK_LOG = """\
self/compiler.fav: no errors found
error[E0024]: type state mismatch
  --> self/compiler.fav:3117:29
  = help: call the intermediate transformation function first
error[E0024]: type state mismatch
error: 2 type state mismatch(es) (E0024)
"""


def test_fav_check_output_reads_codes_and_summaries() -> None:
    output = fav_check_output(FAV_CHECK_LOG)

    assert (output.codes, output.summaries, output.uncoded) == ({"E0024": 2}, {"E0024": 2}, ())


def test_fav_check_output_reports_uncoded_errors() -> None:
    output = fav_check_output("error: cannot read self/x.fav\n" + FAV_CHECK_LOG + "errors: not a line start match\n")

    assert output.uncoded == ("error: cannot read self/x.fav",)


def test_fav_check_output_without_summary() -> None:
    output = fav_check_output("error[E0024]: a\n")

    assert (output.codes, output.summaries) == ({"E0024": 1}, {})
