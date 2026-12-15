"""評価の基準（baseline.toml）の読み込み。"""

from pathlib import Path

import pytest
from support import BASELINE_NAMES, BASELINE_NAMES_PATH, baseline_toml, make_dir_link

import dele.evaluator.baseline
from dele.errors import ConfigError
from dele.evaluator.baseline import load_baseline, packaged_baseline_path
from dele.evaluator.model import GateId
from dele.paths import find_repo_root


def evaluator_root() -> Path:
    root = find_repo_root(Path(dele.evaluator.baseline.__file__).resolve().parent)
    assert root is not None
    return root


def make_root(tmp_path: Path, names: str = "".join(f"{name}\n" for name in BASELINE_NAMES)) -> Path:
    file = tmp_path.joinpath(*BASELINE_NAMES_PATH.split("/"))
    file.parent.mkdir(parents=True)
    file.write_bytes(names.encode("utf-8"))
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
    assert dict(baseline.g5_known_errors) == {"E0024": 13}
    assert baseline.g8_generated == ("fav/tmp/**",)
    assert baseline.g8_known_issues == ("crates/favnir-wasm/Cargo.lock",)


# --- 読み込みの規則 ---


def test_minimal_baseline(tmp_path: Path) -> None:
    root = make_root(tmp_path)

    baseline = load_baseline(root, toml_text=baseline_toml())

    assert baseline.test_names == frozenset(BASELINE_NAMES)
    assert dict(baseline.known_failures) == {}
    assert dict(baseline.g5_known_errors) == {"E0024": 2}


def test_known_failure_is_read(tmp_path: Path) -> None:
    baseline = load_baseline(make_root(tmp_path), toml_text=baseline_toml(known_failures={"G4": "メモリ"}))

    assert dict(baseline.known_failures) == {GateId.G4: "メモリ"}


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (("[g8]", "[g8]\nextra = 1"), "知らないキー"),
        (("[baseline]", "[surprise]\nx = 1\n\n[baseline]"), "知らないキー"),
        (('name = "test"', "name = 1"), "baseline.name"),
        (('commit = "0123456789abcdef0123456789abcdef01234567"', 'commit = "599f477"'), "40 桁"),
        (("[known_failures]", '[known_failures]\nG9 = "x"'), "知らないゲート"),
        (("[known_failures]", '[known_failures]\nG8 = "x"'), "既知の失敗にできません"),
        (("[known_failures]", '[known_failures]\nG1 = "x"'), "既知の失敗にできません"),
        (("[known_failures]", '[known_failures]\nG4 = ""'), "known_failures.G4"),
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
