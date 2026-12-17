"""cargo と fav の出力の読み取り。どれも純粋関数で、入力はログの文字列。

ログは標準出力と標準エラーをまとめたものなので、cargo の警告などの行が混ざる。
読み取りの正規表現は行頭と行末を固定し、混ざった行を拾わないようにする。
"""

import re
from collections import Counter
from dataclasses import dataclass

# libtest の要約の行。テストのバイナリごとに 1 行出る
_CARGO_TEST_RESULT = re.compile(
    r"^test result: (?:ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out",
    re.MULTILINE,
)
# `cargo test -- --list` の行。普通のテストは Rust のパス（r#type のような生の識別子を含む）
_LIST_ITEM = re.compile(r"^([A-Za-z_][A-Za-z0-9_#]*(?:::[A-Za-z_][A-Za-z0-9_#]*)*): (?:test|bench)$", re.MULTILINE)
# ドキュメントテストは「src/lib.rs - path::to::item (line 12)」の形
_LIST_DOCTEST = re.compile(r"^(\S[^\n]* - [^\n]* \(line \d+\)): test$", re.MULTILINE)
# `--list` の各テストのバイナリの最後の行（libtest。1 件なら単数形）
_LIST_TRAILER = re.compile(r"^(\d+) tests?, (\d+) benchmarks?$", re.MULTILINE)
# rustc と fav の診断の行
_ERROR_CODE = re.compile(r"^error\[(E\d{4})\]", re.MULTILINE)
# fav test の要約の行
_FAV_TEST_RESULT = re.compile(r"^test result: \w+\. (\d+) passed; (\d+) failed", re.MULTILINE)
# cargo がテストのバイナリを実行する前に出す見出し（バイナリごとに 1 行）。括弧の中は実行ファイルのパス。
# パスは --target-dir の括弧や空白を含み得るので、行末の ) までを貪欲に取る（v0.2.0 は括弧を許さず、見出しを数え落とした）
_TEST_BINARY_HEADER = re.compile(r"^ +(?:Running (?:unittests )?\S+(?: \((.+)\))?|Doc-tests \S+)$", re.MULTILINE)
# fav check の要約の行（例: error: 13 type state mismatch(es) (E0024)）
_FAV_CHECK_SUMMARY = re.compile(r"^error: (\d+) [^\n]*\((E\d{4})\)$", re.MULTILINE)
# error で始まる行（診断の見出しと要約の行を除いたものが「コードの無いエラー」）
_ERROR_LINE = re.compile(r"^error\b[^\n]*$", re.MULTILINE)


@dataclass(frozen=True)
class CargoTestTotals:
    """``cargo test`` の要約の行の合計。"""

    passed: int
    failed: int
    ignored: int
    result_lines: int


@dataclass(frozen=True)
class FavTestTotals:
    """``fav test`` の要約の行の合計。"""

    passed: int
    failed: int
    result_lines: int


def cargo_test_totals(text: str) -> CargoTestTotals:
    """``test result:`` の行を合計する。行が 1 つも無ければ ``result_lines`` が 0。"""
    passed = failed = ignored = lines = 0
    for match in _CARGO_TEST_RESULT.finditer(text):
        passed += int(match.group(1))
        failed += int(match.group(2))
        ignored += int(match.group(3))
        lines += 1
    return CargoTestTotals(passed=passed, failed=failed, ignored=ignored, result_lines=lines)


def listed_test_names(text: str) -> frozenset[str]:
    """``cargo test -- --list`` の出力から、テストとベンチマークの名前の集合を返す（重複は除く）。"""
    return frozenset(listed_test_counts(text))


def listed_test_counts(text: str) -> Counter[str]:
    """``cargo test -- --list`` の出力の、名前ごとの行の数（同じ名前が別のバイナリにあれば 2 以上）。"""
    counts = Counter(match.group(1) for match in _LIST_ITEM.finditer(text))
    counts.update(match.group(1) for match in _LIST_DOCTEST.finditer(text))
    return counts


@dataclass(frozen=True)
class ListTrailers:
    """``--list`` の最後の行（``N tests, M benchmarks``）の数と、その合計（テストとベンチマーク）。"""

    lines: int
    total: int


def list_trailers(text: str) -> ListTrailers:
    lines = total = 0
    for match in _LIST_TRAILER.finditer(text):
        lines += 1
        total += int(match.group(1)) + int(match.group(2))
    return ListTrailers(lines=lines, total=total)


def has_passed(text: str, name: str) -> bool:
    """``test <name> ... ok`` の行があるか（名前は完全一致）。"""
    return re.search(rf"^test {re.escape(name)} \.\.\. ok$", text, flags=re.MULTILINE) is not None


def error_codes(text: str) -> dict[str, int]:
    """行頭の ``error[Exxxx]`` をエラーコードごとに数える。"""
    return dict(Counter(match.group(1) for match in _ERROR_CODE.finditer(text)))


def fav_test_names(text: str, path: str) -> list[str]:
    """``fav test <path>`` の各テストの行（``PASS  <名前> (<path>)  (<n>ms)``・``FAIL  …``）から、名前を出てきた順に返す。

    ``<path>`` は引数と同じ文字列なので、行の終わりから `` (<path>)  (<n>ms)`` を取り除いた残りを名前にする（名前に括弧があっても読める）。
    """
    pattern = re.compile(rf"^(?:PASS|FAIL)  (.+) \({re.escape(path)}\)  \(\d+ms\)$", re.MULTILINE)
    return [match.group(1) for match in pattern.finditer(text)]


def fav_test_totals(text: str) -> FavTestTotals:
    """``fav test`` の要約の行を合計する。"""
    passed = failed = lines = 0
    for match in _FAV_TEST_RESULT.finditer(text):
        passed += int(match.group(1))
        failed += int(match.group(2))
        lines += 1
    return FavTestTotals(passed=passed, failed=failed, result_lines=lines)


@dataclass(frozen=True)
class CargoTestBinaries:
    """``cargo test`` が実行したテストのバイナリ。``files`` は実行ファイルの名前（ドキュメントテストには無い）。"""

    count: int
    files: tuple[str, ...]


def cargo_test_binaries(text: str) -> CargoTestBinaries:
    """``Running`` と ``Doc-tests`` の見出しを数え、実行ファイルの名前（パスの最後の部分）を集める。"""
    count = 0
    files: list[str] = []
    for match in _TEST_BINARY_HEADER.finditer(text):
        count += 1
        path = match.group(1)
        if path is not None:
            files.append(re.split(r"[\\/]", path)[-1])
    return CargoTestBinaries(count=count, files=tuple(files))


@dataclass(frozen=True)
class FavCheckOutput:
    """``fav check`` の出力。``summaries`` は要約の行の（エラーコード → 件数）。``uncoded`` はコードの無い ``error`` の行。"""

    codes: dict[str, int]
    summaries: dict[str, int]
    uncoded: tuple[str, ...]


def fav_check_output(text: str) -> FavCheckOutput:
    """``fav check`` の出力を読む（診断の見出しの数、要約の行、コードの無いエラーの行）。"""
    summaries: dict[str, int] = {}
    for match in _FAV_CHECK_SUMMARY.finditer(text):
        code = match.group(2)
        summaries[code] = summaries.get(code, 0) + int(match.group(1))
    uncoded = tuple(
        line
        for line in (match.group(0) for match in _ERROR_LINE.finditer(text))
        if _ERROR_CODE.match(line) is None and _FAV_CHECK_SUMMARY.match(line) is None
    )
    return FavCheckOutput(codes=error_codes(text), summaries=summaries, uncoded=uncoded)
