"""``Cargo.toml`` の読み取りと比べ方（v0.3.0 の spec 決めること 4）。"""

from collections.abc import Callable

import pytest

from dele.precheck.cargo import ManifestError, compare_manifests, compat_key, parse_manifest

FAV = """
[package]
name = "fav"
version = "110.0.0"

[[bin]]
name = "fav"
path = "src/main.rs"

[lib]
name = "fav_core"
path = "src/lib.rs"

[dependencies]
serde = { version = "1", features = ["derive"] }
rand = "0.8"
chrono = { version = "=0.4.38", default-features = false }
petgraph = "0.6"

[target.'cfg(not(target_arch = "wasm32"))'.dependencies]
postgres = { version = "0.19", optional = true }

[features]
postgres_integration = ["dep:postgres"]

[dev-dependencies]
tempfile = "3"
"""

WASM = """
[package]
name = "favnir-wasm"
version = "0.1.0"

[dependencies]
fav_core = { path = "../../fav", package = "fav" }
"""

BASE = {"fav/Cargo.toml": FAV, "crates/favnir-wasm/Cargo.toml": WASM}


def compare(candidate: dict[str, str], base: dict[str, str] | None = None) -> list[tuple[str, str, str]]:
    result = compare_manifests(
        {path: text.encode() for path, text in (BASE if base is None else base).items()},
        {path: text.encode() for path, text in candidate.items()},
    )
    return [(item.rule, item.path, item.detail) for item in result.findings]


def with_fav(text: str) -> dict[str, str]:
    return {**BASE, "fav/Cargo.toml": text}


def rules_of(candidate: dict[str, str]) -> list[str]:
    return [rule for rule, _, _ in compare(candidate)]


@pytest.mark.parametrize(
    ("version", "key"),
    [
        ("1", "1"),
        ("^1.2", "1"),
        ("1.2.3", "1"),
        ("0.4.38", "0.4"),
        ("=0.4.38", "0.4"),
        ("0.0.3", "0.0.3"),
        ("0", "0"),
        ("0.0", "0.0"),
        ("~2.1", "2"),
        (">=1, <3", "1"),
        ("*", "*"),
        (None, ""),
        ("007.1", "7"),
        ("1" * 5000, "1" * 5000),  # int にすると Python の桁の上限で例外になる長さ（コードレビュー LOW-1）
    ],
)
def test_compat_key(version: str | None, key: str) -> None:
    assert compat_key(version) == key


def test_unchanged_manifests_pass() -> None:
    assert compare(dict(BASE)) == []


def test_features_and_optional_are_h2() -> None:
    assert rules_of(with_fav(FAV.replace('postgres_integration = ["dep:postgres"]', 'postgres_integration = ["dep:postgres"]\nduck = []'))) == [
        "H2"
    ]
    assert rules_of(with_fav(FAV.replace('rand = "0.8"', 'rand = { version = "0.8", optional = true }'))) == ["H2"]


def test_adding_an_empty_features_table_to_a_manifest_without_one_passes() -> None:
    assert compare(dict(BASE, **{"crates/favnir-wasm/Cargo.toml": WASM + "\n[features]\n"})) == []


def test_an_empty_target_array_is_the_same_as_none() -> None:
    assert compare(dict(BASE, **{"crates/favnir-wasm/Cargo.toml": "bench = []\n" + WASM})) == []


def test_adding_a_dependency_is_h3_but_removing_one_passes() -> None:
    assert compare(with_fav(FAV.replace("[dependencies]\n", '[dependencies]\nregex2 = "1"\n'))) == [
        ("H3", "fav/Cargo.toml", "依存 regex2 を足しました")
    ]
    assert compare(with_fav(FAV.replace('petgraph = "0.6"\n', ""))) == []


def test_moving_a_dependency_between_tables_or_crates_passes() -> None:
    moved_table = FAV.replace('petgraph = "0.6"\n', "").replace("[dev-dependencies]\n", '[dev-dependencies]\npetgraph = "0.6"\n')
    assert compare(with_fav(moved_table)) == []
    moved_crate = {
        "fav/Cargo.toml": FAV.replace('petgraph = "0.6"\n', ""),
        "crates/favnir-wasm/Cargo.toml": WASM.replace("[dependencies]\n", '[dependencies]\npetgraph = "0.6"\n'),
    }
    assert compare(moved_crate) == []


def test_path_sources_are_compared_from_the_repository_root() -> None:
    # 同じ fav を別の場所の Cargo.toml から指しても、取得元は同じ
    candidate = dict(BASE, **{"crates/other/Cargo.toml": '[package]\nname = "o"\n[dependencies]\nfav_core = { path = "../../fav", package = "fav" }\n'})
    assert compare(candidate) == []
    moved = dict(BASE, **{"crates/favnir-wasm/Cargo.toml": WASM.replace("../../fav", "../../fav2")})
    assert [rule for rule, _, _ in compare(moved)] == ["H3"]
    # リポジトリの外を指すものも、文字列だけで直して新しい取得元になる
    outside = dict(BASE, **{"crates/favnir-wasm/Cargo.toml": WASM.replace("../../fav", "../../../fav")})
    assert compare(outside) == [("H3", "crates/favnir-wasm/Cargo.toml", "依存 fav の取得元が変わりました: path = ../fav")]


@pytest.mark.parametrize(
    "replacement",
    [
        'rand = { git = "https://example.invalid/rand" }',
        'rand = { version = "0.8", registry = "other" }',
        'rand = { path = "../vendor/rand" }',
    ],
)
def test_changing_the_source_is_h3(replacement: str) -> None:
    found = compare(with_fav(FAV.replace('rand = "0.8"', replacement)))
    assert found and all(rule == "H3" for rule, _, _ in found)
    assert any("取得元" in detail for _, _, detail in found)


@pytest.mark.parametrize(
    ("old", "new", "expected"),
    [
        ('serde = { version = "1", features = ["derive"] }', 'serde = { version = "2", features = ["derive"] }', ["H3"]),
        ('serde = { version = "1", features = ["derive"] }', 'serde = { version = "1.3", features = ["derive"] }', []),
        ('rand = "0.8"', 'rand = "0.9"', ["H3"]),
        ('rand = "0.8"', 'rand = "0.8.5"', []),
        ('chrono = { version = "=0.4.38", default-features = false }', 'chrono = { version = "=0.4.39", default-features = false }', []),
        ('rand = "0.8"', 'rand = "*"', ["H3"]),
        ('serde = { version = "1", features = ["derive"] }', 'serde = { version = "1", features = ["derive", "rc"] }', []),
        ('chrono = { version = "=0.4.38", default-features = false }', 'chrono = { version = "=0.4.38" }', []),
    ],
)
def test_versions_and_dependency_features(old: str, new: str, expected: list[str]) -> None:
    assert rules_of(with_fav(FAV.replace(old, new))) == expected


def test_workspace_dependencies_and_inheritance() -> None:
    root = '[workspace]\nmembers = ["fav"]\n[workspace.dependencies]\nrand = "0.9"\n'
    candidate = {**with_fav(FAV.replace('rand = "0.8"', "rand = { workspace = true }")), "Cargo.toml": root}
    found = compare(candidate)
    assert sorted({rule for rule, _, _ in found}) == ["H3", "H8"]
    assert any("互換の区分" in detail for _, _, detail in found)
    assert ("H8", "Cargo.toml", "workspace.members が変わりました") in found


def test_build_script_changes() -> None:
    result = compare_manifests({"fav/Cargo.toml": FAV.encode()}, {"fav/Cargo.toml": FAV.encode()})
    assert result.build_scripts == frozenset({"fav/build.rs"})
    custom = FAV.replace('version = "110.0.0"', 'version = "110.0.0"\nbuild = "tools/gen.rs"')
    assert [rule for rule, _, _ in compare(with_fav(custom))] == ["H4"]
    both = compare_manifests({"fav/Cargo.toml": custom.encode()}, {"fav/Cargo.toml": custom.encode()})
    assert both.build_scripts == frozenset({"fav/tools/gen.rs"})
    disabled = FAV.replace('version = "110.0.0"', 'version = "110.0.0"\nbuild = false')
    assert compare_manifests({"x/Cargo.toml": disabled.encode()}, {}).build_scripts == frozenset()


def test_project_is_read_as_the_old_name_of_package() -> None:
    # edition 2021 までのパッケージなら、cargo は [project] を [package] として読む（コードレビュー MED-4）
    project = FAV.replace("[package]", "[project]", 1)
    assert compare(with_fav(project)) == []
    changed = project.replace('version = "110.0.0"', 'version = "110.0.0"\nbuild = "src/gen.rs"\nautotests = false')
    assert sorted(rules_of(with_fav(changed))) == ["H4", "H8"]
    result = compare_manifests({"fav/Cargo.toml": FAV.encode()}, {"fav/Cargo.toml": changed.encode()})
    assert result.build_scripts == frozenset({"fav/build.rs", "fav/src/gen.rs"})
    both = FAV + '\n[project]\nname = "fav"\n'
    with pytest.raises(ManifestError):
        parse_manifest("fav/Cargo.toml", both.encode())


def _lib_test_false(text: str) -> str:
    return text.replace('path = "src/lib.rs"', 'path = "src/lib.rs"\ntest = false')


def _harness_false(text: str) -> str:
    return text + '\n[[test]]\nname = "x"\nharness = false\n'


def _autotests(text: str) -> str:
    return text.replace('version = "110.0.0"', 'version = "110.0.0"\nautotests = false')


def _lints(text: str) -> str:
    return text + '\n[lints.clippy]\nall = "allow"\n'


def _bin_test_false(text: str) -> str:
    return text.replace('name = "fav"\npath = "src/main.rs"', 'name = "fav"\npath = "src/main.rs"\ntest = false')


def _default_members(text: str) -> str:
    # fav/ での cargo test の対象を、偽のテストを置いたクレートに替える
    return text + '\n[workspace]\nmembers = ["fake"]\ndefault-members = ["fake"]\n'


def _empty_default_members(text: str) -> str:
    # 空の配列でも、指定すれば意味が変わり得る
    return text + "\n[workspace]\ndefault-members = []\n"


def _package_workspace(text: str) -> str:
    return text.replace('version = "110.0.0"', 'version = "110.0.0"\nworkspace = ".."')


@pytest.mark.parametrize(
    ("change", "keys"),
    [
        (_lib_test_false, ["lib"]),
        (_harness_false, ["test"]),
        (_autotests, ["package.autotests"]),
        (_lints, ["lints"]),
        (_bin_test_false, ["bin"]),
        (_default_members, ["workspace.default-members", "workspace.members"]),
        (_empty_default_members, ["workspace.default-members"]),
        (_package_workspace, ["package.workspace"]),
    ],
)
def test_target_tables_auto_keys_lints_and_workspace_members_are_h8(change: Callable[[str], str], keys: list[str]) -> None:
    found = compare(with_fav(change(FAV)))
    assert found == [("H8", "fav/Cargo.toml", f"{key} が変わりました") for key in keys]


def test_patch_and_replace_are_h3() -> None:
    patched = FAV + '\n[patch.crates-io]\nrand = { git = "https://example.invalid/rand" }\n'
    assert compare(with_fav(patched)) == [("H3", "fav/Cargo.toml", "patch が変わりました")]


def test_added_and_deleted_manifests_compare_against_empty() -> None:
    added = dict(BASE, **{"crates/new/Cargo.toml": '[package]\nname = "n"\n[features]\nx = []\n'})
    assert rules_of(added) == ["H2"]
    deleted = {"crates/favnir-wasm/Cargo.toml": WASM}
    assert sorted(rules_of(deleted)) == ["H2", "H8", "H8"]  # fav の [features]、[[bin]]、[lib] が消える


@pytest.mark.parametrize(
    "text",
    [
        "[package\nname = 1",
        '[package]\nname = "x"\nbuild = ["a.rs", "b.rs"]\n',
        '[dependencies]\nrand = { version = 8 }\n',
        '[dependencies]\nrand = { version = "1", optional = "yes" }\n',
        "dependencies = 3\n",
    ],
)
def test_unreadable_manifest_is_h7(text: str) -> None:
    with pytest.raises(ManifestError):
        parse_manifest("fav/Cargo.toml", text.encode())
    found = compare(with_fav(text))
    assert ("H7", "fav/Cargo.toml") in {(rule, path) for rule, path, _ in found}
    # 読めない側がある Cargo.toml の [features] などは比べない（H7 だけ）
    assert all(rule != "H8" for rule, path, _ in found if path == "fav/Cargo.toml")


def test_non_utf8_and_too_large_manifests_are_unreadable() -> None:
    with pytest.raises(ManifestError):
        parse_manifest("Cargo.toml", b"\xff\xfe")
    with pytest.raises(ManifestError):
        parse_manifest("Cargo.toml", b"#" * (32 * 1024 * 1024 + 1))
