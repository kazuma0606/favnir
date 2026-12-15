"""評価の基準（``baseline.toml``）の読み込み。

基準は評価器のパッケージの中に置き、``importlib.resources`` で読む。
基準のテスト名の一覧は、評価器のチェックアウトのルートからの相対パスで指す（spec §5）。
どちらも評価器のチェックアウトのものだけを使い、候補の作業ツリーにある同じ名前のファイルは読まない（spec 決めること 2 の 1）。
"""

import re
import tomllib
from collections.abc import Mapping
from dataclasses import dataclass
from importlib.resources import files
from pathlib import Path, PurePosixPath
from typing import cast

from dele.errors import ConfigError
from dele.evaluator.model import GateId

PACKAGED_NAME = "baseline.toml"

_UTF8_BOM = b"\xef\xbb\xbf"
_TOP_KEYS = frozenset({"baseline", "known_failures", "g5", "g8"})
_BASELINE_KEYS = frozenset({"name", "commit", "test_names"})
_G5_KEYS = frozenset({"known_errors"})
_G8_KEYS = frozenset({"generated", "known_issues"})
_ERROR_CODE = re.compile(r"E\d{4}")
_COMMIT = re.compile(r"[0-9a-f]{40}")
# 既知の失敗にできないゲート。G1 は G5・G6 の前提（既知の失敗にすると G5・G6 が skipped になる）、
# G8 は他のゲートの前後を比べる役目
_NOT_KNOWN_FAILURE = frozenset({GateId.G1, GateId.G8})


@dataclass(frozen=True)
class Baseline:
    """評価の基準。"""

    name: str
    commit: str
    test_names_path: Path
    test_names: frozenset[str]
    known_failures: Mapping[GateId, str]
    g5_known_errors: Mapping[str, int]
    g8_generated: tuple[str, ...]
    g8_known_issues: tuple[str, ...]


def packaged_baseline_path() -> Path:
    """パッケージに同梱した ``baseline.toml`` の場所（評価器のチェックアウトの中）。"""
    return Path(str(files("dele.evaluator").joinpath(PACKAGED_NAME)))


def load_baseline(evaluator_root: Path, *, toml_text: str | None = None) -> Baseline:
    """基準を読んで検証する。``toml_text`` を省略すると同梱の ``baseline.toml`` を読む。

    誤りは :class:`ConfigError`。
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
    names_path = _inside(
        evaluator_root, _text(baseline.get("test_names"), where=f"{where} の baseline.test_names"), where=where
    )

    known_failures: dict[GateId, str] = {}
    for key, value in _table(top.get("known_failures"), keys=None, where=f"{where} の [known_failures]").items():
        try:
            gate = GateId(key)
        except ValueError as error:
            raise ConfigError(f"{where} の known_failures に知らないゲートがあります: {key!r}") from error
        if gate in _NOT_KNOWN_FAILURE:
            raise ConfigError(f"{where}: {gate} は既知の失敗にできません")
        known_failures[gate] = _text(value, where=f"{where} の known_failures.{key}")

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
        test_names=_read_test_names(names_path),
        known_failures=known_failures,
        g5_known_errors=known_errors,
        g8_generated=generated,
        g8_known_issues=known_issues,
    )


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
    _check_relative_posix(relative, where=f"{where} の baseline.test_names")
    resolved_root = root.resolve()
    path = (resolved_root / relative).resolve()
    if not path.is_relative_to(resolved_root):
        raise ConfigError(f"{where} の baseline.test_names が評価器のチェックアウトの外を指しています: {relative!r}")
    return path


def _read_test_names(path: Path) -> frozenset[str]:
    where = f"基準のテスト名の一覧（{path}）"
    try:
        data = path.read_bytes()
    except OSError as error:
        raise ConfigError(f"{where}を読めません: {error.strerror or error}") from error
    lines = _decode(data, where=where).splitlines()
    if not lines:
        raise ConfigError(f"{where}が空です")
    names: set[str] = set()
    for number, line in enumerate(lines, start=1):
        if line == "" or line != line.strip():
            raise ConfigError(f"{where}の {number} 行目が空か、前後に空白があります")
        if line in names:
            raise ConfigError(f"{where}の {number} 行目が重複しています: {line!r}")
        names.add(line)
    return frozenset(names)
