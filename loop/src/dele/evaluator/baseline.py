"""評価の基準（``baseline.toml``）の読み込み。

基準は評価器のパッケージの中に置き、``importlib.resources`` で読む。
基準の一覧（テスト名、無視されたテスト名、``.fav`` のテスト名）は、評価器のチェックアウトのルートからの相対パスで指す
（v0.2.0 の spec §5、v0.3.0 の spec 決めること 9）。
どれも評価器のチェックアウトのものだけを使い、候補の作業ツリーにある同じ名前のファイルは読まない（v0.2.0 の spec 決めること 2 の 1）。

既知の失敗は ``reason`` と ``review_at``（見直す dele の版）の表にする。評価器の版が ``review_at`` 以上なら誤り（v0.3.0 の spec 決めること 8）。
"""

import json
import re
import tomllib
from collections.abc import Mapping
from dataclasses import dataclass
from importlib.resources import files
from pathlib import Path, PurePosixPath
from typing import cast

from dele import __version__
from dele.errors import ConfigError
from dele.evaluator.model import GateId

PACKAGED_NAME = "baseline.toml"

_UTF8_BOM = b"\xef\xbb\xbf"
_TOP_KEYS = frozenset({"baseline", "known_failures", "g5", "g8"})
_BASELINE_KEYS = frozenset({"name", "commit", "test_names", "ignored_test_names", "fav_test_names"})
_KNOWN_FAILURE_KEYS = frozenset({"reason", "review_at"})
_RELEASE = re.compile(r"(\d+)\.(\d+)\.(\d+)")
_G5_KEYS = frozenset({"known_errors"})
_G8_KEYS = frozenset({"generated", "known_issues"})
_ERROR_CODE = re.compile(r"E\d{4}")
_COMMIT = re.compile(r"[0-9a-f]{40}")
# 既知の失敗にできないゲート。G1 は G5・G6 の前提（既知の失敗にすると G5・G6 が skipped になる）、
# G8 は他のゲートの前後を比べる役目
_NOT_KNOWN_FAILURE = frozenset({GateId.G1, GateId.G8})


# ADR-006 の監視対象。失敗を免除しない。
WATCHED_TESTS = (
    "driver::v9120_tests::impl_keyword_does_not_cause_parse_error",
    "driver::v9120_tests::interface_keyword_does_not_cause_parse_error",
    "driver::v100300_tests::docker_compose_uses_json_server",
    "driver::v12600_tests::inject_postgres_config_sets_pgsslmode",
    "driver::v12600_tests::postgres_sslmode_default_is_prefer",
)


@dataclass(frozen=True)
class KnownFailure:
    """基準で既知の失敗。``review_at`` は見直す dele の版（``X.Y.Z``）。"""

    reason: str
    review_at: str


@dataclass(frozen=True)
class Baseline:
    """評価の基準。``fav_test_names`` は ``.fav`` のファイル（``self/checker.fav`` など）から、テスト名の並び（重複を含む）への表。"""

    name: str
    commit: str
    test_names_path: Path
    test_names: frozenset[str]
    ignored_test_names_path: Path
    ignored_test_names: frozenset[str]
    fav_test_names_path: Path
    fav_test_names: Mapping[str, tuple[str, ...]]
    known_failures: Mapping[GateId, KnownFailure]
    g5_known_errors: Mapping[str, int]
    g8_generated: tuple[str, ...]
    g8_known_issues: tuple[str, ...]


def packaged_baseline_path() -> Path:
    """パッケージに同梱した ``baseline.toml`` の場所（評価器のチェックアウトの中）。"""
    return Path(str(files("dele.evaluator").joinpath(PACKAGED_NAME)))


def load_baseline(evaluator_root: Path, *, toml_text: str | None = None, version: str = __version__) -> Baseline:
    """基準を読んで検証する。``toml_text`` を省略すると同梱の ``baseline.toml`` を読む。

    ``version`` は既知の失敗の見直しの時期と比べる評価器の版（テストで差し替える）。誤りは :class:`ConfigError`。
    """
    where = PACKAGED_NAME
    if toml_text is None:
        toml_text = _decode(files("dele.evaluator").joinpath(PACKAGED_NAME).read_bytes(), where=where)
    try:
        document = tomllib.loads(toml_text)
    except tomllib.TOMLDecodeError as error:
        raise ConfigError(f"{where} を TOML として読めません: {error}") from error

    top = _table(cast(object, document), keys=_TOP_KEYS, where=where)
    baseline = _table(top.get("baseline"), keys=_BASELINE_KEYS, where=f"{where} の [baseline]", required=True)
    name = _text(baseline.get("name"), where=f"{where} の baseline.name")
    commit = _text(baseline.get("commit"), where=f"{where} の baseline.commit")
    if not _COMMIT.fullmatch(commit):
        raise ConfigError(f"{where} の baseline.commit は 40 桁の小文字の 16 進数にしてください: {commit!r}")
    names_path = _list_path(evaluator_root, baseline, "test_names", where=where)
    ignored_path = _list_path(evaluator_root, baseline, "ignored_test_names", where=where)
    fav_path = _list_path(evaluator_root, baseline, "fav_test_names", where=where)

    known_failures: dict[GateId, KnownFailure] = {}
    for key, value in _table(top.get("known_failures"), keys=None, where=f"{where} の [known_failures]").items():
        try:
            gate = GateId(key)
        except ValueError as error:
            raise ConfigError(f"{where} の known_failures に知らないゲートがあります: {key!r}") from error
        if gate in _NOT_KNOWN_FAILURE:
            raise ConfigError(f"{where}: {gate} は既知の失敗にできません")
        known_failures[gate] = _known_failure(key, value, version=version, where=where)

    g5 = _table(top.get("g5"), keys=_G5_KEYS, where=f"{where} の [g5]")
    known_errors: dict[str, int] = {}
    for code, limit in _table(g5.get("known_errors"), keys=None, where=f"{where} の [g5.known_errors]").items():
        if not _ERROR_CODE.fullmatch(code):
            raise ConfigError(f"{where} の g5.known_errors のキーは E と 4 桁の数字にしてください: {code!r}")
        if not isinstance(limit, int) or isinstance(limit, bool) or limit < 0:
            raise ConfigError(f"{where} の g5.known_errors.{code} は 0 以上の整数にしてください")
        known_errors[code] = limit

    g8 = _table(top.get("g8"), keys=_G8_KEYS, where=f"{where} の [g8]")
    generated = _patterns(g8.get("generated"), where=f"{where} の g8.generated")
    known_issues = _patterns(g8.get("known_issues"), where=f"{where} の g8.known_issues")

    return Baseline(
        name=name,
        commit=commit,
        test_names_path=names_path,
        test_names=_read_test_names(names_path, allow_empty=False),
        ignored_test_names_path=ignored_path,
        ignored_test_names=_read_test_names(ignored_path, allow_empty=True),
        fav_test_names_path=fav_path,
        fav_test_names=_read_fav_test_names(fav_path),
        known_failures=known_failures,
        g5_known_errors=known_errors,
        g8_generated=generated,
        g8_known_issues=known_issues,
    )


def _known_failure(key: str, value: object, *, version: str, where: str) -> KnownFailure:
    name = f"{where} の known_failures.{key}"
    if isinstance(value, str):
        raise ConfigError(f"{name} は reason と review_at の表にしてください（v0.3.0 から、理由だけの文字列の形は使えません）")
    table = _table(value, keys=_KNOWN_FAILURE_KEYS, where=name, required=True)
    reason = _text(table.get("reason"), where=f"{name}.reason")
    review_at = _text(table.get("review_at"), where=f"{name}.review_at")
    if not _RELEASE.fullmatch(review_at):
        raise ConfigError(f"{name}.review_at は X.Y.Z の形の dele の版にしてください: {review_at!r}")
    if _release(version) >= _release(review_at):
        raise ConfigError(f"既知の失敗 {key} の見直しの時期（dele {review_at}）です。baseline.toml を見直してください（{reason}）")
    return KnownFailure(reason=reason, review_at=review_at)


def _release(version: str) -> tuple[int, int, int]:
    """``X.Y.Z``（後ろに何か付いていてもよい）を数の組にする。"""
    found = _RELEASE.match(version)
    if found is None:
        raise ConfigError(f"評価器の版を読めません: {version!r}")
    return (int(found.group(1)), int(found.group(2)), int(found.group(3)))


def _list_path(root: Path, baseline: Mapping[str, object], key: str, *, where: str) -> Path:
    return _inside(root, _text(baseline.get(key), where=f"{where} の baseline.{key}"), where=f"{where} の baseline.{key}")


def _decode(data: bytes, *, where: str) -> str:
    if data.startswith(_UTF8_BOM):
        raise ConfigError(f"{where} が BOM 付きです。BOM なしの UTF-8 で保存してください")
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError as error:
        raise ConfigError(f"{where} が UTF-8 ではありません") from error


def _table(value: object, *, keys: frozenset[str] | None, where: str, required: bool = False) -> dict[str, object]:
    """表を取り出す。``keys`` を渡すと、それ以外のキーを誤りにする。無ければ空の表（``required`` なら誤り）。"""
    if value is None:
        if required:
            raise ConfigError(f"{where} がありません")
        return {}
    if not isinstance(value, dict):
        raise ConfigError(f"{where} は表でなければなりません")
    table = cast(dict[str, object], value)
    if keys is not None:
        unknown = sorted(set(table) - keys)
        if unknown:
            raise ConfigError(f"{where} に知らないキーがあります: {', '.join(repr(key) for key in unknown)}")
    return table


def _text(value: object, *, where: str) -> str:
    if not isinstance(value, str) or value == "":
        raise ConfigError(f"{where} は空でない文字列にしてください")
    return value


def _patterns(value: object, *, where: str) -> tuple[str, ...]:
    if value is None:
        return ()
    if not isinstance(value, list):
        raise ConfigError(f"{where} は文字列の配列にしてください")
    patterns: list[str] = []
    for item in cast(list[object], value):
        pattern = _text(item, where=where)
        _check_relative_posix(pattern, where=where)
        patterns.append(pattern)
    return tuple(patterns)


def _check_relative_posix(text: str, *, where: str) -> None:
    """``/`` 区切りの相対パスであること（``..``、``\\``、先頭の ``/``、ドライブを拒否）。"""
    path = PurePosixPath(text)
    if "\\" in text or ":" in text or path.is_absolute() or ".." in path.parts or "." in text.split("/"):
        raise ConfigError(f"{where}: / 区切りの相対パスにしてください（.. や \\ やドライブは使えません）: {text!r}")


def _inside(root: Path, relative: str, *, where: str) -> Path:
    """``root`` からの相対パスを、``root`` の中に限って絶対パスにする。"""
    _check_relative_posix(relative, where=where)
    resolved_root = root.resolve()
    path = (resolved_root / relative).resolve()
    if not path.is_relative_to(resolved_root):
        raise ConfigError(f"{where} が評価器のチェックアウトの外を指しています: {relative!r}")
    return path


def _read_bytes(path: Path, *, where: str) -> bytes:
    try:
        return path.read_bytes()
    except OSError as error:
        raise ConfigError(f"{where}を読めません: {error.strerror or error}") from error


def _read_test_names(path: Path, *, allow_empty: bool) -> frozenset[str]:
    """1 行に 1 つの名前の一覧。無視されたテスト名の一覧は空でもよい（``allow_empty``）。"""
    where = f"基準のテスト名の一覧（{path}）"
    lines = _decode(_read_bytes(path, where=where), where=where).splitlines()
    if not lines and not allow_empty:
        raise ConfigError(f"{where}が空です")
    names: set[str] = set()
    for number, line in enumerate(lines, start=1):
        if line == "" or line != line.strip():
            raise ConfigError(f"{where}の {number} 行目が空か、前後に空白があります")
        if line in names:
            raise ConfigError(f"{where}の {number} 行目が重複しています: {line!r}")
        names.add(line)
    return frozenset(names)


def _read_fav_test_names(path: Path) -> dict[str, tuple[str, ...]]:
    """``.fav`` のテスト名の一覧（JSON。ファイルの名前から、名前の配列への表。配列は空でもよく、要素は空でない文字列）。"""
    where = f"基準の .fav のテスト名の一覧（{path}）"
    text = _decode(_read_bytes(path, where=where), where=where)
    try:
        document = cast(object, json.loads(text, object_pairs_hook=_no_duplicate_keys))
    except (json.JSONDecodeError, ValueError) as error:
        raise ConfigError(f"{where}を JSON として読めません: {error}") from error
    if not isinstance(document, dict) or not document:
        raise ConfigError(f"{where}は、ファイルの名前から名前の配列への空でない表にしてください")
    result: dict[str, tuple[str, ...]] = {}
    for file, names in cast(dict[str, object], document).items():
        _check_relative_posix(file, where=f"{where}のキー")
        if not isinstance(names, list):
            raise ConfigError(f"{where}の {file!r} は名前の配列にしてください")
        items = cast(list[object], names)
        if not all(isinstance(name, str) and name != "" for name in items):
            raise ConfigError(f"{where}の {file!r} の要素は空でない文字列にしてください")
        result[file] = tuple(cast(list[str], items))
    return result


def _no_duplicate_keys(pairs: list[tuple[str, object]]) -> dict[str, object]:
    keys = [key for key, _ in pairs]
    duplicates = sorted({key for key in keys if keys.count(key) > 1})
    if duplicates:
        raise ValueError(f"キーが重複しています: {', '.join(duplicates)}")
    return dict(pairs)
