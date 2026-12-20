"""子プロセスの環境変数と、ツールの場所の解決（spec §8）。"""

import os
from pathlib import Path

import pytest

from dele.evaluator.environ import filtered_env, find_executable, is_removed
from dele.evaluator.run import resolve_tools


@pytest.mark.parametrize(
    "name",
    [
        "AWS_SECRET_ACCESS_KEY",
        "aws_profile",
        "GITHUB_TOKEN",
        "ANTHROPIC_API_KEY",
        "MY_SECRET_VALUE",
        "DB_PASSWORD",
        "GOOGLE_APPLICATION_CREDENTIALS",
        "DATABASE_URL",
        "GIT_DIR",
        "GIT_INDEX_FILE",
        "GIT_CONFIG_PARAMETERS",
        "PYTHONPATH",
        "VIRTUAL_ENV",
        "UV_PROJECT_ENVIRONMENT",
    ],
)
def test_removed_names(name: str) -> None:
    assert is_removed(name)


@pytest.mark.parametrize(
    "name",
    ["PATH", "Path", "HOME", "USERPROFILE", "CARGO_HOME", "RUSTUP_HOME", "GIT_CONFIG_GLOBAL", "GIT_CONFIG_NOSYSTEM", "SystemRoot"],
)
def test_kept_names(name: str) -> None:
    assert not is_removed(name)


def test_filtered_env_adds_utf8_and_lists_removed_names() -> None:
    env, removed = filtered_env({"PATH": "p", "GITHUB_TOKEN": "t", "AWS_REGION": "r", "PYTHONUTF8": "0"})

    assert env == {"PATH": "p", "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"}
    assert removed == ("AWS_REGION", "GITHUB_TOKEN")


def make_exe(directory: Path, name: str) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / name
    path.write_bytes(b"")
    path.chmod(0o755)
    return path


def test_find_executable_uses_pathext_on_windows(tmp_path: Path) -> None:
    expected = make_exe(tmp_path / "bin", "cargo.EXE")

    found = find_executable("cargo", {"PATH": str(tmp_path / "bin"), "PATHEXT": ".COM;.EXE"}, platform="win32")

    assert found is not None and found.name.lower() == "cargo.exe"
    assert found.parent == expected.parent


def test_find_executable_skips_relative_and_empty_entries(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # カレントディレクトリからの相対パス（. など）の項目に置いたものは使わない
    monkeypatch.chdir(tmp_path)
    # Linux では .exe と .EXE は別のファイルなので、既定の PATHEXT に合わせる。
    name = "cargo.exe" if os.name == "nt" else "cargo.EXE"
    make_exe(tmp_path, name)
    make_exe(tmp_path / "rel", name)
    later = make_exe(tmp_path / "abs", name)
    path = os.pathsep.join(["", ".", "rel", str(tmp_path / "abs")])

    assert find_executable("cargo", {"PATH": path}, platform="win32") == later


def test_find_executable_reads_path_case_insensitively_on_windows(tmp_path: Path) -> None:
    expected = make_exe(tmp_path / "bin", "git.exe" if os.name == "nt" else "git.EXE")

    assert find_executable("git", {"Path": str(tmp_path / "bin")}, platform="win32") == expected


def test_find_executable_returns_none_when_missing(tmp_path: Path) -> None:
    assert find_executable("cargo", {"PATH": str(tmp_path)}, platform="win32") is None
    assert find_executable("cargo", {}, platform="win32") is None


def test_find_executable_on_posix_uses_the_bare_name(tmp_path: Path) -> None:
    expected = make_exe(tmp_path / "bin", "cargo")

    assert find_executable("cargo", {"PATH": str(tmp_path / "bin")}, platform="linux") == expected


def test_resolve_tools_makes_absolute_paths_or_keeps_names(tmp_path: Path) -> None:
    cargo = make_exe(tmp_path / "bin", "cargo.exe")

    tools = resolve_tools({"PATH": str(tmp_path / "bin"), "PATHEXT": ".exe"}, platform="win32")

    assert tools.cargo == (str(cargo),)
    assert tools.git == ("git",)
    assert tools.fav is None
