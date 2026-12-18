"""``Cargo.toml``・``Cargo.lock``・cargo の設定ファイルの読み取りと比べ方（v0.3.0 の spec 決めること 4、v0.3.1 の spec 決めること 2〜5）。"""

from collections.abc import Callable
from pathlib import Path

import pytest

from dele.evaluator.metrics import count_packages
from dele.precheck.cargo import (
    Lock,
    ManifestError,
    compare_cargo_config,
    compare_manifests,
    compat_key,
    parse_manifest,
    read_lock,
)
from dele.precheck.model import PrecheckError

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
# 基準の Cargo.lock の crates.io のパッケージ名（BASE の依存と、Cargo.toml には無い hashbrown）
LOCK_NAMES = frozenset({"serde", "rand", "chrono", "petgraph", "postgres", "tempfile", "hashbrown"})


def compare(candidate: dict[str, str], base: dict[str, str] | None = None) -> list[tuple[str, str, str]]:
    result = compare_manifests(
        {path: text.encode() for path, text in (BASE if base is None else base).items()},
        {path: text.encode() for path, text in candidate.items()},
        LOCK_NAMES,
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


def test_features_and_optional_are_n2() -> None:
    assert rules_of(with_fav(FAV.replace('postgres_integration = ["dep:postgres"]', 'postgres_integration = ["dep:postgres"]\nduck = []'))) == [
        "N2"
    ]
    assert rules_of(with_fav(FAV.replace('rand = "0.8"', 'rand = { version = "0.8", optional = true }'))) == ["N2"]


def test_adding_an_empty_features_table_to_a_manifest_without_one_passes() -> None:
    assert compare(dict(BASE, **{"crates/favnir-wasm/Cargo.toml": WASM + "\n[features]\n"})) == []


def test_an_empty_target_array_is_the_same_as_none() -> None:
    assert compare(dict(BASE, **{"crates/favnir-wasm/Cargo.toml": "bench = []\n" + WASM})) == []


def test_adding_a_crate_not_in_the_base_lock_is_exactly_r2_but_removing_one_passes() -> None:
    # 取得元の変更の N3 は付かない（空の組は「crates.io から使い始める依存」だけで判定する。v0.3.1 の spec-reviewer 2 回目の MED-1）
    assert compare(with_fav(FAV.replace("[dependencies]\n", '[dependencies]\nleftpad = "1"\n'))) == [
        ("R2", "fav/Cargo.toml", "依存 leftpad を crates.io から使い始めます。この名前は基準のどの Cargo.lock にも crates.io のパッケージとしてありません")
    ]
    assert compare(with_fav(FAV.replace('petgraph = "0.6"\n', ""))) == []


def test_adding_a_crate_in_the_base_lock_is_exactly_n3() -> None:
    assert compare(with_fav(FAV.replace("[dependencies]\n", '[dependencies]\nhashbrown = { version = "0.15", optional = true }\n'))) == [
        ("N3", "fav/Cargo.toml", "依存 hashbrown を crates.io から使い始めます（基準の Cargo.lock にある crates.io のパッケージ）")
    ]


@pytest.mark.parametrize(
    "name",
    [
        "fav",  # source の無いリポジトリの中のパッケージ（LOCK_NAMES に入らない）
        "hash-brown",  # - と _ の違いも別の名前として、却下の側に倒す
        "Hashbrown",
    ],
)
def test_names_must_match_a_crates_io_package_of_the_base_lock_exactly(name: str) -> None:
    assert rules_of(with_fav(FAV.replace("[dependencies]\n", f'[dependencies]\n{name} = "1"\n'))) == ["R2"]


@pytest.mark.parametrize(
    ("package", "rule"),
    [("hashbrown", "N3"), ("leftpad", "R2")],
)
def test_switching_a_path_dependency_to_the_registry_uses_the_lock(package: str, rule: str) -> None:
    base = dict(BASE, **{"crates/favnir-wasm/Cargo.toml": WASM + f'{package} = {{ path = "../{package}" }}\n'})
    candidate = dict(BASE, **{"crates/favnir-wasm/Cargo.toml": WASM + f'{package} = "1"\n'})
    assert [rule for rule, _, _ in compare(candidate, base)] == [rule]


@pytest.mark.parametrize(
    "spec",
    [
        '{ git = "https://example.invalid/hashbrown" }',
        '{ version = "0.15", registry = "other" }',
        '{ version = "0.15", registry-index = "https://example.invalid/index" }',
        '{ path = "../../vendor/hashbrown" }',
    ],
)
def test_adding_a_crate_of_the_base_lock_from_outside_is_r3(spec: str) -> None:
    # 足した依存の取得元も見る（v0.3.1 の spec-reviewer 1 回目の HIGH-1）
    assert rules_of(with_fav(FAV.replace("[dependencies]\n", f"[dependencies]\nhashbrown = {spec}\n"))) == ["R3"]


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
    other = '[package]\nname = "o"\n[dependencies]\n'
    base = dict(BASE, **{"crates/other/Cargo.toml": other})
    candidate = dict(BASE, **{"crates/other/Cargo.toml": other + 'fav_core = { path = "../../fav", package = "fav" }\n'})
    assert compare(candidate, base) == []
    moved = dict(BASE, **{"crates/favnir-wasm/Cargo.toml": WASM.replace("../../fav", "../../fav2")})
    assert compare(moved) == [("N3", "crates/favnir-wasm/Cargo.toml", "依存 fav の取得元が変わりました: path = fav2")]
    # リポジトリの外を指すものは R3（値は書かれたまま）
    outside = dict(BASE, **{"crates/favnir-wasm/Cargo.toml": WASM.replace("../../fav", "../../../fav")})
    assert compare(outside) == [("R3", "crates/favnir-wasm/Cargo.toml", "依存 fav の取得元にリポジトリの外のものがあります: path-outside = ../../../fav")]


@pytest.mark.parametrize(
    ("path", "outside"),
    [
        # fav/Cargo.toml からの相対パスを、リポジトリのルートからの相対パスに直して判定する
        ("../../x", True),
        ("../..", True),
        ("sub/../../../x", True),
        ("../x", False),  # ルートの x
        ("..", False),  # ルート
        ("/x", True),
        ("\\\\server\\x", True),
        ("C:/x", True),
        ("c:x", True),
        ("..foo", False),
        ("sub/..", False),
        ("./vendor/x", False),
        ("vendor\\x", False),
    ],
)
def test_outside_paths_are_judged_from_the_repository_root(path: str, outside: bool) -> None:
    found = rules_of(with_fav(FAV.replace("[dependencies]\n", f"[dependencies]\nlocal = {{ path = {path!r} }}\n".replace("'", '"'))))
    assert found == (["R3"] if outside else ["N3"])


@pytest.mark.parametrize(
    "replacement",
    [
        'rand = { git = "https://example.invalid/rand" }',
        'rand = { version = "0.8", registry = "other" }',
        'rand = { path = "../../vendor/rand" }',
    ],
)
def test_changing_the_source_to_outside_is_r3(replacement: str) -> None:
    found = compare(with_fav(FAV.replace('rand = "0.8"', replacement)))
    assert [rule for rule, _, _ in found] == ["R3"]
    assert "取得元" in found[0][2]


def test_inside_paths_are_n3() -> None:
    assert rules_of(with_fav(FAV.replace('rand = "0.8"', 'rand = { path = "vendor/rand" }'))) == ["N3"]


@pytest.mark.parametrize(
    ("old", "new", "expected"),
    [
        ('serde = { version = "1", features = ["derive"] }', 'serde = { version = "2", features = ["derive"] }', ["N3"]),
        ('serde = { version = "1", features = ["derive"] }', 'serde = { version = "1.3", features = ["derive"] }', []),
        ('rand = "0.8"', 'rand = "0.9"', ["N3"]),
        ('rand = "0.8"', 'rand = "0.8.5"', []),
        ('chrono = { version = "=0.4.38", default-features = false }', 'chrono = { version = "=0.4.39", default-features = false }', []),
        ('rand = "0.8"', 'rand = "*"', ["N3"]),
        ('serde = { version = "1", features = ["derive"] }', 'serde = { version = "1", features = ["derive", "rc"] }', []),
        ('chrono = { version = "=0.4.38", default-features = false }', 'chrono = { version = "=0.4.38" }', []),
    ],
)
def test_versions_and_dependency_features(old: str, new: str, expected: list[str]) -> None:
    assert rules_of(with_fav(FAV.replace(old, new))) == expected


def test_workspace_dependencies_and_inheritance() -> None:
    # 基準に workspace があれば、[workspace.dependencies] と workspace = true の継承は依存の比べ方で見る
    root = '[workspace]\nmembers = ["fav"]\n'
    base = {**BASE, "Cargo.toml": root}
    candidate = {**with_fav(FAV.replace('rand = "0.8"', "rand = { workspace = true }")), "Cargo.toml": root + '[workspace.dependencies]\nrand = "0.9"\n'}
    found = compare(candidate, base)
    assert {rule for rule, _, _ in found} == {"N3"}
    assert any("互換の区分" in detail for _, _, detail in found)


def test_build_script_changes() -> None:
    result = compare_manifests({"fav/Cargo.toml": FAV.encode()}, {"fav/Cargo.toml": FAV.encode()})
    assert result.build_scripts == frozenset({"fav/build.rs"})
    custom = FAV.replace('version = "110.0.0"', 'version = "110.0.0"\nbuild = "tools/gen.rs"')
    assert [rule for rule, _, _ in compare(with_fav(custom))] == ["N4"]
    both = compare_manifests({"fav/Cargo.toml": custom.encode()}, {"fav/Cargo.toml": custom.encode()})
    assert both.build_scripts == frozenset({"fav/tools/gen.rs"})
    disabled = FAV.replace('version = "110.0.0"', 'version = "110.0.0"\nbuild = false')
    assert compare_manifests({"x/Cargo.toml": disabled.encode()}, {}).build_scripts == frozenset()


def test_project_is_read_as_the_old_name_of_package() -> None:
    # edition 2021 までのパッケージなら、cargo は [project] を [package] として読む（コードレビュー MED-4）
    project = FAV.replace("[package]", "[project]", 1)
    assert compare(with_fav(project)) == []
    changed = project.replace('version = "110.0.0"', 'version = "110.0.0"\nbuild = "src/gen.rs"\nautotests = false')
    assert sorted(rules_of(with_fav(changed))) == ["N4", "R7"]
    result = compare_manifests({"fav/Cargo.toml": FAV.encode()}, {"fav/Cargo.toml": changed.encode()})
    assert result.build_scripts == frozenset({"fav/build.rs", "fav/src/gen.rs"})
    both = FAV + '\n[project]\nname = "fav"\n'
    with pytest.raises(ManifestError):
        parse_manifest("fav/Cargo.toml", both.encode())


def _replaced(old: str, new: str) -> Callable[[str], str]:
    def change(text: str) -> str:
        assert old in text
        return text.replace(old, new)

    return change


def _appended(extra: str) -> Callable[[str], str]:
    return lambda text: text + extra


def _lib_test_false(text: str) -> str:
    return text.replace('path = "src/lib.rs"', 'path = "src/lib.rs"\ntest = false')


def _harness_false(text: str) -> str:
    return text.replace('path = "src/lib.rs"', 'path = "src/lib.rs"\nharness = false')


def _required_features(text: str) -> str:
    return text.replace('name = "fav"\npath = "src/main.rs"', 'name = "fav"\npath = "src/main.rs"\nrequired-features = ["postgres_integration"]')


def _bin_test_false(text: str) -> str:
    return text.replace('name = "fav"\npath = "src/main.rs"', 'name = "fav"\npath = "src/main.rs"\ntest = false')


def _autotests(text: str) -> str:
    return text.replace('version = "110.0.0"', 'version = "110.0.0"\nautotests = false')


def _lints(text: str) -> str:
    return text + '\n[lints.clippy]\nall = "allow"\n'


def _workspace_lints(text: str) -> str:
    return text + '\n[workspace.lints.clippy]\nall = "allow"\n'


def _rust_version(text: str) -> str:
    # clippy.toml に msrv が無ければ、clippy は rust-version を MSRV に使う（v0.3.1 の spec-reviewer 2 回目の MED-3）
    return text.replace('version = "110.0.0"', 'version = "110.0.0"\nrust-version = "1.60"')


def _workspace_rust_version(text: str) -> str:
    return text + '\n[workspace.package]\nrust-version = "1.60"\n'


def _empty_default_members(text: str) -> str:
    # 空の配列でも、指定すれば意味が変わり得る
    return text.replace("[workspace]\n", "[workspace]\ndefault-members = []\n")


def _overflow_checks(text: str) -> str:
    return text + "\n[profile.dev]\noverflow-checks = false\n"


def _package_debug_assertions(text: str) -> str:
    return text + '\n[profile.dev.package."*"]\ndebug-assertions = false\n'


def _test_profile_debug_assertions(text: str) -> str:
    return text + "\n[profile.test]\ndebug-assertions = false\n"


@pytest.mark.parametrize(
    "change",
    [
        _lib_test_false,
        _harness_false,
        _required_features,
        _bin_test_false,
        _autotests,
        _lints,
        _workspace_lints,
        _rust_version,
        _workspace_rust_version,
        _empty_default_members,
        pytest.param(_replaced('version = "110.0.0"', 'version = "110.0.0"\nedition = "2021"'), id="edition"),
        pytest.param(_appended('\n[workspace.package]\nedition = "2021"\n'), id="workspace-edition"),
        pytest.param(_replaced('path = "src/lib.rs"', 'path = "src/lib.rs"\nedition = "2021"'), id="target-edition"),
        _overflow_checks,
        _package_debug_assertions,
        _test_profile_debug_assertions,
    ],
)
def test_items_that_can_disable_tests_or_g2_are_exactly_r7(change: Callable[[str], str]) -> None:
    # R7 のキーだけを変えた場合は、ターゲットの表の N5 にしない。
    # 基準にも [workspace] の表を置く（表の有無は別の R7。test_the_shape_of_crates_and_workspaces_is_r7）
    base = FAV + "\n[workspace]\n"
    assert [rule for rule, _, _ in compare(with_fav(change(base)), with_fav(base))] == ["R7"]


def test_r7_details_name_the_target_and_the_profile() -> None:
    assert compare(with_fav(_lib_test_false(FAV))) == [
        ("R7", "fav/Cargo.toml", 'ターゲットの test・harness・required-features・edition が変わりました（足したもの: lib[fav_core].test = false）')
    ]
    assert compare(with_fav(_package_debug_assertions(FAV))) == [
        ("R7", "fav/Cargo.toml", '[profile] の debug-assertions・overflow-checks が変わりました（足したもの: profile.dev.package."*".debug-assertions = false）')
    ]


def _two_bins(text: str, first: str, second: str) -> str:
    return text.replace('[[bin]]\nname = "fav"\npath = "src/main.rs"\n', f'[[bin]]\nname = "fav"\npath = "src/main.rs"\n{first}\n[[bin]]\nname = "rvm"\npath = "src/bin/rvm.rs"\n{second}\n')


def test_a_new_target_with_an_r7_key_is_r7_and_n5() -> None:
    found = compare(with_fav(FAV + '\n[[test]]\nname = "x"\nharness = false\n'))
    assert [rule for rule, _, _ in found] == ["R7", "N5"]


def test_adding_a_version_to_a_path_dependency_is_not_recorded() -> None:
    assert compare(dict(BASE, **{"crates/favnir-wasm/Cargo.toml": WASM.replace('package = "fav"', 'package = "fav", version = "110"')})) == []


def test_r7_compares_each_target() -> None:
    # 別のターゲットへ移す、同じ値で増やす、名前を変える、も R7。並べ替えだけなら R7 にしない（v0.3.1 の spec-reviewer 1 回目の MED-2）
    base = with_fav(_two_bins(FAV, "test = false", ""))
    moved = with_fav(_two_bins(FAV, "", "test = false"))
    both = with_fav(_two_bins(FAV, "test = false", "test = false"))
    assert [rule for rule, _, _ in compare(moved, base)] == ["R7"]
    assert [rule for rule, _, _ in compare(both, base)] == ["R7"]
    renamed = with_fav(_two_bins(FAV, "test = false", "").replace('name = "fav"\npath = "src/main.rs"', 'name = "fav2"\npath = "src/main.rs"'))
    assert sorted(rule for rule, _, _ in compare(renamed, base)) == ["N5", "R7"]
    reordered = with_fav(
        FAV.replace(
            '[[bin]]\nname = "fav"\npath = "src/main.rs"\n',
            '[[bin]]\nname = "rvm"\npath = "src/bin/rvm.rs"\n\n[[bin]]\nname = "fav"\npath = "src/main.rs"\ntest = false\n',
        )
    )
    assert [rule for rule, _, _ in compare(reordered, base)] == ["N5"]  # 並びは N5（ターゲットの表の変更）、R7 にはならない


@pytest.mark.parametrize(
    ("change", "key"),
    [
        pytest.param(_replaced('path = "src/lib.rs"', 'path = "src/lib.rs"\ndoctest = false'), "lib", id="doctest"),
        pytest.param(_replaced('path = "src/lib.rs"', 'path = "src/core.rs"'), "lib", id="lib-path"),
        pytest.param(_appended('\n[[bin]]\nname = "rvm"\npath = "src/bin/rvm.rs"\n'), "bin", id="bin"),
        # 表を変えずに workspace の members・exclude だけを変えると N5 だけ（表を足すと R7 も付く）
        pytest.param(_appended('members = ["crates/a"]\n'), "workspace.members", id="members"),
        pytest.param(_appended('exclude = ["crates/a"]\n'), "workspace.exclude", id="exclude"),
    ],
)
def test_targets_and_workspace_members_are_n5(change: Callable[[str], str], key: str) -> None:
    with_workspace = FAV + "\n[workspace]\n"
    assert compare(with_fav(change(with_workspace)), with_fav(with_workspace)) == [("N5", "fav/Cargo.toml", f"{key} が変わりました")]


def test_target_paths_that_are_not_rust_files_are_r7_only_when_added() -> None:
    # 事前検査のテストの走査（T1・T2・R4）は .rs のファイルだけを読む（コードレビュー 1 回目の LOW-2。2 回目の足りないテスト）
    core_txt = FAV.replace('path = "src/lib.rs"', 'path = "src/core.txt"')
    assert sorted(compare(with_fav(core_txt))) == [
        ("N5", "fav/Cargo.toml", "lib が変わりました"),
        ("R7", "fav/Cargo.toml", "ターゲットの path に .rs でないファイルを足しました（事前検査は .rs のファイルのテストだけを読みます）: lib[fav_core].path = \"src/core.txt\""),
    ]
    # 消えただけなら記録しない（ターゲットの表の変更の N5 だけ）
    assert compare(with_fav(FAV), with_fav(core_txt)) == [("N5", "fav/Cargo.toml", "lib が変わりました")]
    # 拡張子の大文字と小文字は区別しない（run.py の .rs の判定と同じ）
    assert compare(with_fav(FAV.replace('path = "src/lib.rs"', 'path = "src/LIB.RS"'))) == [("N5", "fav/Cargo.toml", "lib が変わりました")]


def test_values_are_compared_by_their_toml_form() -> None:
    # == で比べると nan は自分と違い、true と 1 は同じになる（コードレビュー 2 回目の LOW-5）
    with_nan = FAV + "\n[lints.rust]\nx = nan\n"
    assert compare(with_fav(with_nan), with_fav(with_nan)) == []
    one, true = FAV + "\n[lints.rust]\nx = 1\n", FAV + "\n[lints.rust]\nx = true\n"
    assert [rule for rule, _, _ in compare(with_fav(one), with_fav(true))] == ["R7"]


def test_the_shape_of_crates_and_workspaces_is_r7() -> None:
    # 使う Cargo.lock を、評価器の数える fav/Cargo.lock から外せないように（v0.3.1 の spec-reviewer 4 回目の HIGH-1）
    workspace_text = "[workspace] の表を足しました（下のクレートの使う Cargo.lock が変わり得ます）"
    assert compare(with_fav(FAV + "\n[workspace]\n")) == [("R7", "fav/Cargo.toml", workspace_text)]
    removed = compare(with_fav(FAV), with_fav(FAV + "\n[workspace]\n"))
    assert removed == [("R7", "fav/Cargo.toml", "[workspace] の表を消しました（下のクレートの使う Cargo.lock が変わり得ます）")]
    moved = compare(with_fav(FAV.replace('version = "110.0.0"', 'version = "110.0.0"\nworkspace = ".."')))
    assert moved == [("R7", "fav/Cargo.toml", "package.workspace が変わりました")]
    # ルートに workspace を足して fav をメンバーにする（cargo はルートの Cargo.lock を使う）
    root = compare({**BASE, "Cargo.toml": '[workspace]\nmembers = ["fav"]\nexclude = ["crates/favnir-wasm"]\n'})
    assert sorted(root) == [
        ("N5", "Cargo.toml", "workspace.exclude が変わりました"),
        ("N5", "Cargo.toml", "workspace.members が変わりました"),
        ("R7", "Cargo.toml", "Cargo.toml を足しました（クレートと workspace の形が変わり、使う Cargo.lock が変わり得ます）"),
        ("R7", "Cargo.toml", workspace_text),
    ]


def test_other_profile_items_are_not_recorded() -> None:
    assert compare(with_fav(FAV + "\n[profile.dev]\nopt-level = 1\ncodegen-units = 256\n")) == []


@pytest.mark.parametrize(
    ("change", "where"),
    [
        pytest.param(
            _replaced('path = "src/lib.rs"', 'path = "../../outside/lib.rs"'), 'lib[fav_core].path = "../../outside/lib.rs"', id="target"
        ),
        pytest.param(
            _replaced('version = "110.0.0"', 'version = "110.0.0"\nbuild = "../../gen.rs"'), 'package.build = "../../gen.rs"', id="build"
        ),
        pytest.param(
            _replaced('version = "110.0.0"', 'version = "110.0.0"\nworkspace = "../.."'), 'package.workspace = "../.."', id="workspace"
        ),
        pytest.param(_appended('\n[workspace]\nmembers = ["/tmp/x"]\n'), 'workspace.members = "/tmp/x"', id="members"),
        pytest.param(_appended('\n[workspace]\nexclude = ["C:/x"]\n'), 'workspace.exclude = "C:/x"', id="exclude"),
        pytest.param(_appended('\n[workspace]\ndefault-members = ["../../x"]\n'), 'workspace.default-members = "../../x"', id="default-members"),
    ],
)
def test_paths_pointing_outside_the_repository_are_r3(change: Callable[[str], str], where: str) -> None:
    found = compare(with_fav(change(FAV)))
    assert ("R3", "fav/Cargo.toml", f"リポジトリの外を指すパスを足しました: {where}") in found


def test_an_outside_path_that_only_disappears_is_not_r3() -> None:
    base = with_fav(FAV + '\n[workspace]\nmembers = ["../../x"]\n')
    assert compare(with_fav(FAV + "\n[workspace]\nmembers = []\n"), base) == [("N5", "fav/Cargo.toml", "workspace.members が変わりました")]


def test_the_base_wasm_path_points_inside() -> None:
    # 基準の crates/favnir-wasm/Cargo.toml の ../../fav は fav になり、中を指す（v0.3.1 の spec-reviewer 2 回目の LOW-1）
    manifest = parse_manifest("crates/favnir-wasm/Cargo.toml", WASM.encode())
    assert [dep.source for dep in manifest.dependencies] == [(("path", "fav"),)]
    assert "paths.outside" not in manifest.per_path


def test_patch_and_replace_are_r3() -> None:
    patched = FAV + '\n[patch.crates-io]\nrand = { git = "https://example.invalid/rand" }\n'
    assert compare(with_fav(patched)) == [("R3", "fav/Cargo.toml", "patch が変わりました")]
    replaced = FAV + '\n[replace]\n"rand:0.8.5" = { git = "https://example.invalid/rand" }\n'
    assert compare(with_fav(replaced)) == [("R3", "fav/Cargo.toml", "replace が変わりました")]


def test_added_and_deleted_manifests_are_r7_and_compare_against_empty() -> None:
    # 足したクレートは edition などを書かなくても R7（書かなければ cargo は edition 2015 にし、lint の既定が下がる。spec-reviewer 4 回目の MED-2）
    added = dict(BASE, **{"crates/new/Cargo.toml": '[package]\nname = "n"\n[features]\nx = []\n'})
    assert compare(added) == [
        ("R7", "crates/new/Cargo.toml", "Cargo.toml を足しました（クレートと workspace の形が変わり、使う Cargo.lock が変わり得ます）"),
        ("N2", "crates/new/Cargo.toml", "features が変わりました"),
    ]
    deleted = {"crates/favnir-wasm/Cargo.toml": WASM}
    assert sorted(rules_of(deleted)) == ["N2", "N5", "N5", "R7"]  # fav/Cargo.toml を消した R7 と、[features]、[[bin]]、[lib] が消える


@pytest.mark.parametrize(
    "text",
    [
        "[package\nname = 1",
        '[package]\nname = "x"\nbuild = ["a.rs", "b.rs"]\n',
        '[dependencies]\nrand = { version = 8 }\n',
        '[dependencies]\nrand = { version = "1", optional = "yes" }\n',
        "dependencies = 3\n",
        "lib = []\n",
        "bin = 3\n",
        "bin = [1]\n",
        "profile = 3\n",
        "[workspace]\npackage = 3\n",
    ],
)
def test_unreadable_candidate_manifest_is_r6(text: str) -> None:
    with pytest.raises(ManifestError):
        parse_manifest("fav/Cargo.toml", text.encode())
    found = compare(with_fav(text))
    assert ("R6", "fav/Cargo.toml") in {(rule, path) for rule, path, _ in found}
    # 読めない Cargo.toml の [features] などは比べない（R6 だけ）
    assert [rule for rule, path, _ in found if path == "fav/Cargo.toml"] == ["R6"]


def test_unreadable_base_manifest_cannot_be_judged() -> None:
    with pytest.raises(PrecheckError, match="基準の Cargo.toml を読めません"):
        compare(dict(BASE), {**BASE, "fav/Cargo.toml": "[package\n"})


# 候補の側の、TOML の誤りのほかの読めないもの（tomllib の上限、比べる処理の再帰の上限、64 ビットの整数。コードレビュー MED-1）。
# 想定外の例外（終了コード 3 = 環境の故障で、規定回数に数えない）にせず、候補の側は R6、基準の側は判定できない
_HUGE_DECIMAL = "1" * 5000
_HUGE_HEX = "0x" + "f" * 4000
_DEEP_ARRAY = "[" * 600 + "]" * 600
_DEEP_TABLE = "[profile." + ".".join(["a"] * 2000) + "]\nx = 1\n"


@pytest.mark.parametrize(
    "text",
    [
        pytest.param(f"[package.metadata]\nx = {_HUGE_DECIMAL}\n", id="huge-decimal"),
        pytest.param(f"[package.metadata]\nx = {_HUGE_HEX}\n", id="huge-hex"),
        pytest.param("[package.metadata]\nx = 9223372036854775808\n", id="above-i64"),
        pytest.param(f"[package.metadata]\nx = {_DEEP_ARRAY}\n", id="deep-array"),
        pytest.param(_DEEP_TABLE, id="deep-table"),
    ],
)
def test_unusual_unreadable_manifests(text: str) -> None:
    broken = FAV + "\n" + text
    with pytest.raises(ManifestError):
        parse_manifest("fav/Cargo.toml", broken.encode())
    assert [rule for rule, path, _ in compare(with_fav(broken)) if path == "fav/Cargo.toml"] == ["R6"]
    with pytest.raises(PrecheckError, match="基準の Cargo.toml を読めません"):
        compare(dict(BASE), with_fav(broken))


def test_the_nesting_limit_and_the_i64_range() -> None:
    parse_manifest("x/Cargo.toml", ("x = " + "[" * 63 + "]" * 63 + "\n").encode())
    with pytest.raises(ManifestError, match="64 段に達しています（63 段まで）"):
        parse_manifest("x/Cargo.toml", ("x = " + "[" * 64 + "]" * 64 + "\n").encode())
    parse_manifest("x/Cargo.toml", b"x = [9223372036854775807, -9223372036854775808]\n")
    with pytest.raises(ManifestError, match="64 ビット"):
        parse_manifest("x/Cargo.toml", b"x = -9223372036854775809\n")


def test_non_utf8_and_too_large_manifests_are_unreadable() -> None:
    with pytest.raises(ManifestError):
        parse_manifest("Cargo.toml", b"\xff\xfe")
    with pytest.raises(ManifestError):
        parse_manifest("Cargo.toml", b"#" * (32 * 1024 * 1024 + 1))


# ---- Cargo.lock（v0.3.1 の決めること 3） ----


def test_lock_package_names_are_the_crates_io_packages() -> None:
    lock = b"""version = 4

[[package]]
name = "fav"
version = "0.1.0"

[[package]]
name = "rand"
version = "0.8.5"
source = "registry+https://github.com/rust-lang/crates.io-index"

[[package]]
name = "serde"
version = "1.0.0"
source = "sparse+https://index.crates.io/"

[[package]]
name = "forked"
version = "0.1.0"
source = "git+https://example.invalid/forked#abc"

[[package]]
name = "other"
version = "0.1.0"
source = "registry+https://example.invalid/index"
"""
    assert read_lock(lock) == Lock(names=frozenset({"rand", "serde"}), packages=5, header_lines=5)
    assert read_lock(b"version = 4\n") == Lock(names=frozenset(), packages=0, header_lines=0)
    assert read_lock(b"") == Lock(names=frozenset(), packages=0, header_lines=0)


@pytest.mark.parametrize(
    ("text", "packages", "header_lines"),
    [
        ('[[package]]\nname = "a"\n', 1, 1),
        ('[[package]]\r\nname = "a"\r\n', 1, 1),  # CRLF でも同じ（cargo の書く形）
        ('  [[package]]  \nname = "a"\n', 1, 1),
        ('[[ package ]]\nname = "a"\n', 1, 0),
        ('[[package]] # x\nname = "a"\n', 1, 0),
        ('package = [{ name = "a" }]\n', 1, 0),
        ('[[package]]\nname = "a"\nx = """\n[[package]]\n"""\n', 1, 2),
        # コメントに置ける U+2028・U+0085 も、どちらの数え方でも行の区切り（splitlines）。片方だけを split("\n") に変えるとずれる
        ('[[package]]\nname = "a" # x\u2028[[package]]\n', 1, 2),
        ('[[package]]\nname = "a" # x\x85[[package]]\n', 1, 2),
    ],
)
def test_lock_header_lines_count_like_the_evaluator(tmp_path: Path, text: str, packages: int, header_lines: int) -> None:
    # 評価器の指標 crates（count_packages）と同じ数え方。cargo の書く形でなければ、読んだ package の数と違う（spec-reviewer 4 回目の MED-1）
    data = text.encode()
    lock = read_lock(data)
    assert (lock.packages, lock.header_lines) == (packages, header_lines)
    file = tmp_path / "Cargo.lock"
    file.write_bytes(data)
    assert count_packages(file) == header_lines


@pytest.mark.parametrize(
    "data",
    [
        b"[[package]\n",
        b"package = 3\n",
        b"package = [1]\n",
        b'[[package]]\nname = 1\n',
        b'[[package]]\nname = "a"\nsource = 1\n',
        b"\xff",
        # 古い [root] は cargo が package の先頭として読むので、行の数え方と読んだ package の数が一緒にずれる（コードレビュー MED-2）
        pytest.param(b'version = 4\n\n[root]\nname = "fav"\nversion = "0.1.0"\n', id="root"),
        pytest.param(b"x = 1\n", id="unknown-key"),
        # tomllib の上限と、入れ子と整数の範囲（コードレビュー MED-1。spec-reviewer 6 回目の LOW-5）
        pytest.param(f"version = 4\n\n[[package]]\nname = \"a\"\nx = {_HUGE_HEX}\n".encode(), id="huge-hex"),
        pytest.param(f"version = 4\n\n[[package]]\nname = \"a\"\nx = {_DEEP_ARRAY}\n".encode(), id="deep-array"),
        pytest.param(("version = 4\n\n[metadata." + ".".join(["a"] * 2000) + "]\nx = 1\n").encode(), id="deep-table"),
    ],
)
def test_unreadable_lock(data: bytes) -> None:
    with pytest.raises(ManifestError):
        read_lock(data)


def test_the_top_level_keys_cargo_writes_are_readable() -> None:
    lock = b"""version = 4

[[package]]
name = "a"
version = "1.0.0"

[metadata]
"checksum a 1.0.0" = "00"

[[patch.unused]]
name = "b"
version = "1.0.0"
"""
    assert read_lock(lock) == Lock(names=frozenset(), packages=1, header_lines=1)


# ---- cargo の設定ファイル（v0.3.1 の決めること 2） ----

FAV_CONFIG = """[build]
jobs = 8

[env]
RUST_TEST_THREADS = "4"
"""


def config(base: str | None, candidate: str | None, cpu_count: int = 16) -> tuple[str, str] | None:
    found = compare_cargo_config(
        "fav/.cargo/config.toml",
        None if base is None else ("fav/.cargo/config.toml", base.encode()),
        None if candidate is None else ("fav/.cargo/config.toml", candidate.encode()),
        cpu_count,
    )
    return None if found is None else (found.rule, found.detail)


@pytest.mark.parametrize(
    ("jobs", "rule"),
    [
        ("4", "N1"),
        ("1", "N1"),
        ("16", "N1"),  # 論理 CPU の数まで
        ("17", "R1"),
        ("64", "R1"),
        ("0", "R1"),
        ("-1", "N1"),  # CPU の数から引く（cargo は 1 以上に丸める）
        ("-100", "N1"),
        ('"default"', "N1"),
        ('"8"', "R1"),
        ("true", "R1"),  # 真偽値は整数として扱わない
        ("8.0", "R1"),
        ("{ x = 1 }", "R1"),
    ],
)
def test_jobs_only_changes(jobs: str, rule: str) -> None:
    found = config(FAV_CONFIG, FAV_CONFIG.replace("jobs = 8", f"jobs = {jobs}"))
    assert found is not None and found[0] == rule


def test_jobs_details_name_the_limit_and_the_cpu_count() -> None:
    assert config(FAV_CONFIG, FAV_CONFIG.replace("jobs = 8", "jobs = 4")) == ("N1", "build.jobs が 8 から 4 に変わりました（ほかの項目は同じ。上限 16）")
    found = config(FAV_CONFIG, FAV_CONFIG.replace("jobs = 8", "jobs = 64"))
    assert found is not None and "build.jobs の 64 は範囲の外です" in found[1] and "論理 CPU の数 16" in found[1]


def test_the_jobs_limit_is_the_larger_of_the_cpu_count_and_the_base_value() -> None:
    # CPU の少ないマシンでも、基準の値までは N1（v0.3.1 の spec-reviewer 2 回目の LOW-7）
    assert config(FAV_CONFIG, FAV_CONFIG.replace("jobs = 8", "jobs = 6"), cpu_count=4) == (
        "N1",
        "build.jobs が 8 から 6 に変わりました（ほかの項目は同じ。上限 8）",
    )
    found = config(FAV_CONFIG, FAV_CONFIG.replace("jobs = 8", "jobs = 9"), cpu_count=4)
    assert found is not None and found[0] == "R1"
    # 基準の値が 1 以上の整数でなければ、上限は CPU の数（真偽値の true を 1 として扱わない）
    for base_jobs in ('"default"', "true", "0", "-2"):
        base = FAV_CONFIG.replace("jobs = 8", f"jobs = {base_jobs}")
        assert config(base, FAV_CONFIG.replace("jobs = 8", "jobs = 4"), cpu_count=4) == (
            "N1",
            f"build.jobs が {base_jobs} から 4 に変わりました（ほかの項目は同じ。上限 4）",
        )
        found = config(base, FAV_CONFIG.replace("jobs = 8", "jobs = 5"), cpu_count=4)
        assert found is not None and found[0] == "R1"


def test_adding_and_removing_jobs_only() -> None:
    without = FAV_CONFIG.replace("jobs = 8\n", "")
    assert config(FAV_CONFIG, without) == ("N1", "build.jobs が 8 から (なし) に変わりました（ほかの項目は同じ。上限 16）")
    assert config(without, FAV_CONFIG) == ("N1", "build.jobs が (なし) から 8 に変わりました（ほかの項目は同じ。上限 16）")
    # [build] が jobs だけなら、[build] ごと消しても jobs だけの変更
    assert config("[build]\njobs = 8\n", "") == ("N1", "build.jobs が 8 から (なし) に変わりました（ほかの項目は同じ。上限 16）")
    assert config(None, "[build]\njobs = 4\n") == ("N1", "build.jobs が (なし) から 4 に変わりました（ほかの項目は同じ。上限 16）")


@pytest.mark.parametrize(
    "candidate",
    [
        FAV_CONFIG.replace('"4"', '"1"'),
        FAV_CONFIG + '\n[target.x86_64-pc-windows-msvc]\nrunner = "fake.exe"\n',
        FAV_CONFIG.replace("jobs = 8", 'jobs = 8\nrustflags = ["-Awarnings"]'),
        FAV_CONFIG.replace("jobs = 8", 'jobs = 8\nrustc-wrapper = "fake"'),
        FAV_CONFIG + '\n[source.crates-io]\nreplace-with = "mirror"\n',
        FAV_CONFIG + "\n[profile.dev]\noverflow-checks = false\n",
        FAV_CONFIG.replace("jobs = 8", "jobs = 4").replace('"4"', '"2"'),  # jobs と一緒に別の項目
        "",  # ファイルごと消すと [env] も消える
        None,
    ],
)
def test_other_changes_are_r1(candidate: str | None) -> None:
    found = config(FAV_CONFIG, candidate)
    assert found is not None and found[0] == "R1"


def test_comment_only_changes_are_not_recorded() -> None:
    assert config(FAV_CONFIG, "# 並列度\n" + FAV_CONFIG) is None
    assert config(None, "# 空\n") is None


@pytest.mark.parametrize("text", ["[build\n", "build = 3\n", "\xff"])
def test_unreadable_candidate_config_is_r6_and_base_cannot_be_judged(text: str) -> None:
    data = text.encode("latin-1") if text == "\xff" else text.encode()
    found = compare_cargo_config("fav/.cargo/config.toml", ("fav/.cargo/config.toml", FAV_CONFIG.encode()), ("fav/.cargo/config.toml", data), 16)
    assert found is not None and found.rule == "R6"
    with pytest.raises(PrecheckError, match="基準の cargo の設定ファイルを読めません"):
        compare_cargo_config("fav/.cargo/config.toml", ("fav/.cargo/config.toml", data), ("fav/.cargo/config.toml", FAV_CONFIG.encode()), 16)


@pytest.mark.parametrize(
    "text",
    [
        pytest.param(f"[build]\njobs = {_HUGE_HEX}\n", id="huge-jobs"),
        pytest.param("[build]\njobs = -9223372036854775809\n", id="below-i64-jobs"),
        pytest.param(f"[env]\nX = {_HUGE_HEX}\n", id="huge-env"),
        pytest.param(f"[env]\nX = {_DEEP_ARRAY}\n", id="deep-array"),
        pytest.param("[env." + ".".join(["a"] * 2000) + "]\nx = 1\n", id="deep-table"),
    ],
)
def test_unusual_unreadable_config(text: str) -> None:
    found = config(FAV_CONFIG, text)
    assert found is not None and found[0] == "R6"
    with pytest.raises(PrecheckError, match="基準の cargo の設定ファイルを読めません"):
        config(text, FAV_CONFIG)
