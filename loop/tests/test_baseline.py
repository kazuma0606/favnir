"""評価の基準（baseline.toml）の読み込み。"""

from pathlib import Path

import pytest
from support import (
    BASELINE_FAV_NAMES,
    BASELINE_FAV_PATH,
    BASELINE_IGNORED,
    BASELINE_IGNORED_PATH,
    BASELINE_NAMES,
    BASELINE_NAMES_PATH,
    REPO_FILES,
    baseline_toml,
    make_dir_link,
)

import dele.evaluator.baseline
from dele.errors import ConfigError
from dele.evaluator.baseline import KnownFailure, load_baseline, packaged_baseline_path
from dele.evaluator.model import GateId
from dele.paths import find_repo_root


def evaluator_root() -> Path:
    root = find_repo_root(Path(dele.evaluator.baseline.__file__).resolve().parent)
    assert root is not None
    return root


def make_root(
    tmp_path: Path,
    names: str = REPO_FILES[BASELINE_NAMES_PATH],
    *,
    ignored: str = REPO_FILES[BASELINE_IGNORED_PATH],
    fav: str = REPO_FILES[BASELINE_FAV_PATH],
) -> Path:
    """基準の 3 つの一覧を置いた、評価器のチェックアウトの役をするディレクトリ。"""
    for relative, text in ((BASELINE_NAMES_PATH, names), (BASELINE_IGNORED_PATH, ignored), (BASELINE_FAV_PATH, fav)):
        file = tmp_path.joinpath(*relative.split("/"))
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(text.encode("utf-8"))
    return tmp_path


# --- 同梱の基準 ---


def test_packaged_baseline_is_read_from_the_evaluator_checkout() -> None:
    root = evaluator_root()

    baseline = load_baseline(root)

    assert packaged_baseline_path().is_relative_to(root / "loop" / "src" / "dele" / "evaluator")
    assert baseline.name == "2026-12-11"
    assert baseline.commit == "9f319ac677a9ea53a168f9972d7a78571986d230"
    assert baseline.test_names_path == (root / "docs/dele/measurements/data/2026-12-09-baseline-test-names.txt").resolve()
    assert len(baseline.test_names) == 4643
    assert "driver::self_tests::bootstrap_full_self_hosting" in baseline.test_names
    assert set(baseline.known_failures) == {GateId.G4}
    assert baseline.known_failures[GateId.G4].review_at == "1.0.0"
    assert load_baseline(root, version="0.9.0").known_failures == baseline.known_failures
    with pytest.raises(ConfigError, match="既知の失敗 G4 の見直し"):
        load_baseline(root, version="1.0.0")
    # 2026-12-16 に基準コミットを評価器の G3・G6 で評価して作った一覧（v0.3.0 の spec 決めること 9）
    data = root / "docs/dele/measurements/data"
    assert baseline.ignored_test_names_path == (data / "2026-12-16-baseline-ignored-test-names.txt").resolve()
    assert len(baseline.ignored_test_names) == 95
    assert "driver::self_tests::bootstrap_full_self_hosting" in baseline.ignored_test_names
    assert baseline.ignored_test_names <= baseline.test_names
    assert baseline.fav_test_names_path == (data / "2026-12-16-baseline-fav-test-names.json").resolve()
    assert {path: len(names) for path, names in baseline.fav_test_names.items()} == {
        "self/checker.fav": 47,
        "self/codegen.fav": 8,
        "self/compiler.fav": 12,
        "self/lexer.fav": 8,
        "self/parser.fav": 6,
    }
    assert dict(baseline.g5_known_errors) == {"E0024": 13}
    assert baseline.g8_generated == ("fav/tmp/**",)
    assert baseline.g8_known_issues == ("crates/favnir-wasm/Cargo.lock",)


# --- 読み込みの規則 ---


def test_minimal_baseline(tmp_path: Path) -> None:
    root = make_root(tmp_path)

    baseline = load_baseline(root, toml_text=baseline_toml())

    assert baseline.test_names == frozenset(BASELINE_NAMES)
    assert baseline.ignored_test_names == frozenset(BASELINE_IGNORED)
    assert dict(baseline.fav_test_names) == dict(BASELINE_FAV_NAMES)
    assert dict(baseline.known_failures) == {}
    assert dict(baseline.g5_known_errors) == {"E0024": 2}


def test_known_failure_is_read(tmp_path: Path) -> None:
    baseline = load_baseline(make_root(tmp_path), toml_text=baseline_toml(known_failures={"G4": "メモリ"}))

    assert dict(baseline.known_failures) == {GateId.G4: KnownFailure(reason="メモリ", review_at="1.0.0")}


@pytest.mark.parametrize(("version", "reached"), [("0.6.9", False), ("0.7.0", True), ("0.7.1", True), ("1.0.0", True), ("0.10.0", True)])
def test_review_at_is_compared_with_the_evaluator_version(tmp_path: Path, version: str, reached: bool) -> None:
    root = make_root(tmp_path)
    text = baseline_toml(known_failures={"G4": "メモリ"}, review_at="0.7.0")
    if reached:
        with pytest.raises(ConfigError, match=r"既知の失敗 G4 の見直しの時期（dele 0\.7\.0）です"):
            load_baseline(root, toml_text=text, version=version)
    else:
        assert set(load_baseline(root, toml_text=text, version=version).known_failures) == {GateId.G4}


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (("[g8]", "[g8]\nextra = 1"), "知らないキー"),
        (("[baseline]", "[surprise]\nx = 1\n\n[baseline]"), "知らないキー"),
        (('name = "test"', "name = 1"), "baseline.name"),
        (('commit = "0123456789abcdef0123456789abcdef01234567"', 'commit = "599f477"'), "40 桁"),
        (("[known_failures]", '[known_failures.G9]\nreason = "x"\nreview_at = "0.7.0"'), "知らないゲート"),
        (("[known_failures]", '[known_failures.G8]\nreason = "x"\nreview_at = "0.7.0"'), "既知の失敗にできません"),
        (("[known_failures]", '[known_failures.G1]\nreason = "x"\nreview_at = "0.7.0"'), "既知の失敗にできません"),
        (("[known_failures]", '[known_failures]\nG4 = "古い形"'), "reason と review_at の表"),
        (("[known_failures]", '[known_failures.G4]\nreason = ""\nreview_at = "0.7.0"'), "known_failures.G4.reason"),
        (("[known_failures]", '[known_failures.G4]\nreason = "x"'), "known_failures.G4.review_at"),
        (("[known_failures]", '[known_failures.G4]\nreason = "x"\nreview_at = "0.7"'), "X.Y.Z"),
        (("[known_failures]", '[known_failures.G4]\nreason = "x"\nreview_at = "v0.7.0"'), "X.Y.Z"),
        (("[known_failures]", '[known_failures.G4]\nreason = "x"\nreview_at = "0.7.0"\nowner = "me"'), "知らないキー"),
        ((f'ignored_test_names = "{BASELINE_IGNORED_PATH}"\n', ""), "baseline.ignored_test_names"),
        ((f'fav_test_names = "{BASELINE_FAV_PATH}"\n', ""), "baseline.fav_test_names"),
        ((f'fav_test_names = "{BASELINE_FAV_PATH}"', 'fav_test_names = "../fav.json"'), "相対パス"),
        (("E0024 = 2", "W017 = 2"), "E と 4 桁"),
        (("E0024 = 2", "E0024 = -1"), "0 以上の整数"),
        (("E0024 = 2", "E0024 = true"), "0 以上の整数"),
        (('generated = ["fav/tmp/**"]', 'generated = "fav/tmp/**"'), "文字列の配列"),
        (('generated = ["fav/tmp/**"]', 'generated = ["../x"]'), "相対パス"),
        (('generated = ["fav/tmp/**"]', 'generated = ["fav\\\\tmp"]'), "相対パス"),
        (('generated = ["fav/tmp/**"]', 'generated = ["/abs"]'), "相対パス"),
        ((f'test_names = "{BASELINE_NAMES_PATH}"', 'test_names = "../outside.txt"'), "相対パス"),
        ((f'test_names = "{BASELINE_NAMES_PATH}"', 'test_names = "C:/outside.txt"'), "相対パス"),
        ((f'test_names = "{BASELINE_NAMES_PATH}"', 'test_names = "missing.txt"'), "読めません"),
        (("[baseline]", "[baseline"), "TOML"),
    ],
)
def test_invalid_baseline(tmp_path: Path, change: tuple[str, str], message: str) -> None:
    text = baseline_toml().replace(change[0], change[1], 1)
    assert text != baseline_toml()

    with pytest.raises(ConfigError, match=message):
        load_baseline(make_root(tmp_path), toml_text=text)


def test_missing_baseline_table(tmp_path: Path) -> None:
    with pytest.raises(ConfigError, match=r"\[baseline\] がありません"):
        load_baseline(make_root(tmp_path), toml_text="[g8]\n")


@pytest.mark.parametrize(
    ("names", "message"),
    [
        ("", "空です"),
        ("a\n\nb\n", "2 行目"),
        ("a\na\n", "重複"),
        ("a \n", "空白"),
        ("\ufeffa\n", "BOM"),
    ],
)
def test_invalid_test_names(tmp_path: Path, names: str, message: str) -> None:
    with pytest.raises(ConfigError, match=message):
        load_baseline(make_root(tmp_path, names), toml_text=baseline_toml())


def test_test_names_must_not_escape_through_a_link(tmp_path: Path) -> None:
    root = make_root(tmp_path / "root")
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "names.txt").write_text("x\n", encoding="utf-8")
    make_dir_link(root / "linked", outside)
    text = baseline_toml().replace(f'test_names = "{BASELINE_NAMES_PATH}"', 'test_names = "linked/names.txt"')

    with pytest.raises(ConfigError, match="外を指しています"):
        load_baseline(root, toml_text=text)


@pytest.mark.parametrize("newline", ["\n", "\r\n"])
def test_test_names_accept_lf_and_crlf(tmp_path: Path, newline: str) -> None:
    # 2026-12-09 の一覧は、作業ツリーでは CRLF（core.autocrlf によって変わる）
    root = make_root(tmp_path, "".join(f"{name}{newline}" for name in BASELINE_NAMES))

    assert load_baseline(root, toml_text=baseline_toml()).test_names == frozenset(BASELINE_NAMES)


def test_the_ignored_list_may_be_empty_but_not_duplicated(tmp_path: Path) -> None:
    assert load_baseline(make_root(tmp_path, ignored=""), toml_text=baseline_toml()).ignored_test_names == frozenset()
    with pytest.raises(ConfigError, match="重複"):
        load_baseline(make_root(tmp_path, ignored="a\na\n"), toml_text=baseline_toml())


def test_fav_lists_may_be_empty_and_keep_duplicates(tmp_path: Path) -> None:
    fav = '{"self/lexer.fav": [], "self/parser.fav": ["a", "a", "g :: b"]}'
    baseline = load_baseline(make_root(tmp_path, fav=fav), toml_text=baseline_toml())
    assert dict(baseline.fav_test_names) == {"self/lexer.fav": (), "self/parser.fav": ("a", "a", "g :: b")}


@pytest.mark.parametrize(
    ("fav", "message"),
    [
        ("{", "JSON として読めません"),
        ('["self/lexer.fav"]', "空でない表"),
        ("{}", "空でない表"),
        ('{"self/lexer.fav": "a"}', "名前の配列"),
        ('{"self/lexer.fav": [""]}', "空でない文字列"),
        ('{"self/lexer.fav": [1]}', "空でない文字列"),
        ('{"self/lexer.fav": [], "self/lexer.fav": []}', "重複"),
        ('{"../lexer.fav": []}', "相対パス"),
        ('\ufeff{"self/lexer.fav": []}', "BOM"),
    ],
)
def test_invalid_fav_test_names(tmp_path: Path, fav: str, message: str) -> None:
    with pytest.raises(ConfigError, match=message):
        load_baseline(make_root(tmp_path, fav=fav), toml_text=baseline_toml())
