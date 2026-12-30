"""``Cargo.toml``・``Cargo.lock``・cargo の設定ファイルの読み取りと比べ方（v0.3.0 の spec 決めること 4、v0.3.1 の spec 決めること 2〜5）。

依存は、リポジトリ全体でパッケージ名ごとに集めて比べる（依存を別の表や別のクレートへ動かしても変更にならない）。
``[features]``、``package.build``、``[patch]``・``[replace]``、ターゲットの表・``package.auto*``・``[lints]``・``rust-version``・``edition``・
``[workspace]`` の表の有無とメンバーの指定・``package.workspace``・``[profile]`` の確かめの項目・外を指すパスは、同じパスの ``Cargo.toml`` どうしで比べる。
``Cargo.toml`` の追加と削除は R7（クレートと workspace の形が変わり、G1〜G3 が ``--locked`` で使う ``Cargo.lock`` が評価器の数えるものから外れ得る）。
候補の側の読めない ``Cargo.toml`` は R6 にし、その ``Cargo.toml`` のほかの比べ方は飛ばす。基準の側の読めないものは判定できない（:class:`PrecheckError`）。
"""

import json
import posixpath
import re
import tomllib
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import date, datetime, time
from typing import cast

from dele.precheck.model import Finding, PrecheckError, finding

# 1 ファイルの大きさの上限（v0.3.0 の決めること 3・4）
MAX_FILE_BYTES = 32 * 1024 * 1024
# 入れ子の深さの上限。cargo の書く Cargo.toml・Cargo.lock・設定ファイルは数段で、深いものは比べる処理（==、json.dumps、再帰）を
# 使い果たし得る。整数は cargo の TOML と同じく 64 ビット（v0.3.1 のコードレビュー MED-1）
MAX_DEPTH = 64
_I64 = range(-(2**63), 2**63)

_DEPENDENCY_TABLES = ("dependencies", "dev-dependencies", "build-dependencies", "dev_dependencies", "build_dependencies")
_SOURCE_KEYS = ("git", "branch", "tag", "rev", "registry", "registry-index")
# 取得元のうちリポジトリの外のもの（R3）。外を指す path は path-outside にする
_REMOTE_KEYS = frozenset({*_SOURCE_KEYS, "path-outside"})
_TARGET_TABLES = ("lib", "bin", "test", "bench", "example")
# ターゲットの項目のうち R7 で見るもの。doctest は N5（doctest の名前は #[test] の関数では偽れない）。
# edition は、下げると lint の既定が弱まる（例: unsafe_op_in_unsafe_fn は 2024 で warn、2021 で allow）ので R7
_TARGET_SENSITIVE = ("test", "harness", "required-features", "edition")
_AUTO_KEYS = ("autolib", "autobins", "autotests", "autobenches", "autoexamples")
_WORKSPACE_KEYS = ("lints", "members", "default-members", "exclude")
_WORKSPACE_PATHS = ("members", "default-members", "exclude")
_PROFILE_CHECKS = ("debug-assertions", "overflow-checks")
# cargo の書く Cargo.lock の上の階層のキー。古い [root] は cargo が package の先頭として読むので、行の数え方とずれる（コードレビュー MED-2）
_LOCK_KEYS = frozenset({"version", "package", "metadata", "patch"})
# 基準の Cargo.lock の crates.io のパッケージの source（決めること 3）
_CRATES_IO_SOURCES = frozenset({"registry+https://github.com/rust-lang/crates.io-index", "sparse+https://index.crates.io/"})
_VERSION = re.compile(r"(\d+)(?:\.(\d+))?(?:\.(\d+))?")
_BARE_KEY = re.compile(r"[A-Za-z0-9_-]+")

# [workspace] の表の有無（表を足すと、下のディレクトリのクレートがその workspace の Cargo.lock を使い得る）
_WORKSPACE_TABLE = "workspace.table"
# 同じパスの Cargo.toml どうしで比べる項目の規則。ここに無い項目は N5（ターゲットの表、workspace の members・exclude）。
# [workspace] の表の有無と package.workspace は、クレートの使う Cargo.lock を変え得るので R7（v0.3.1 の spec-reviewer 4 回目の HIGH-1）
_PER_PATH_RULES = {
    "features": "N2",
    "package.build": "N4",
    "patch": "R3",
    "replace": "R3",
    "lints": "R7",
    "workspace.lints": "R7",
    "workspace.default-members": "R7",
    _WORKSPACE_TABLE: "R7",
    "package.workspace": "R7",
    "package.rust-version": "R7",
    "workspace.package.rust-version": "R7",
    "package.edition": "R7",
    "workspace.package.edition": "R7",
    "targets.sensitive": "R7",
    "profile.checks": "R7",
    **{f"package.{key}": "R7" for key in _AUTO_KEYS},
}
# 集合で持つ項目の名前（内容の文に、足したものと消したものを書く）
_SET_LABELS = {
    "targets.sensitive": "ターゲットの test・harness・required-features・edition",
    "profile.checks": "[profile] の debug-assertions・overflow-checks",
}
_OUTSIDE = "paths.outside"
_NON_RUST = "paths.non_rust"
_LISTED = 5


class ManifestError(Exception):
    """``Cargo.toml``・``Cargo.lock``・cargo の設定ファイルを読めない（TOML の誤り、形の誤り）。"""


@dataclass(frozen=True)
class Dependency:
    """1 つの依存。``source`` は取得元の (キー, 値) の組。空ならレジストリの既定。

    ``path`` はリポジトリのルートからの相対パス。リポジトリの外を指すものは ``path-outside`` で、値は書かれたまま。
    """

    package: str
    version: str | None
    source: tuple[tuple[str, str], ...]
    optional: bool


@dataclass(frozen=True)
class Manifest:
    """読んだ ``Cargo.toml``。``path`` はリポジトリのルートからの相対パス（``/`` 区切り）。

    ``build_script`` はビルドスクリプトのパス（``[package]`` が無いか ``build = false`` なら ``None``）。
    ``per_path`` は同じパスどうしで比べる項目（無いものは入れない）。
    """

    path: str
    dependencies: tuple[Dependency, ...]
    build_script: str | None
    per_path: Mapping[str, object]


def compat_key(version: str | None) -> str:
    """版の指定の互換の区分（左から最初の 0 でない部分まで）。版が無い（``*``）なら ``"*"``、指定が無ければ ``""``。

    演算子は見ず、範囲は最初の版だけを見る（v0.3.0 の決めること 4 の限界）。
    """
    if version is None:
        return ""
    found = _VERSION.search(version)
    if found is None:
        return "*"
    key: list[str] = []
    for part in found.groups():
        if part is None:
            break
        # int にしない（桁の非常に多い数で Python の上限の誤りになるため）。先頭の 0 を落として比べる
        number = part.lstrip("0") or "0"
        key.append(number)
        if number != "0":
            break
    return ".".join(key)


def load_cargo_toml(data: bytes) -> dict[str, object]:
    if len(data) > MAX_FILE_BYTES:
        raise ManifestError(f"{MAX_FILE_BYTES // (1024 * 1024)} MiB を超えています")
    try:
        document = cast(dict[str, object], tomllib.loads(data.decode("utf-8")))
    except UnicodeDecodeError as error:
        raise ManifestError("UTF-8 ではありません") from error
    except tomllib.TOMLDecodeError as error:
        raise ManifestError(f"TOML として読めません: {error}") from error
    except (ValueError, RecursionError) as error:
        # tomllib の上限（整数の桁の上限、配列とインラインの表の入れ子）。TOMLDecodeError は ValueError の子なので後に置く
        raise ManifestError(f"TOML として読めません（{type(error).__name__}）: {error}") from error
    _check_values(document)
    return document


def _check_values(document: dict[str, object]) -> None:
    """入れ子の深さと整数の範囲を、再帰せずに確かめる。外れれば :class:`ManifestError`。"""
    stack: list[tuple[object, int]] = [(document, 0)]
    while stack:
        value, depth = stack.pop()
        if isinstance(value, dict | list):
            if depth >= MAX_DEPTH:
                raise ManifestError(f"表や配列の入れ子が {MAX_DEPTH} 段に達しています（{MAX_DEPTH - 1} 段まで）")
            items = cast(dict[str, object], value).values() if isinstance(value, dict) else cast(list[object], value)
            stack.extend((item, depth + 1) for item in items)
        elif isinstance(value, int) and not isinstance(value, bool) and value not in _I64:
            raise ManifestError("整数が 64 ビットの範囲の外です")


def _same(old: object, new: object) -> bool:
    """``per_path`` の値が同じか。集合（パスと名前の組）は要素で、ほかは TOML の形で比べる
    （== だと nan が自分と違い、true と 1 が同じになる。コードレビュー 2 回目の LOW-5）。
    """
    if isinstance(old, frozenset) or isinstance(new, frozenset):
        return old == new
    return canonical_toml(old) == canonical_toml(new)


def canonical_toml(value: object) -> str:
    """値を比べるための文字列（``true`` と ``1``、``1.0`` と ``1`` を区別する。日時は型の名前を付ける）。"""

    def tagged(item: object) -> object:
        if isinstance(item, datetime | date | time):
            return {"$toml": type(item).__name__, "value": item.isoformat()}
        raise TypeError(type(item).__name__)

    return json.dumps(value, sort_keys=True, ensure_ascii=False, default=tagged)


def parse_manifest(path: str, data: bytes) -> Manifest:
    """``Cargo.toml`` を読む。誤りは :class:`ManifestError`。"""
    document = load_cargo_toml(data)
    directory = posixpath.dirname(path)
    # [project] は [package] の古い別名（edition 2021 までのパッケージなら cargo は非推奨の警告を出して読む。edition 2024 では誤り）。
    # 両方あれば、どちらを読むか決めないので読み取れないもの
    if "project" in document and "package" in document:
        raise ManifestError("[package] と [project] の両方があります")
    has_package = "package" in document or "project" in document
    package = _table(document.get("package", document.get("project")), "[package]")
    workspace = _table(document.get("workspace"), "[workspace]")
    workspace_package = _table(workspace.get("package"), "[workspace.package]")
    targets, sensitive, target_paths, non_rust = _targets(document, directory)

    items: dict[str, object] = {key: document.get(key) for key in ("features", "patch", "replace", "lints")}
    items.update(targets)
    items.update((f"workspace.{key}", workspace.get(key)) for key in _WORKSPACE_KEYS)
    items.update((f"package.{key}", package.get(key)) for key in (*_AUTO_KEYS, "build", "workspace", "rust-version", "edition"))
    items.update((f"workspace.package.{key}", workspace_package.get(key)) for key in ("rust-version", "edition"))
    items[_WORKSPACE_TABLE] = True if "workspace" in document else None
    items["targets.sensitive"] = sensitive
    items["profile.checks"] = _profile_checks(document)
    items[_OUTSIDE] = frozenset(target_paths) | _other_outside_paths(package, workspace, directory)
    items[_NON_RUST] = frozenset(non_rust)
    # 無いものと空の表は同じ扱い（空の [features] を足しても変更にしない）。空の配列を無いものと同じに扱うのはターゲットの表だけ
    # （workspace の default-members = [] などは、空でも指定すれば意味が変わり得る）
    per_path = {
        key: value
        for key, value in items.items()
        if value is not None and value != {} and value != frozenset() and not (value == [] and key in _TARGET_TABLES)
    }
    return Manifest(
        path=path,
        dependencies=tuple(_dependencies(document, workspace, directory)),
        build_script=_build_script(has_package, package, directory),
        per_path=per_path,
    )


def _table(value: object, where: str) -> dict[str, object]:
    if value is None:
        return {}
    if not isinstance(value, dict):
        raise ManifestError(f"{where} が表ではありません")
    return cast(dict[str, object], value)


def _targets(
    document: Mapping[str, object], directory: str
) -> tuple[dict[str, object], frozenset[tuple[str, str, str, str]], list[tuple[str, str]], list[tuple[str, str]]]:
    """ターゲットの表を読む（v0.3.1 の決めること 4）。

    返すもの: R7 のキーを除いたターゲットの表（N5 で比べる）、除いた (表の名前, ターゲット, キー, 値) の集合（R7）、
    外を指すターゲットの ``path`` の (場所, 値)（R3）、``.rs`` で終わらないターゲットの ``path`` の (場所, 値)（R7）。
    ターゲットは ``name``、無ければ ``path``、どちらも無ければ空で見分ける。
    """
    stripped: dict[str, object] = {}
    sensitive: set[tuple[str, str, str, str]] = set()
    outside: list[tuple[str, str]] = []
    non_rust: list[tuple[str, str]] = []
    for table in _TARGET_TABLES:
        value = document.get(table)
        if value is None:
            continue
        if table == "lib":
            entries = [_table(value, "[lib]")]
        elif isinstance(value, list):
            entries = [_table(item, f"[[{table}]] の要素") for item in cast(list[object], value)]
        else:
            raise ManifestError(f"[[{table}]] が表の配列ではありません")
        kept: list[dict[str, object]] = []
        for entry in entries:
            name = entry.get("name")
            target_path = entry.get("path")
            identity = name if isinstance(name, str) else target_path if isinstance(target_path, str) else ""
            sensitive.update((table, identity, key, canonical_toml(entry[key])) for key in _TARGET_SENSITIVE if key in entry)
            kept.append({key: item for key, item in entry.items() if key not in _TARGET_SENSITIVE})
            if isinstance(target_path, str) and _is_outside(directory, target_path):
                outside.append((f"{table}[{identity}].path", target_path))
            # rustc は拡張子を見ないが、事前検査のテストの走査（T1・T2・R4）は .rs のファイルだけを読む（コードレビュー LOW-2）
            if isinstance(target_path, str) and not target_path.casefold().endswith(".rs"):
                non_rust.append((f"{table}[{identity}].path", target_path))
        stripped[table] = kept[0] if table == "lib" else kept
    return stripped, frozenset(sensitive), outside, non_rust


def _profile_checks(document: Mapping[str, object]) -> frozenset[tuple[str, str, str]]:
    """``[profile]`` の中のどの深さでも、``debug-assertions``・``overflow-checks`` の (場所, キー, 値) の集合（R7）。"""
    found: set[tuple[str, str, str]] = set()

    def walk(table: Mapping[str, object], where: str) -> None:
        for key, value in table.items():
            if key in _PROFILE_CHECKS:
                found.add((where, key, canonical_toml(value)))
            elif isinstance(value, dict):
                walk(cast(dict[str, object], value), f"{where}.{_key_text(key)}")

    walk(_table(document.get("profile"), "[profile]"), "profile")
    return frozenset(found)


def _key_text(key: str) -> str:
    return key if _BARE_KEY.fullmatch(key) else json.dumps(key, ensure_ascii=False)


def _other_outside_paths(package: Mapping[str, object], workspace: Mapping[str, object], directory: str) -> frozenset[tuple[str, str]]:
    """``package.build``・``package.workspace``・``workspace.members``・``exclude``・``default-members`` のうち外を指すもの（R3）。"""
    found: set[tuple[str, str]] = set()
    for key in ("build", "workspace"):
        value = package.get(key)
        if isinstance(value, str) and _is_outside(directory, value):
            found.add((f"package.{key}", value))
    for key in _WORKSPACE_PATHS:
        value = workspace.get(key)
        if isinstance(value, list):
            found.update(
                (f"workspace.{key}", item) for item in cast(list[object], value) if isinstance(item, str) and _is_outside(directory, item)
            )
    return frozenset(found)


def _build_script(has_package: bool, package: Mapping[str, object], directory: str) -> str | None:
    if not has_package:
        return None
    build = package.get("build")
    if build is False:
        return None
    if build is None or build is True:
        return _join(directory, "build.rs")
    if isinstance(build, str):
        return _join(directory, build)
    raise ManifestError("package.build が文字列でも真偽値でもありません")


def _join(directory: str, relative: str) -> str:
    """``Cargo.toml`` のディレクトリと結合し、リポジトリのルートからの相対パスに直す。

    文字列だけで直し、ファイルシステムでは解決しない（リンクを辿らない）。リポジトリの外を指すものは ``..`` か ``../`` で始まる。
    """
    return posixpath.normpath(posixpath.join(directory, relative.replace("\\", "/")))


def _is_outside(directory: str, relative: str) -> bool:
    """リポジトリの外を指すパスか（v0.3.1 の決めること 4）。

    書かれた値が ``/`` か ``\\`` で始まる、``:`` を含む（ドライブや URL の形）、または ``Cargo.toml`` のディレクトリと結合して正規化した、
    リポジトリのルートからの相対パスが ``..`` そのものか ``../`` で始まるもの。
    """
    if relative.startswith(("/", "\\")) or ":" in relative:
        return True
    joined = _join(directory, relative)
    return joined == ".." or joined.startswith("../")


def _dependencies(document: Mapping[str, object], workspace: Mapping[str, object], directory: str) -> list[Dependency]:
    tables: list[tuple[str, object]] = [(name, document.get(name)) for name in _DEPENDENCY_TABLES]
    for condition, platform in _table(document.get("target"), "[target]").items():
        platform_table = _table(platform, f"[target.{condition}]")
        tables.extend((f"target.{condition}.{name}", platform_table.get(name)) for name in _DEPENDENCY_TABLES)
    tables.append(("workspace.dependencies", workspace.get("dependencies")))
    found: list[Dependency] = []
    for where, table in tables:
        for key, value in _table(table, f"[{where}]").items():
            found.append(_dependency(key, value, directory, where=f"[{where}] の {key}"))
    return found


def _dependency(key: str, value: object, directory: str, *, where: str) -> Dependency:
    if isinstance(value, str):
        return Dependency(package=key, version=value, source=(), optional=False)
    spec = _table(value, where)
    package = spec.get("package", key)
    version = spec.get("version")
    optional = spec.get("optional", False)
    if not isinstance(package, str) or not (version is None or isinstance(version, str)) or not isinstance(optional, bool):
        raise ManifestError(f"{where} の package・version・optional の形が違います")
    source: list[tuple[str, str]] = []
    for name in _SOURCE_KEYS:
        if name in spec:
            source.append((name, _string(spec[name], f"{where} の {name}")))
    if "path" in spec:
        relative = _string(spec["path"], f"{where} の path")
        if _is_outside(directory, relative):
            source.append(("path-outside", relative))
        else:
            source.append(("path", _join(directory, relative)))
    workspace = spec.get("workspace", False)
    if not isinstance(workspace, bool):
        raise ManifestError(f"{where} の workspace が真偽値ではありません")
    if workspace:
        source.append(("workspace", "true"))
    return Dependency(package=package, version=version, source=tuple(source), optional=optional)


def _string(value: object, where: str) -> str:
    if not isinstance(value, str):
        raise ManifestError(f"{where} が文字列ではありません")
    return value


@dataclass(frozen=True)
class Lock:
    """読んだ ``Cargo.lock``。

    ``names`` は ``source`` が crates.io の ``[[package]]`` の ``name`` の集合（v0.3.1 の決めること 3）。
    ``packages`` は TOML として読んだ ``package`` の数、``header_lines`` は前後の空白を除いて ``[[package]]`` だけの行の数
    （評価器の指標 ``crates`` の数え方。``dele.evaluator.metrics.count_packages`` と同じ）。cargo の書く ``Cargo.lock`` では同じ数になる。
    """

    names: frozenset[str]
    packages: int
    header_lines: int


def read_lock(data: bytes) -> Lock:
    """``Cargo.lock`` を読む。``package`` が無ければ空。誤りは :class:`ManifestError`。"""
    document = load_cargo_toml(data)
    unknown = sorted(document.keys() - _LOCK_KEYS)
    if unknown:
        raise ManifestError(f"cargo の書かない上の階層のキーがあります: {', '.join(unknown)}")
    header_lines = sum(1 for line in data.decode("utf-8").splitlines() if line.strip() == "[[package]]")
    packages = document.get("package")
    if packages is None:
        return Lock(names=frozenset(), packages=0, header_lines=header_lines)
    if not isinstance(packages, list):
        raise ManifestError("package が表の配列ではありません")
    names: set[str] = set()
    for item in cast(list[object], packages):
        entry = _table(item, "[[package]] の要素")
        name = entry.get("name")
        source = entry.get("source")
        if not isinstance(name, str) or not (source is None or isinstance(source, str)):
            raise ManifestError("[[package]] の name・source の形が違います")
        if source in _CRATES_IO_SOURCES:
            names.add(name)
    return Lock(names=frozenset(names), packages=len(cast(list[object], packages)), header_lines=header_lines)


@dataclass(frozen=True)
class ManifestComparison:
    """比べた結果。``build_scripts`` は、基準か候補のどちらかでビルドスクリプトであるファイルのパス。"""

    findings: tuple[Finding, ...]
    build_scripts: frozenset[str]


def compare_manifests(
    base: Mapping[str, bytes], candidate: Mapping[str, bytes], lock_names: frozenset[str] = frozenset()
) -> ManifestComparison:
    """基準と候補のすべての ``Cargo.toml``（パス → 中身）を比べる。``lock_names`` は基準の crates.io のパッケージ名。

    基準の側を読めなければ :class:`PrecheckError`（判定できない）。
    """
    findings: list[Finding] = []
    before = _parse_base(base)
    after = _parse_candidate(candidate, findings)
    findings.extend(_compare_dependencies(before.values(), after.values(), lock_names))

    for path in sorted(before.keys() | after.keys()):
        if path in candidate and path not in after:
            continue  # 候補の側を読めない（R6 にした）
        if (path in before) != (path in after):
            # 足したものと消したものも、空と比べて続ける（足した依存や [features] も記録する）
            done = "足しました" if path in after else "消しました"
            findings.append(finding("R7", path, f"Cargo.toml を{done}（クレートと workspace の形が変わり、使う Cargo.lock が変わり得ます）"))
        empty: Mapping[str, object] = {}
        old_items = before[path].per_path if path in before else empty
        new_items = after[path].per_path if path in after else empty
        for key in sorted(old_items.keys() | new_items.keys()):
            old, new = old_items.get(key), new_items.get(key)
            if _same(old, new):
                continue
            if key == _OUTSIDE:
                added = _as_set(new) - _as_set(old)
                if added:  # 外を指すものが消えただけなら記録しない
                    findings.append(finding("R3", path, f"リポジトリの外を指すパスを足しました: {_elements_text(key, added)}"))
            elif key == _NON_RUST:
                added = _as_set(new) - _as_set(old)
                if added:  # 消えただけなら記録しない（ターゲットの表の変更は N5 で記録する）
                    text = f"ターゲットの path に .rs でないファイルを足しました（事前検査は .rs のファイルのテストだけを読みます）: {_elements_text(key, added)}"
                    findings.append(finding("R7", path, text))
            elif key in _SET_LABELS:
                findings.append(finding(_PER_PATH_RULES[key], path, _set_change_text(key, _as_set(old), _as_set(new))))
            elif key == _WORKSPACE_TABLE:
                done = "足しました" if new else "消しました"
                findings.append(finding("R7", path, f"[workspace] の表を{done}（下のクレートの使う Cargo.lock が変わり得ます）"))
            else:
                findings.append(finding(_PER_PATH_RULES.get(key, "N5"), path, f"{key} が変わりました"))

    scripts = {manifest.build_script for manifest in (*before.values(), *after.values()) if manifest.build_script is not None}
    return ManifestComparison(findings=tuple(findings), build_scripts=frozenset(scripts))


def _parse_base(files: Mapping[str, bytes]) -> dict[str, Manifest]:
    parsed: dict[str, Manifest] = {}
    for path in sorted(files):
        try:
            parsed[path] = parse_manifest(path, files[path])
        except ManifestError as error:
            raise PrecheckError(f"基準の Cargo.toml を読めません（{path}）: {error}") from error
    return parsed


def _parse_candidate(files: Mapping[str, bytes], findings: list[Finding]) -> dict[str, Manifest]:
    parsed: dict[str, Manifest] = {}
    for path in sorted(files):
        try:
            parsed[path] = parse_manifest(path, files[path])
        except ManifestError as error:
            findings.append(finding("R6", path, f"候補の Cargo.toml を読めません: {error}"))
    return parsed


def _compare_dependencies(before: Iterable[Manifest], after: Iterable[Manifest], lock_names: frozenset[str]) -> list[Finding]:
    """依存をパッケージ名ごとに比べる（v0.3.1 の決めること 3）。"""
    findings: list[Finding] = []
    before_deps = _by_package(before)
    after_deps = _by_package(after)
    for package in sorted(after_deps):
        new = after_deps[package]
        old = before_deps.get(package, [])
        path = min(manifest.path for manifest, _ in new)
        new_sources = {dep.source for _, dep in new}
        old_sources = {dep.source for _, dep in old}
        if () in new_sources and () not in old_sources:
            if package in lock_names:
                findings.append(finding("N3", path, f"依存 {package} を crates.io から使い始めます（基準の Cargo.lock にある crates.io のパッケージ）"))
            else:
                findings.append(
                    finding("R2", path, f"依存 {package} を crates.io から使い始めます。この名前は基準のどの Cargo.lock にも crates.io のパッケージとしてありません")
                )
        added_sources = new_sources - old_sources - {()}  # レジストリの既定は上で判定した
        if added_sources:
            remote = {source for source in added_sources if any(key in _REMOTE_KEYS for key, _ in source)}
            if remote:
                findings.append(finding("R3", path, f"依存 {package} の取得元にリポジトリの外のものがあります: {_sources_text(remote)}"))
            else:
                findings.append(finding("N3", path, f"依存 {package} の取得元が変わりました: {_sources_text(added_sources)}"))
        if not old:
            continue  # 足した依存の版と optional は見ない（足したことは上の取得元の判定で記録した）
        # 互換の区分の変更は、基準の側に版の指定があるときだけ（path だけの依存に版を足すのは変更にしない。
        # レジストリの既定に替えたものは、上の「crates.io から使い始める依存」で記録した）
        old_keys = {compat_key(dep.version) for _, dep in old} - {""}
        added_keys = {compat_key(dep.version) for _, dep in new} - {""} - old_keys
        if old_keys and added_keys:
            findings.append(
                finding(
                    "N3",
                    path,
                    f"依存 {package} の版の互換の区分が変わりました: {', '.join(sorted(old_keys)) or '(なし)'} → {', '.join(sorted(added_keys))}",
                )
            )
        if {dep.optional for _, dep in new} - {dep.optional for _, dep in old}:
            findings.append(finding("N2", path, f"依存 {package} の optional が変わりました"))
    return findings


def _by_package(manifests: Iterable[Manifest]) -> dict[str, list[tuple[Manifest, Dependency]]]:
    grouped: dict[str, list[tuple[Manifest, Dependency]]] = {}
    for manifest in manifests:
        for dependency in manifest.dependencies:
            grouped.setdefault(dependency.package, []).append((manifest, dependency))
    return grouped


def _sources_text(sources: Iterable[tuple[tuple[str, str], ...]]) -> str:
    texts = [", ".join(f"{key} = {value}" for key, value in source) or "レジストリの既定" for source in sources]
    return "; ".join(sorted(texts))


def _as_set(value: object) -> frozenset[tuple[str, ...]]:
    return cast(frozenset[tuple[str, ...]], value) if isinstance(value, frozenset) else frozenset()


def _element_text(key: str, element: tuple[str, ...]) -> str:
    if key == "targets.sensitive":
        table, identity, name, value = element
        return f"{table}[{identity}].{name} = {value}"
    if key == "profile.checks":
        where, name, value = element
        return f"{where}.{name} = {value}"
    where, value = element
    return f"{where} = {json.dumps(value, ensure_ascii=False)}"


def _elements_text(key: str, elements: Iterable[tuple[str, ...]]) -> str:
    texts = sorted(_element_text(key, element) for element in elements)
    shown = ", ".join(texts[:_LISTED])
    return shown if len(texts) <= _LISTED else f"{shown} ほか {len(texts) - _LISTED} 件"


def _set_change_text(key: str, old: frozenset[tuple[str, ...]], new: frozenset[tuple[str, ...]]) -> str:
    parts = [f"{what}: {_elements_text(key, elements)}" for what, elements in (("足したもの", new - old), ("消したもの", old - new)) if elements]
    return f"{_SET_LABELS[key]} が変わりました（{'; '.join(parts)}）"


# --- cargo の設定ファイル（v0.3.1 の決めること 2） ---------------------------------------------------------------

_MISSING = object()


def compare_cargo_config(path: str, base: tuple[str, bytes] | None, candidate: tuple[str, bytes] | None, cpu_count: int) -> Finding | None:
    """1 つの ``.cargo/`` の、効く方の設定ファイル（パスと中身。無ければ ``None``）を基準と候補で比べる。

    ``build.jobs``（と空になった ``[build]``）を除いた残りが違えば R1。``build.jobs`` だけが違えば、候補の値が範囲の中なら N1、外なら R1。
    どちらも同じなら ``None``。候補の側を読めなければ R6、基準の側を読めなければ :class:`PrecheckError`。見つけたものは ``path`` に付ける。
    """
    try:
        old_rest, old_jobs = _split_config(base)
    except ManifestError as error:
        raise PrecheckError(f"基準の cargo の設定ファイルを読めません（{base[0] if base else ''}）: {error}") from error
    try:
        new_rest, new_jobs = _split_config(candidate)
    except ManifestError as error:
        return finding("R6", path, f"候補の cargo の設定ファイルを読めません（{candidate[0] if candidate else ''}）: {error}")
    if canonical_toml(old_rest) != canonical_toml(new_rest):
        old_name, new_name = _config_name(base), _config_name(candidate)
        where = "" if old_name == new_name else f"（効くファイル: {old_name} → {new_name}）"
        return finding("R1", path, f"cargo の設定の build.jobs 以外の項目が変わりました{where}")
    if _jobs_text(old_jobs) == _jobs_text(new_jobs):
        return None
    limit = max(cpu_count, old_jobs if type(old_jobs) is int and old_jobs >= 1 else 0)
    if _jobs_in_range(new_jobs, limit):
        return finding("N1", path, f"build.jobs が {_jobs_text(old_jobs)} から {_jobs_text(new_jobs)} に変わりました（ほかの項目は同じ。上限 {limit}）")
    return finding(
        "R1",
        path,
        f"build.jobs の {_jobs_text(new_jobs)} は範囲の外です（使えるのは、無い、\"default\"、負の整数、1〜{limit} の整数。"
        f"上限 {limit} は論理 CPU の数 {cpu_count} と基準の値の大きい方）",
    )


def _split_config(file: tuple[str, bytes] | None) -> tuple[dict[str, object], object]:
    """設定ファイルを読み、``build.jobs`` を除いた残りと ``build.jobs`` の値（無ければ ``_MISSING``）に分ける。"""
    if file is None:
        return {}, _MISSING
    document = load_cargo_toml(file[1])
    build = dict(_table(document.get("build"), "[build]"))
    jobs = build.pop("jobs", _MISSING)
    rest = {key: value for key, value in document.items() if key != "build"}
    if build:
        rest["build"] = build
    return rest, jobs


def _config_name(file: tuple[str, bytes] | None) -> str:
    return "なし" if file is None else posixpath.basename(file[0])


def _jobs_text(value: object) -> str:
    return "(なし)" if value is _MISSING else canonical_toml(value)


def _jobs_in_range(value: object, limit: int) -> bool:
    """N1 の値の範囲: 無い、``"default"``、負の整数（cargo は 1 以上に丸める）、1〜``limit`` の整数。真偽値は整数として扱わない。"""
    if value is _MISSING or value == "default":
        return True
    if type(value) is not int:
        return False
    return value < 0 or 1 <= value <= limit
