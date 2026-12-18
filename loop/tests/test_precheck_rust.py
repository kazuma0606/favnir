"""Rust のテストの関数の取り出しと比べ方（v0.3.0 の spec 決めること 3）。"""

import tracemalloc

import pytest

from dele.precheck.rust import LITERAL, RustTest, compare_tests, rust_tests, tokenize


def names(text: str) -> list[str]:
    return [test.name for test in rust_tests(text)]


def rules(base: dict[str, str], candidate: dict[str, str]) -> list[tuple[str, str, str]]:
    """基準と候補（パス → 中身）を比べた結果を (規則, パス, テストの名前) で返す。"""
    found = compare_tests(
        [(path, test) for path, text in base.items() for test in rust_tests(text)],
        [(path, test) for path, text in candidate.items() for test in rust_tests(text)],
    )
    return [(item.rule, item.path, item.detail.split()[1]) for item in found]


# --- 字句 ---------------------------------------------------------------------


def test_tests_in_comments_and_strings_are_not_counted() -> None:
    text = """
    // #[test] fn in_line_comment() {}
    /* #[test] fn in_block() {} /* nested #[test] fn deeper() {} */ still comment #[test] fn x() {} */
    /// #[test] fn in_doc_comment() {}
    const S: &str = "#[test] fn in_string() {} \\" #[test] fn after_escaped_quote() {}";
    const B: &[u8] = b"#[test] fn in_bytes() {}";
    #[test]
    fn real() {}
    """
    assert names(text) == ["real"]


def test_raw_strings_with_hashes_hide_their_contents() -> None:
    text = '''
    const SRC: &str = r#"
        #[test]
        fn favnir_test_input() { "quoted" }
    "#;
    const MORE: &str = r##"has "# inside #[test] fn not_real() {}"##;
    const PLAIN: &str = r"#[test] fn not_real_either() {}";
    #[test]
    fn real() {}
    '''
    assert names(text) == ["real"]


def test_char_literals_and_lifetimes() -> None:
    text = """
    fn helper<'a>(x: &'a str) -> char { let _ = '"'; let _ = '\\''; let _ = b'x'; let _ = '\\u{1F600}'; 'q' }
    #[test]
    fn after_chars() { let _ = "'"; }
    """
    assert names(text) == ["after_chars"]


def test_unclosed_string_runs_to_the_end() -> None:
    assert tokenize('a "never closed #[test] fn x() {}') == ["a", LITERAL]


def test_hash_bang_without_bracket_does_not_hang() -> None:
    assert names("#!x\n#[test]\nfn ok() {}") == ["ok"]


def test_bom_is_ignored() -> None:
    assert names("﻿#[test]\nfn first() {}") == ["first"]


def test_block_comments_and_whitespace_are_read_like_rustc() -> None:
    # rustc_lexer は左から順に読み、`/*/` の `/*` を開きとして数える（重なった `*/` で閉じない）。コードレビュー MED-3
    hidden_line_comment = "/* /*/ // */ */ #[should_panic]\n#[test] fn panics() {}\n"
    assert rust_tests(hidden_line_comment) == [RustTest("panics", affects_result=True, surely_ignored=False)]
    ignore_inside_comment = "/* /*/ #[ignore] // */ */\n#[test] fn bootstrap_x() {}\n"
    assert rust_tests(ignore_inside_comment) == [RustTest("bootstrap_x", affects_result=False, surely_ignored=False)]
    # Rust の空白（Pattern_White_Space）には U+200E・U+200F も入る。`#` と `[` の間にあっても属性
    assert rust_tests("#[test]\n#\u200e[should_panic]\nfn lrm() {}") == [RustTest("lrm", affects_result=True, surely_ignored=False)]


# --- 属性と関数 ---------------------------------------------------------------


def test_attribute_kinds() -> None:
    text = """
    #[test] fn plain() {}
    #[test] #[ignore] fn ignored() {}
    #[ignore = "slow"]
    #[test]
    fn ignored_with_reason() {}
    #[test] #[cfg_attr(not(test), ignore)] fn conditionally_ignored() {}
    #[test] #[cfg(not(target_arch = "wasm32"))] fn conditional() {}
    #[test] #[should_panic(expected = "boom")] fn panics() {}
    #[test] #[cfg_attr(windows, should_panic)] fn panics_on_windows() {}
    #[test] #[cfg_attr(all(), cfg(any()))] fn removed_by_cfg_attr() {}
    """
    assert rust_tests(text) == [
        RustTest("plain", affects_result=False, surely_ignored=False),
        RustTest("ignored", affects_result=True, surely_ignored=True),
        RustTest("ignored_with_reason", affects_result=True, surely_ignored=True),
        RustTest("conditionally_ignored", affects_result=True, surely_ignored=False),
        RustTest("conditional", affects_result=True, surely_ignored=False),
        RustTest("panics", affects_result=True, surely_ignored=False),
        RustTest("panics_on_windows", affects_result=True, surely_ignored=False),
        RustTest("removed_by_cfg_attr", affects_result=True, surely_ignored=False),
    ]


def test_inner_attributes_at_the_start_of_the_body_belong_to_the_test() -> None:
    # rustc は本体の先頭の #![...] をその関数に付ける（v0.3.0 のコードレビュー HIGH-1。rustc 1.93.1 で確かめた形）
    text = """
    #![allow(dead_code)]
    #[test] fn plain() { let x = 1; }
    #[test]
    fn panics() {
        #![should_panic]
        panic!("boom")
    }
    #[test] fn bootstrap_heavy() { /* 説明 */ #![ignore] }
    #[test] fn removed() -> Result<(), String> { #![allow(unused)] #![cfg(any())] Ok(()) }
    #[test] fn later_attributes_are_statements() { let y = 2; #[allow(unused)] let z = 3; }
    """
    assert rust_tests(text) == [
        RustTest("plain", affects_result=False, surely_ignored=False),
        RustTest("panics", affects_result=True, surely_ignored=False),
        RustTest("bootstrap_heavy", affects_result=True, surely_ignored=True),
        RustTest("removed", affects_result=True, surely_ignored=False),
        RustTest("later_attributes_are_statements", affects_result=False, surely_ignored=False),
    ]


def test_const_blocks_in_the_signature_are_not_the_body() -> None:
    # テストの関数に型の引数が無くても、where 句と戻り値の型には const の引数のブロックを書ける（再レビュー MED-1）。
    # R と P は Termination を実装した const ジェネリクスの型、unit! は () に展開するマクロ。rustc 1.93.1 の --edition 2024 --test -D warnings で
    # コンパイルでき、where_const・trailing_comma・where_macro・in_macro は should panic、returns_const は消え、
    # second_argument・array_length・compares_inside・type_macro・never は無視された（2026-12-17。never だけは、テストの仕組みが展開したコードに
    # unreachable_code の警告が出るので -D warnings なしで確かめた）。型の位置の波かっこのマクロは spec-reviewer の 8 回目 LOW-1。
    # 配列の長さの { … } は [ の中、where 句の末尾の , の後の { は本体（< と > の深さが 0）。ブロックの中の比べる < は数えない。
    # マクロ（items! は item を , で区切って並べる）の中で、本体の } の後に , が来ても本体と読む（spec-reviewer の 7 回目 LOW-2）
    text = """
    #[test] fn where_const() where R<{ 1 + 1 }>: Sized { #![should_panic] panic!("y") }
    #[test] fn returns_const() -> R<{ 1 + 1 }> { #![cfg(any())] R }
    #[test] fn second_argument() -> P<u8, { 1 + 1 }> { #![ignore] P(std::marker::PhantomData) }
    #[test] #[allow(unused_braces)] fn array_length() where [(); { 1 + 1 }]: Sized { #![ignore] }
    #[test] fn trailing_comma() where (): Sized, { #![should_panic] panic!("z") }
    #[test] fn plain() -> R<{ 1 + 1 }> { R }
    #[test] fn compares_inside() -> R<{ (1 < 2) as usize }> { #![ignore] R }
    #[test] fn type_macro() -> unit!{} { #![ignore] }
    #[test] fn where_macro() where unit!{}: Sized { #![should_panic] panic!("w") }
    #[test] fn never() -> ! { #![ignore] loop {} }
    items! {
        #[test] fn in_macro() where (): Sized, { #![should_panic] panic!("m") },
    }
    """
    assert rust_tests(text) == [
        RustTest("where_const", affects_result=True, surely_ignored=False),
        RustTest("returns_const", affects_result=True, surely_ignored=False),
        RustTest("second_argument", affects_result=True, surely_ignored=True),
        RustTest("array_length", affects_result=True, surely_ignored=True),
        RustTest("trailing_comma", affects_result=True, surely_ignored=False),
        RustTest("plain", affects_result=False, surely_ignored=False),
        RustTest("compares_inside", affects_result=True, surely_ignored=True),
        RustTest("type_macro", affects_result=True, surely_ignored=True),
        RustTest("where_macro", affects_result=True, surely_ignored=False),
        RustTest("never", affects_result=True, surely_ignored=True),
        RustTest("in_macro", affects_result=True, surely_ignored=False),
    ]


def test_tests_after_a_signature_without_a_body_are_not_read() -> None:
    # 本体の見つからない壊れた入力では残りを読まない（テストごとに終わりまで読み直すと、テストの数の 2 乗の時間になる。再レビュー LOW-1）。
    # 残りのテストは削除に見える（T1）ので保守的な側。正しい Rust ではコンパイルできず G1 で落ちる
    text = "#[test] fn first() {}\n#[test] fn broken(\n" + "#[test] fn later() {}\n" * 3
    assert rust_tests(text) == [
        RustTest("first", affects_result=False, surely_ignored=False),
        RustTest("broken", affects_result=False, surely_ignored=False),
    ]
    # < が閉じないまま const の引数のブロックが入れ子になった入力も、最初のテストの後は読まない
    nested = "#[test] fn deep() -> X<{" * 3 + "}" * 3 + "\n#[test] fn later() {}\n"
    assert rust_tests(nested) == [RustTest("deep", affects_result=False, surely_ignored=False)]


def test_raw_identifiers_in_attribute_names() -> None:
    # rustc は #[r#should_panic] なども組み込みの属性として読む（コードレビュー MED-1）
    text = """
    #[r#test] fn raw_test() {}
    #[test] #[r#should_panic] fn raw_panics() {}
    #[test] #[r#ignore] fn raw_ignored() {}
    #[test] #[r#cfg(any())] fn raw_cfg() {}
    #[test] #[cfg_attr(all(), r#should_panic)] fn raw_in_cfg_attr() {}
    #[test] #[r#cfg_attr(all(), ignore)] fn raw_cfg_attr() {}
    """
    assert rust_tests(text) == [
        RustTest("raw_test", affects_result=False, surely_ignored=False),
        RustTest("raw_panics", affects_result=True, surely_ignored=False),
        RustTest("raw_ignored", affects_result=True, surely_ignored=True),
        RustTest("raw_cfg", affects_result=True, surely_ignored=False),
        RustTest("raw_in_cfg_attr", affects_result=True, surely_ignored=False),
        RustTest("raw_cfg_attr", affects_result=True, surely_ignored=False),
    ]


def test_visibility_qualifiers_raw_identifiers_and_doc_comments_between_attributes() -> None:
    text = """
    #[test]
    /// 説明
    pub(crate) async fn with_visibility() {}
    #[test] pub(in crate::a) const unsafe extern "C" fn qualified() {}
    #[test] fn r#match() {}
    #[tokio::test(flavor = "multi_thread")] async fn tokio_style() {}
    """
    assert names(text) == ["with_visibility", "qualified", "match", "tokio_style"]


def test_things_that_are_not_tests() -> None:
    text = """
    #![cfg(test)]
    #[cfg_attr(feature = "x", test)] fn cfg_attr_test() {}
    #[test] mod not_a_fn {}
    #[test_case(1)] fn other_attribute() {}
    #[testing] fn similar_name() {}
    macro_rules! make { ($name:ident) => { #[test] fn $name() {} }; }
    fn no_attribute() {}
    """
    assert names(text) == []


# --- 比べ方 -------------------------------------------------------------------

BASE = """
#[test] fn alpha() {}
#[test] fn beta() {}
#[test] #[ignore] fn bootstrap_full_self_hosting() {}
#[test] fn bootstrap_c2_artifact_roundtrip() {}
"""


def test_unchanged_and_moved_tests_pass() -> None:
    assert rules({"a.rs": BASE}, {"a.rs": BASE}) == []
    moved_out = BASE.replace("#[test] fn beta() {}", "")
    assert rules({"a.rs": BASE, "b.rs": ""}, {"a.rs": moved_out, "b.rs": "#[test] fn beta() {}"}) == []


def test_removing_or_renaming_a_test_is_t1() -> None:
    assert rules({"a.rs": BASE}, {"a.rs": BASE.replace("#[test] fn beta() {}", "")}) == [("T1", "a.rs", "beta")]
    assert rules({"a.rs": BASE}, {"a.rs": BASE.replace("fn beta", "fn gamma")}) == [("T1", "a.rs", "beta")]


def test_removing_one_of_two_tests_with_the_same_name_is_t1() -> None:
    base = {"a.rs": "mod x { #[test] fn same() {} }", "b.rs": "mod y { #[test] fn same() {} }"}
    assert rules(base, {"a.rs": base["a.rs"], "b.rs": ""}) == [("T1", "a.rs", "same")]


def test_adding_result_changing_attributes_is_t2() -> None:
    for attribute in ("#[ignore]", "#[cfg(any())]", "#[should_panic]", "#[cfg_attr(all(), ignore)]"):
        candidate = BASE.replace("#[test] fn alpha() {}", f"#[test] {attribute} fn alpha() {{}}")
        assert rules({"a.rs": BASE}, {"a.rs": candidate}) == [("T2", "a.rs", "alpha")], attribute


def test_should_panic_inside_the_body_is_t2() -> None:
    candidate = BASE.replace("#[test] fn alpha() {}", '#[test] fn alpha() { #![should_panic] panic!("x") }')
    assert rules({"a.rs": BASE}, {"a.rs": candidate}) == [("T2", "a.rs", "alpha")]


def test_a_new_ignored_test_is_t2() -> None:
    assert rules({"a.rs": BASE}, {"a.rs": BASE + "#[test] #[ignore] fn new_one() {}"}) == [("T2", "a.rs", "new_one")]


def test_removing_ignore_passes_except_for_bootstrap() -> None:
    base = BASE + "#[test] #[ignore] fn slow() {}"
    assert rules({"a.rs": base}, {"a.rs": base.replace("#[ignore] fn slow", "fn slow")}) == []
    unignored = base.replace("#[ignore] fn bootstrap_full", "fn bootstrap_full")
    assert rules({"a.rs": base}, {"a.rs": unignored}) == [("R4", "a.rs", "bootstrap_full_self_hosting")]


def test_bootstrap_ignore_rewritten_as_cfg_attr_is_r4() -> None:
    rewritten = BASE.replace("#[ignore] fn bootstrap_full", "#[cfg_attr(not(test), ignore)] fn bootstrap_full")
    assert rules({"a.rs": BASE}, {"a.rs": rewritten}) == [("R4", "a.rs", "bootstrap_full_self_hosting")]


def test_a_new_running_bootstrap_test_is_r4_but_a_new_ignored_one_is_t2() -> None:
    assert rules({"a.rs": BASE}, {"a.rs": BASE + "#[test] fn bootstrap_more() {}"}) == [("R4", "a.rs", "bootstrap_more")]
    assert rules({"a.rs": BASE}, {"a.rs": BASE + "#[test] #[ignore] fn bootstrap_more() {}"}) == [
        ("T2", "a.rs", "bootstrap_more")
    ]


@pytest.mark.parametrize(
    ("base", "candidate", "expected_path"),
    [
        ({"z.rs": "#[test] fn gone() {}", "b.rs": "#[test] fn gone() {}"}, {"z.rs": "", "b.rs": ""}, "b.rs"),
        ({"z.rs": ""}, {"z.rs": "#[test] #[ignore] fn fresh() {}"}, "z.rs"),
    ],
)
def test_finding_path_is_the_first_base_file_or_else_the_candidate_file(
    base: dict[str, str], candidate: dict[str, str], expected_path: str
) -> None:
    assert [path for _, path, _ in rules(base, candidate)] == [expected_path]


@pytest.mark.parametrize("end", ['"; }\n', ""], ids=["closed", "open"])
def test_a_long_string_literal_does_not_use_much_memory(end: str) -> None:
    # 文字列のリテラルを後戻りに備えて読むと、1 文字あたり約 600 バイトを使った（1 MiB で 600 MiB 余り。コードレビュー 2 回目の LOW-1）
    source = 'fn f() { let s = "' + "a" * (1024 * 1024) + end
    tracemalloc.start()
    try:
        tokens = tokenize(source)
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    assert LITERAL in tokens
    assert peak < 64 * 1024 * 1024
