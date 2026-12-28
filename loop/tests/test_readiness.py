"""候補の判定に入る前に、実行先の条件を確かめる。"""

import json
import os
from pathlib import Path

import pytest
from support import EvalSetup

from dele.errors import ConfigError
from dele.evaluator.model import GateId
from dele.evaluator.run import evaluate, prepare
from dele.evaluator.environ import filtered_env, find_executable, restricted_env
from dele.resources import readiness as ready
from dele.resources.budget import ResourceStop


def test_allowlist_drops_new_secrets_and_untrusted_build_overrides() -> None:
    denied = ("PRIVATE_PAT", "HOST_APIKEY", "SOME_PASSPHRASE", "INDEX_URL", "RUSTFLAGS", "LD_PRELOAD",
              "RUSTC_WRAPPER", "CARGO_TARGET_X86_64_UNKNOWN_LINUX_GNU_RUNNER", "PYTHONPATH",
              "CARGO_BUILD_RUSTC", "CARGO_REGISTRIES_PRIVATE_TOKEN", "CXXFLAGS", "UNRECOGNIZED")
    env, removed = filtered_env({**dict.fromkeys(denied, "not for a child"), "CARGO_BUILD_JOBS": "3"})
    assert env["CARGO_BUILD_JOBS"] == "3" and set(removed) == set(denied)
    assert not set(env).intersection(denied)


def test_path_uses_only_trusted_tool_directories_and_preserves_rustup_shims(tmp_path: Path) -> None:
    bad, venv, safe, other = (tmp_path / key for key in ("candidate", "project/.venv/bin", "tool", "other"))
    for directory in (bad, venv, safe, other):
        directory.mkdir(parents=True)
        if directory != other:
            exe = directory / "cargo"
            exe.write_bytes(b"tool")
            exe.chmod(0o700)
    env = {"PATH": os.pathsep.join(("", ".", str(bad), str(venv), str(safe), str(other), str(safe))),
           "GIT_CONFIG_GLOBAL": "untrusted", "CXXFLAGS": "-include evil"}
    kept = restricted_env(env, (bad,), platform="linux")
    assert kept["PATH"] == str(safe)
    assert kept["GIT_CONFIG_GLOBAL"] == os.devnull and kept["CXXFLAGS"] == ""
    assert env["GIT_CONFIG_GLOBAL"] == "untrusted"  # 呼び出し側は変えない。


@pytest.mark.parametrize("suffix", [".bat", ".CMD"])
def test_windows_command_scripts_are_not_executables(tmp_path: Path, suffix: str) -> None:
    (tmp_path / f"git{suffix}").write_bytes(b"")
    with pytest.raises(ConfigError):
        find_executable("git", {"PATH": str(tmp_path), "PATHEXT": suffix}, platform="win32")


@pytest.mark.parametrize("path", [
    "fav.toml", ".clippy.toml", "clippy.toml", "rust-toolchain", "rust-toolchain.toml",
    ".cargo/config", ".cargo/config.toml", "Cargo.toml",
])
def test_settings_can_be_found_above_the_parent(tmp_path: Path, path: str) -> None:
    candidate = tmp_path / "store/w/id"
    candidate.mkdir(parents=True)
    config = tmp_path / path
    config.parent.mkdir(exist_ok=True)
    config.write_bytes(b"[workspace]\n")
    with pytest.raises(ResourceStop) as error:
        ready.check_ancestors(candidate, tmp_path / "cargo")
    assert not error.value.limit and error.value.code == "settings"


def test_non_workspace_manifest_is_allowed_and_cargo_home_is_checked(tmp_path: Path) -> None:
    candidate = tmp_path / "candidate"
    candidate.mkdir()
    cargo = tmp_path / "cargo-home"
    cargo.mkdir()
    (tmp_path / "Cargo.toml").write_bytes(b'[package]\nname = "ok"\n')
    ready.check_ancestors(candidate, cargo)
    (cargo / "config").write_bytes(b"")
    with pytest.raises(ResourceStop):
        ready.check_ancestors(candidate, cargo)


def test_unreadable_manifest_is_an_environment_problem(tmp_path: Path) -> None:
    (tmp_path / "Cargo.toml").write_bytes(b"[not valid")
    with pytest.raises(ResourceStop):
        ready.check_ancestors(tmp_path / "candidate", tmp_path / "cargo-home")


def test_only_the_version_from_the_lock_is_accepted() -> None:
    lock = b'[[package]]\nname = "wasm-bindgen"\nversion = "0.2.121"\n'
    assert ready.check_bindgen(lock, "wasm-bindgen 0.2.121") == "0.2.121"
    for bad in (b"", b"[", lock + lock):
        with pytest.raises(ResourceStop):
            ready.check_bindgen(bad, "wasm-bindgen 0.2.121")
    for actual in ("wasm-bindgen 0.2.130", "wasm-bindgen 0.2.1210", "", None):
        with pytest.raises(ResourceStop):
            ready.check_bindgen(lock, actual)


def test_probe_creates_no_residue_and_stops_if_destination_is_not_a_directory(tmp_path: Path) -> None:
    cache = tmp_path / "cache"
    cache.mkdir()
    ready.check_writable(cache)
    assert not list(cache.iterdir())
    file = cache / "file"
    file.write_bytes(b"already here")
    with pytest.raises(ResourceStop):
        ready.check_writable(file)
    assert file.read_bytes() == b"already here"


def test_gpu_probe_no_device_idle_busy_and_unknown() -> None:
    assert ready.gpu_state(False, None) == "absent"
    assert ready.gpu_state(True, "") == "idle"
    for active in (None, "123", "[Not Supported]", "GPU-0\n456\n"):
        with pytest.raises(ResourceStop) as error:
            ready.gpu_state(True, active)
        assert error.value.code == "gpu" and not error.value.limit


def test_io_requires_an_actual_descriptor_and_closes_it(monkeypatch: pytest.MonkeyPatch) -> None:
    closed: list[int] = []
    monkeypatch.setattr(ready.os, "close", closed.append)
    ready.check_io(lambda: 18)
    assert closed == [18]
    with pytest.raises(ResourceStop) as error:
        ready.check_io(lambda: -1)
    assert error.value.code == "io_uring" and closed == [18]


def test_no_secrets_in_reported_tool_versions_or_probe_errors() -> None:
    with pytest.raises(ResourceStop) as error:
        ready.check_bindgen(b"", "wasm-bindgen SECRET")
    assert "SECRET" not in json.dumps(str(error.value))


def test_no_openssl_is_reported_before_running_a_candidate(
    eval_setup: EvalSetup, monkeypatch: pytest.MonkeyPatch,
) -> None:
    def missing(name: str, *args: object, **kwargs: object) -> Path | None:
        return None if name == "openssl" else Path("ok")

    def available(*args: object, **kwargs: object) -> str:
        return "ok"

    monkeypatch.setattr(ready, "find_executable", missing)
    monkeypatch.setattr(ready, "check_io", lambda: None)
    monkeypatch.setattr(ready, "check_gpu", available)
    monkeypatch.setattr(ready, "capture", available)
    eval_setup.env["HOME"] = str(eval_setup.root)
    eval_setup.env["CARGO_HOME"] = str(eval_setup.root / "cargo")
    context = eval_setup.context()
    request = prepare(eval_setup.options(gates=(GateId.G3,)), context)
    with pytest.raises(ResourceStop, match="openssl"):
        ready.inspect_environment(request, context)
    assert not eval_setup.scenario.calls()


def test_gate_memory_stop_does_not_start_more_commands(
    eval_setup: EvalSetup, monkeypatch: pytest.MonkeyPatch,
) -> None:
    def memory(*args: object, **kwargs: object) -> None:
        raise ResourceStop("memory", "上限", limit=True)

    from dele.evaluator.gates import Session

    monkeypatch.setattr(Session, "run", memory)
    context = eval_setup.context()
    request = prepare(eval_setup.options(gates=(GateId.G1, GateId.G2)), context)
    with pytest.raises(ResourceStop, match="上限"):
        evaluate(request, context)


@pytest.mark.parametrize("source", ["HOME", "USERPROFILE", "missing", "relative"])
def test_favnir_cache_must_be_writable_in_the_home_seen_by_favnir(
    eval_setup: EvalSetup, monkeypatch: pytest.MonkeyPatch, source: str,
) -> None:
    env = eval_setup.env
    env.pop("HOME", None)
    env.pop("USERPROFILE", None)
    env["CARGO_HOME"] = str(eval_setup.root / "cargo")
    if source in {"HOME", "USERPROFILE"}:
        env["USERPROFILE"] = str(eval_setup.root)
        env[source] = str(eval_setup.root / "blocked")
    elif source == "relative":
        env["HOME"] = "."
    blocked = eval_setup.root / "blocked/.fav"
    blocked.mkdir(parents=True)
    (blocked / "cache").write_bytes(b"file")
    monkeypatch.setattr(ready, "check_io", lambda: None)
    context = eval_setup.context()
    request = prepare(eval_setup.options(gates=(GateId.G3,)), context)
    with pytest.raises(ResourceStop) as error:
        ready.inspect_environment(request, context)
    assert error.value.code == "write" and not error.value.limit
    assert not eval_setup.scenario.calls() and (blocked / "cache").read_bytes() == b"file"
