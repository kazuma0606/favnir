"""子に渡せる名前と、外部ツールを探せる場所を限定する（ADR-007）。"""

import os
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path

from dele.errors import ConfigError
from dele.textio import child_env

_OS = {
    "PYTHONUTF8", "PYTHONIOENCODING", "PATH", "PATHEXT", "SYSTEMROOT", "WINDIR", "SYSTEMDRIVE", "COMSPEC", "TEMP", "TMP", "TMPDIR",
    "USERPROFILE", "APPDATA", "LOCALAPPDATA", "HOME", "HOMEDRIVE", "HOMEPATH", "PROGRAMFILES", "PROGRAMFILES(X86)",
    "PROGRAMDATA", "LANG", "LC_ALL", "LC_CTYPE", "TZ", "XDG_CACHE_HOME",
}
_BUILD = {
    "RUSTUP_HOME", "RUSTUP_TOOLCHAIN", "CARGO_HOME", "CARGO_NET_OFFLINE", "CARGO_INCREMENTAL",
    "CARGO_BUILD_JOBS", "CARGO_PROFILE_DEV_DEBUG", "CARGO_PROFILE_TEST_DEBUG", "RUST_TEST_THREADS", "RUST_MIN_STACK",
    "INCLUDE", "LIB", "LIBPATH", "VCTOOLSINSTALLDIR", "WINDOWSSDKDIR", "WINDOWSSDKVERSION",
}
_GIT = {"GIT_CONFIG_GLOBAL", "GIT_CONFIG_SYSTEM", "GIT_CONFIG_NOSYSTEM", "GIT_TERMINAL_PROMPT",
        "GIT_NO_LAZY_FETCH", "GIT_ALLOW_PROTOCOL", "GIT_NO_REPLACE_OBJECTS"}
_ALLOWED = _OS | _BUILD | _GIT
_TOOLS = (
    "bwrap", "git", "cargo", "rustc", "cargo-clippy", "clippy-driver", "wasm-pack", "wasm-bindgen", "wasm-opt", "openssl",
    "gcc", "g++", "clang", "cc", "c++", "ar", "ld", "make", "cmake", "ninja", "pkg-config",
    "cl", "link", "rc", "cmd", "nvidia-smi",
)


def is_removed(name: str) -> bool:
    return name.upper() not in _ALLOWED


def filtered_env(env: Mapping[str, str]) -> tuple[dict[str, str], tuple[str, ...]]:
    """許可リスト以外の設定を渡さない。外部からのコンパイラフラグも引き継がない。"""
    kept = {name: value for name, value in env.items() if not is_removed(name)}
    if env.get("CXXFLAGS") == "":
        kept["CXXFLAGS"] = ""
    removed = tuple(sorted(name for name in env if name not in kept))
    return child_env(kept), removed


def restricted_env(
    env: Mapping[str, str], blocked: Sequence[Path], *, platform: str = sys.platform,
) -> dict[str, str]:
    """本番用。ツールを含む絶対パスのうち、候補や評価器、仮想環境の外だけを使う。"""
    allowed, _ = filtered_env(env)
    result = {name: value for name, value in allowed.items() if name.upper() not in _GIT | {"PATH", "PATHEXT", "COMSPEC"}}
    excluded = [root.resolve() for root in blocked]
    if sys.prefix != sys.base_prefix:
        excluded.append(Path(sys.prefix).resolve())
    folders: list[str] = []
    suffix = ".exe" if platform == "win32" else ""
    for entry in (_lookup(env, "PATH", platform=platform) or "").split(os.pathsep):
        directory = Path(entry)
        if not directory.is_absolute():
            continue
        resolved = directory.resolve()
        if (any(part.lower() == ".venv" for part in resolved.parts) or str(resolved) in folders
                or any(resolved.is_relative_to(root) for root in excluded)):
            continue
        if any((resolved / (name + suffix)).is_file() for name in _TOOLS):
            for name in _TOOLS:
                tool = resolved / (name + suffix)
                if tool.is_file() and any(tool.resolve().is_relative_to(root) for root in excluded):
                    raise ConfigError("外部ツールが分離すべき場所を指しています")
            folders.append(str(resolved))
    result.update(
        PATH=os.pathsep.join(folders), GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
        GIT_TERMINAL_PROMPT="0", GIT_NO_LAZY_FETCH="1", GIT_ALLOW_PROTOCOL="", GIT_NO_REPLACE_OBJECTS="1",
    )
    if platform == "win32":
        result["PATHEXT"] = ".EXE"
        if root := _lookup(env, "SystemRoot", platform=platform):
            result["COMSPEC"] = str(Path(root) / "System32" / "cmd.exe")
    else:
        # fav/.cargo/config.toml にある MSVC 専用の値を Linux へ渡さない。
        result["CXXFLAGS"] = ""
    return result


def find_executable(name: str, env: Mapping[str, str], *, platform: str) -> Path | None:
    """PATH の絶対パスだけを調べる。cmd.exe に引数を解釈させない。"""
    path_value = _lookup(env, "PATH", platform=platform) or ""
    if platform == "win32":
        extensions = [ext for ext in (_lookup(env, "PATHEXT", platform=platform) or ".COM;.EXE;.BAT;.CMD").split(";") if ext]
        names = [name] if Path(name).suffix.upper() in {ext.upper() for ext in extensions} else [name + ext for ext in extensions]
    else:
        names = [name]
    for entry in path_value.split(os.pathsep):
        directory = Path(entry)
        if entry == "" or not directory.is_absolute():
            continue
        for candidate in names:
            path = directory / candidate
            if path.is_file() and (platform == "win32" or os.access(path, os.X_OK)):
                if platform == "win32" and path.suffix.lower() in {".bat", ".cmd"}:
                    raise ConfigError("外部コマンドに .bat・.cmd は使用できません")
                return path
    return None


def _lookup(env: Mapping[str, str], key: str, *, platform: str) -> str | None:
    if platform != "win32":
        return env.get(key)
    return next((value for name, value in env.items() if name.upper() == key.upper()), None)
