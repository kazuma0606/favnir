"""Rust のテストの関数の取り出しと比べ方（v0.3.0 の spec 決めること 3）。

字句では、コメント（行、入れ子のブロック、doc コメント）、文字列（通常、バイト、C、raw）、文字のリテラル、lifetime を読み飛ばす。
空白とブロックコメントの読み方は rustc（``rustc_lexer``）にそろえる（空白は Rust の Pattern_White_Space、ブロックコメントは左から順に開きと閉じを数える）。
その上で、外側の属性 ``#[...]`` の並びと、可視性と修飾子を飛ばした ``fn 名前`` を読み、テストの関数なら本体の先頭の内側の属性 ``#![...]`` も
その関数の属性に加える。属性の名前の raw 識別子（``r#ignore``）は ``r#`` を外して比べる。raw 文字列の中のテストのコード
（``driver.rs`` の Favnir のテストの入力など）は数えない。

比べ方は関数の名前で数える（ファイルとモジュールは区別しない）。テストを別のファイルへ動かしても数が変わらず、
同じ名前のテストが別のモジュールにあっても、1 件消せば数が減る。
"""

import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field

from dele.precheck.model import Finding, finding

# 文字列のリテラルの中は所有の量指定子（*+）で読む。2 つの選択肢は重ならず、どちらも `"` を 1 文字目にしないので、
# 後戻りしても別のマッチは無い。後戻りに備えた状態を 1 文字ごとに積まないので、長い文字列でも記憶を使わない（コードレビュー 2 回目の LOW-1）
_TOKEN = re.compile(
    r"""
    (?P<ws>[\t\n\x0b\x0c\r\x20\x85\u200e\u200f\u2028\u2029]+)
  | (?P<line>//[^\n]*)
  | (?P<block>/\*)
  | (?P<raw>(?:br|cr|r)(?P<hashes>\#*)")
  | (?P<str>(?:b|c)?"(?:[^"\\]|\\[\s\S])*+")
  | (?P<open_str>(?:b|c)?"[\s\S]*)
  | (?P<char>b?'(?:[^'\\\n]|\\(?:u\{[0-9A-Fa-f_]{1,8}\}|x[0-9A-Fa-f]{2}|[\s\S]))')
  | (?P<life>'(?:r\#)?[^\W\d]\w*)
  | (?P<ident>(?:r\#)?[^\W\d]\w*)
  | (?P<num>\d\w*)
  | (?P<punct>::|[\s\S])
    """,
    re.VERBOSE,
)
_IDENT = re.compile(r"(?:r#)?[^\W\d]\w*")
# ブロックコメントの中で数える印。rustc_lexer と同じく左から順に読み、`/*/` の `/*` を開きとして数える（重なった `*/` は見ない）
_COMMENT_MARK = re.compile(r"/\*|\*/")
# 文字列と文字のリテラルの代わりに置く字句（識別子や記号とは重ならない）
LITERAL = '""'
_QUALIFIERS = frozenset({"async", "const", "unsafe", "default", "safe"})
_BOOTSTRAP_PREFIX = "bootstrap_"


@dataclass(frozen=True)
class RustTest:
    """テストの関数。

    - ``affects_result``: 合否を変える属性（``ignore``、``cfg``、``should_panic``、それらを含む ``cfg_attr``）が付いている（T2 で数える。本体の先頭の ``#![...]`` も含む）
    - ``surely_ignored``: 素の ``#[ignore]``・``#[ignore = "…"]``（本体の先頭の ``#![ignore]`` も）が付いている
      （R4 で数える。``cfg_attr`` の中の ``ignore`` は条件しだいで実行されるので含めない）
    """

    name: str
    affects_result: bool
    surely_ignored: bool


def tokenize(text: str) -> list[str]:
    """字句の並び。空白とコメントは除き、文字列と文字のリテラルは :data:`LITERAL` に置き換える。閉じていないものはファイルの終わりまで。"""
    tokens: list[str] = []
    pos = 0
    end = len(text)
    match = _TOKEN.match
    while pos < end:
        found = match(text, pos)
        if found is None:  # [\s\S] があるので、ここには来ない
            raise AssertionError(pos)
        kind = found.lastgroup
        if kind == "block":
            pos = _skip_block_comment(text, found.end())
            continue
        if kind == "raw":
            closing = text.find('"' + found.group("hashes"), found.end())
            pos = end if closing < 0 else closing + 1 + len(found.group("hashes"))
            tokens.append(LITERAL)
            continue
        pos = found.end()
        if kind in ("ws", "line"):
            continue
        if kind in ("str", "open_str", "char"):
            tokens.append(LITERAL)
            continue
        tokens.append(found.group())
    return tokens


def _skip_block_comment(text: str, pos: int) -> int:
    """入れ子のブロックコメントの終わりの位置（``pos`` は開きの ``/*`` の後）。閉じていなければファイルの終わり。"""
    depth = 1
    search = _COMMENT_MARK.search
    while depth:
        mark = search(text, pos)
        if mark is None:
            return len(text)
        depth += 1 if mark.group() == "/*" else -1
        pos = mark.end()
    return pos


def rust_tests(text: str) -> list[RustTest]:
    """テストの関数を出てきた順に返す。先頭の BOM は字句では空白でないので除く。"""
    tokens = tokenize(text.removeprefix("﻿"))
    found: list[RustTest] = []
    index = 0
    count = len(tokens)
    while index < count:
        if tokens[index] != "#" or index + 1 >= count or tokens[index + 1] not in ("[", "!"):
            index += 1
            continue
        attrs, after = _read_attributes(tokens, index)
        if after == index:  # `#` `!` の後が `[` でない（属性ではない）
            index += 1
            continue
        index = _skip_visibility_and_qualifiers(tokens, after)
        if attrs and index + 1 < count and tokens[index] == "fn" and _IDENT.fullmatch(tokens[index + 1]):
            name = tokens[index + 1].removeprefix("r#")
            index += 2
            if any(_is_test(attr) for attr in attrs):
                # 本体の先頭の内側の属性（`{ #![should_panic] … }`）も、rustc はその関数に付ける
                body_attrs, index = _body_attributes(tokens, index)
                attrs = attrs + body_attrs
                found.append(
                    RustTest(
                        name=name,
                        affects_result=any(_affects_result(attr) for attr in attrs),
                        surely_ignored=any(_is_plain_ignore(attr) for attr in attrs),
                    )
                )
    return found


def _read_attributes(tokens: Sequence[str], index: int) -> tuple[list[list[str]], int]:
    """``#[...]`` と ``#![...]`` の並びを読む。外側の属性の中身（``[`` と ``]`` の間の字句）と、並びの後の位置を返す。"""
    attrs: list[list[str]] = []
    count = len(tokens)
    while index < count and tokens[index] == "#":
        inner = index + 1 < count and tokens[index + 1] == "!"
        opening = index + (2 if inner else 1)
        if opening >= count or tokens[opening] != "[":
            break
        closing = _matching(tokens, opening, "[", "]")
        if not inner:
            attrs.append(list(tokens[opening + 1 : closing]))
        index = closing + 1
    return attrs, index


def _body_attributes(tokens: Sequence[str], index: int) -> tuple[list[list[str]], int]:
    """``fn 名前`` の後（``index``）から本体の ``{`` を探し、その直後の内側の属性 ``#![...]`` の中身と、読み続ける位置を返す。

    本体の ``{`` は、``(``・``[`` の外で、``<`` と ``>`` の深さ（``->`` の ``>`` は数えない）が 0 のところで最初に出てくる ``{``。
    ``<…>`` の中の ``{…}`` は、戻り値の型や ``where`` 句にある const の引数（``-> R<{ 1 + 1 }>``、``where R<{ 1 + 1 }>: Sized``）として
    対応する ``}`` まで丸ごと飛ばす（中の比べる ``<`` を数えないため。コードレビューの再レビュー MED-1、spec-reviewer の 7 回目 LOW-1・LOW-2）。
    型の位置の波かっこのマクロ（``-> m!{}``、``where m!{}: Sized``。識別子 ``!`` ``{`` の形）も同じく飛ばす（spec-reviewer の 8 回目 LOW-1。
    never 型の ``-> ! {`` は ``!`` の前が ``>`` なので本体）。本体の ``{`` より前に、``(``・``[`` の外で ``;`` が来れば本体は無い。

    読み続ける位置は、本体の ``{``、``;``、ファイルの終わりのどれか（主のループは署名をもう一度読まないので、テストの数の 2 乗の時間にならない。
    本体の見つからない壊れた入力では残りを読まず、その先のテストは削除に見える＝保守的な側）。
    """
    count = len(tokens)
    depth = 0  # ( と [ の深さ
    angle = 0  # ( と [ の外の < と > の深さ
    while index < count:
        token = tokens[index]
        if token in ("(", "["):
            depth += 1
        elif token in (")", "]"):
            depth -= 1
        elif depth <= 0:
            if token == "<":
                angle += 1
            elif token == ">" and tokens[index - 1] != "-":
                angle = max(angle - 1, 0)
            elif token == ";":
                return [], index
            elif token == "{":
                if angle == 0 and not (tokens[index - 1] == "!" and _IDENT.fullmatch(tokens[index - 2])):
                    break
                index = _matching(tokens, index, "{", "}")
        index += 1
    else:
        return [], count
    body = index
    attrs: list[list[str]] = []
    index += 1
    while index + 2 < count and tokens[index] == "#" and tokens[index + 1] == "!" and tokens[index + 2] == "[":
        closing = _matching(tokens, index + 2, "[", "]")
        attrs.append(list(tokens[index + 3 : closing]))
        index = closing + 1
    return attrs, body


def _matching(tokens: Sequence[str], opening: int, left: str, right: str) -> int:
    """``tokens[opening]``（``left``）に対応する ``right`` の位置。閉じていなければ最後の位置。"""
    depth = 0
    for index in range(opening, len(tokens)):
        if tokens[index] == left:
            depth += 1
        elif tokens[index] == right:
            depth -= 1
            if depth == 0:
                return index
    return len(tokens) - 1


def _skip_visibility_and_qualifiers(tokens: Sequence[str], index: int) -> int:
    count = len(tokens)
    while index < count:
        token = tokens[index]
        if token == "pub":
            index += 1
            if index < count and tokens[index] == "(":
                index = _matching(tokens, index, "(", ")") + 1
        elif token in _QUALIFIERS:
            index += 1
        elif token == "extern":
            index += 1
            if index < count and tokens[index] == LITERAL:
                index += 1
        else:
            break
    return index


def _attr_path(attr: Sequence[str]) -> tuple[list[str], int]:
    """属性の先頭のパス（``a::b::c``）と、パスの後の位置。raw 識別子の ``r#`` は外す（rustc は ``#[r#ignore]`` も ``ignore`` と読む）。"""
    path: list[str] = []
    index = 0
    while index < len(attr) and _IDENT.fullmatch(attr[index]):
        path.append(attr[index].removeprefix("r#"))
        index += 1
        if index < len(attr) and attr[index] == "::":
            index += 1
            continue
        break
    return path, index


def _is_test(attr: Sequence[str]) -> bool:
    """パスの最後が ``test`` で、その後に何も無いか ``(`` が続く（``#[test]``、``#[tokio::test]``）。``cfg_attr(…, test)`` は数えない。"""
    path, after = _attr_path(attr)
    return bool(path) and path[-1] == "test" and (after == len(attr) or attr[after] == "(")


def _is_plain_ignore(attr: Sequence[str]) -> bool:
    path, after = _attr_path(attr)
    return path == ["ignore"] and (after == len(attr) or attr[after] in ("=", "("))


def _affects_result(attr: Sequence[str]) -> bool:
    path, _ = _attr_path(attr)
    if _is_plain_ignore(attr) or path in (["cfg"], ["should_panic"]):
        return True
    if path != ["cfg_attr"]:
        return False
    # cfg_attr の中の ignore・should_panic・cfg（cfg_attr(…, cfg(…)) はテストを消す）。入れ子の cfg_attr も中の字句で見る
    words = {token.removeprefix("r#") for token in attr[1:]}
    return bool(words & {"ignore", "should_panic", "cfg"})


@dataclass
class _Tally:
    total: int = 0
    affects_result: int = 0
    running: int = 0
    paths: set[str] = field(default_factory=set[str])


def _tally(tests: Iterable[tuple[str, RustTest]]) -> dict[str, _Tally]:
    tallies: dict[str, _Tally] = {}
    for path, test in tests:
        tally = tallies.setdefault(test.name, _Tally())
        tally.total += 1
        tally.affects_result += test.affects_result
        tally.running += not test.surely_ignored
        tally.paths.add(path)
    return tallies


def compare_tests(base: Iterable[tuple[str, RustTest]], candidate: Iterable[tuple[str, RustTest]]) -> list[Finding]:
    """変更された ``.rs`` ファイルのテストを、基準の側と候補の側で名前ごとに数えて比べる（T1、T2、R4）。

    ``path`` は、その名前のテストがあった基準の側のファイル（無ければ候補の側のファイル）のうち、パスの順で最初のもの。
    """
    before = _tally(base)
    after = _tally(candidate)
    findings: list[Finding] = []
    empty = _Tally()
    for name in sorted(before.keys() | after.keys()):
        old = before.get(name, empty)
        new = after.get(name, empty)
        path = min(old.paths or new.paths)
        if new.total < old.total:
            findings.append(finding("T1", path, f"テスト {name} が {old.total} 件から {new.total} 件に減りました"))
        if new.affects_result > old.affects_result:
            findings.append(
                finding(
                    "T2",
                    path,
                    f"テスト {name} の合否を変える属性（ignore、cfg、should_panic）の付いたものが "
                    f"{old.affects_result} 件から {new.affects_result} 件に増えました",
                )
            )
        if name.startswith(_BOOTSTRAP_PREFIX) and new.running > old.running:
            findings.append(
                finding(
                    "R4",
                    path,
                    f"テスト {name} の実行の対象（素の #[ignore] の無いもの）が {old.running} 件から {new.running} 件に増えました"
                    "（メモリを使い果たし得るので、メモリの上限を付ける v0.7.0 まで却下）",
                )
            )
    return findings
