"""``Cargo.toml`` の読み取りと比べ方（v0.3.0 の spec 決めること 4）。

依存は、リポジトリ全体でパッケージ名ごとに集めて比べる（依存を別の表や別のクレートへ動かしても変更にならない）。
``[features]``、``package.build``、``[patch]``・``[replace]``、ターゲットの表・``package.auto*``・``[lints]``・
``[workspace]`` のメンバーの指定・``package.workspace`` は、同じパスの ``Cargo.toml`` どうしで比べる。
読めない ``Cargo.toml`` は H7 にし、その ``Cargo.toml`` のほかの比べ方は飛ばす。
"""

import posixpath
import re
import tomllib
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import cast

from dele.precheck.model import Finding, finding

# 1 ファイルの大きさの上限（決めること 3・4）
MAX_FILE_BYTES = 32 * 1024 * 1024

_DEPENDENCY_TABLES = ("dependencies", "dev-dependencies", "build-dependencies", "dev_dependencies", "build_dependencies")
_SOURCE_KEYS = ("git", "branch", "tag", "rev", "registry", "registry-index")
_TARGET_TABLES = ("lib", "bin", "test", "bench", "example")
_AUTO_KEYS = ("autolib", "autobins", "autotests", "autobenches", "autoexamples")
# default-members を替えると、cargo test の対象を別のクレートにできる（H8）
_WORKSPACE_KEYS = ("lints", "members", "default-members", "exclude")
_VERSION = re.compile(r"(\d+)(?:\.(\d+))?(?:\.(\d+))?")


class ManifestError(Exception):
    """``Cargo.toml`` を読めない（TOML の誤り、形の誤り）。"""


@dataclass(frozen=True)
class Dependency:
    """1 つの依存。``source`` は取得元の (キー, 値) の組（``path`` はリポジトリのルートからの相対パス）。空ならレジストリの既定。"""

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

    演算子は見ず、範囲は最初の版だけを見る（決めること 4 の限界）。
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


def parse_manifest(path: str, data: bytes) -> Manifest:
    """``Cargo.toml`` を読む。誤りは :class:`ManifestError`。"""
    if len(data) > MAX_FILE_BYTES:
        raise ManifestError(f"{MAX_FILE_BYTES // (1024 * 1024)} MiB を超えています")
    try:
        document = cast(dict[str, object], tomllib.loads(data.decode("utf-8")))
    except UnicodeDecodeError as error:
        raise ManifestError("UTF-8 ではありません") from error
    except tomllib.TOMLDecodeError as error:
        raise ManifestError(f"TOML として読めません: {error}") from error
    directory = posixpath.dirname(path)
    # [project] は [package] の古い別名（edition 2021 までのパッケージなら cargo は非推奨の警告を出して読む。edition 2024 では誤り）。両方あれば、どちらを読むか決めないので読み取れないもの（H7）
    if "project" in document and "package" in document:
        raise ManifestError("[package] と [project] の両方があります")
    has_package = "package" in document or "project" in document
    package = _table(document.get("package", document.get("project")), "[package]")
    workspace = _table(document.get("workspace"), "[workspace]")
    items: dict[str, object] = {key: document.get(key) for key in ("features", "patch", "replace", "lints", *_TARGET_TABLES)}
    items.update((f"workspace.{key}", workspace.get(key)) for key in _WORKSPACE_KEYS)
    items.update((f"package.{key}", package.get(key)) for key in (*_AUTO_KEYS, "build", "workspace"))
    # 無いものと空の表は同じ扱い（空の [features] を足しても変更にしない）。空の配列を無いものと同じに扱うのはターゲットの表だけ
    # （workspace の default-members = [] などは、空でも指定すれば意味が変わり得る）
    per_path = {
        key: value
        for key, value in items.items()
        if value is not None and value != {} and not (value == [] and key in _TARGET_TABLES)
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
    """``Cargo.toml`` のディレクトリから解決し、リポジトリのルートからの相対パスに直す。

    文字列だけで直し、ファイルシステムでは解決しない（リンクを辿らない）。リポジトリの外を指すものは ``../`` で始まり、
    基準に無ければ新しい取得元として H3 になる。
    """
    return posixpath.normpath(posixpath.join(directory, relative.replace("\\", "/")))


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
        source.append(("path", _join(directory, _string(spec["path"], f"{where} の path"))))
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
class ManifestComparison:
    """比べた結果。``build_scripts`` は、基準か候補のどちらかでビルドスクリプトであるファイルのパス。"""

    findings: tuple[Finding, ...]
    build_scripts: frozenset[str]


def compare_manifests(base: Mapping[str, bytes], candidate: Mapping[str, bytes]) -> ManifestComparison:
    """基準と候補のすべての ``Cargo.toml``（パス → 中身）を比べる。"""
    findings: list[Finding] = []
    before = _parse_all(base, findings, side="基準")
    after = _parse_all(candidate, findings, side="候補")

    before_deps = _by_package(before.values())
    after_deps = _by_package(after.values())
    for package in sorted(after_deps):
        new = after_deps[package]
        old = before_deps.get(package)
        path = min(manifest.path for manifest, _ in new)
        if old is None:
            findings.append(finding("H3", path, f"依存 {package} を足しました"))
            continue
        added_sources = {dep.source for _, dep in new} - {dep.source for _, dep in old}
        if added_sources:
            findings.append(finding("H3", path, f"依存 {package} の取得元が変わりました: {_sources_text(added_sources)}"))
        old_keys = {compat_key(dep.version) for _, dep in old} - {""}
        added_keys = {compat_key(dep.version) for _, dep in new} - {""} - old_keys
        if added_keys:
            findings.append(
                finding(
                    "H3",
                    path,
                    f"依存 {package} の版の互換の区分が変わりました: {', '.join(sorted(old_keys)) or '(なし)'} → {', '.join(sorted(added_keys))}",
                )
            )
        if {dep.optional for _, dep in new} - {dep.optional for _, dep in old}:
            findings.append(finding("H2", path, f"依存 {package} の optional が変わりました"))

    rules = {"features": "H2", "package.build": "H4", "patch": "H3", "replace": "H3"}
    for path in sorted(before.keys() | after.keys()):
        if path in base and path not in before or path in candidate and path not in after:
            continue  # 読めない側がある（H7 にした）
        empty: Mapping[str, object] = {}
        old_items = before[path].per_path if path in before else empty
        new_items = after[path].per_path if path in after else empty
        for key in sorted(old_items.keys() | new_items.keys()):
            if old_items.get(key) != new_items.get(key):
                findings.append(finding(rules.get(key, "H8"), path, f"{key} が変わりました"))

    scripts = {manifest.build_script for manifest in (*before.values(), *after.values()) if manifest.build_script is not None}
    return ManifestComparison(findings=tuple(findings), build_scripts=frozenset(scripts))


def _parse_all(files: Mapping[str, bytes], findings: list[Finding], *, side: str) -> dict[str, Manifest]:
    parsed: dict[str, Manifest] = {}
    for path in sorted(files):
        try:
            parsed[path] = parse_manifest(path, files[path])
        except ManifestError as error:
            findings.append(finding("H7", path, f"{side}の Cargo.toml を読めません: {error}"))
    return parsed


def _by_package(manifests: Iterable[Manifest]) -> dict[str, list[tuple[Manifest, Dependency]]]:
    grouped: dict[str, list[tuple[Manifest, Dependency]]] = {}
    for manifest in manifests:
        for dependency in manifest.dependencies:
            grouped.setdefault(dependency.package, []).append((manifest, dependency))
    return grouped


def _sources_text(sources: Iterable[tuple[tuple[str, str], ...]]) -> str:
    texts = [", ".join(f"{key} = {value}" for key, value in source) or "レジストリの既定" for source in sources]
    return "; ".join(sorted(texts))
