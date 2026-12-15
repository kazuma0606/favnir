"""子プロセスに渡す環境変数と、外部のツールの場所（spec §8）。

環境変数: 候補のコード（build.rs やテスト）は評価器と同じ権限で動くので、資格情報らしいものは渡さない
（ADR-003 §2「Worker に AWS の資格情報を渡さない」）。結果を変えてしまうもの（``GIT_*``、``DATABASE_URL`` など）も渡さない。
消した変数は名前だけを結果に残す。

ツール: Windows では、名前だけで起動すると親のプロセスのカレントディレクトリから実行ファイルを探す。
起動する前に PATH の絶対パスの項目だけから探し、絶対パスにしておく。
"""

import os
from collections.abc import Mapping
from pathlib import Path

from dele.textio import child_env

_REMOVED_NAMES = frozenset({"DATABASE_URL", "PYTHONPATH", "PYTHONHOME", "PYTHONSTARTUP", "VIRTUAL_ENV"})
_REMOVED_PREFIXES = ("AWS_", "GIT_", "UV_")
_REMOVED_SUFFIXES = ("_TOKEN", "_KEY")
_REMOVED_PARTS = ("SECRET", "PASSWORD", "CREDENTIAL")
# GIT_* のうち、設定ファイルの場所を決めるだけのもの（利用者の設定として残す）。
# GIT_DIR、GIT_INDEX_FILE、GIT_CONFIG_PARAMETERS などは明示した引数を上書きするので消す
_KEPT_GIT = frozenset({"GIT_CONFIG_GLOBAL", "GIT_CONFIG_SYSTEM", "GIT_CONFIG_NOSYSTEM"})


def is_removed(name: str) -> bool:
    """子プロセスに渡さない環境変数か（大文字と小文字は区別しない）。"""
    upper = name.upper()
    if upper in _KEPT_GIT:
        return False
    return (
        upper in _REMOVED_NAMES
        or upper.startswith(_REMOVED_PREFIXES)
        or upper.endswith(_REMOVED_SUFFIXES)
        or any(part in upper for part in _REMOVED_PARTS)
    )


def filtered_env(env: Mapping[str, str]) -> tuple[dict[str, str], tuple[str, ...]]:
    """子プロセス用の環境変数（UTF-8 の指定を足したもの）と、消した変数の名前（並べたもの）。"""
    kept = {name: value for name, value in env.items() if not is_removed(name)}
    removed = tuple(sorted(name for name in env if is_removed(name)))
    return child_env(kept), removed


def find_executable(name: str, env: Mapping[str, str], *, platform: str) -> Path | None:
    """``PATH`` の絶対パスの項目だけから実行ファイルを探す（空の項目と相対パスの項目は飛ばす）。

    Windows では ``PATHEXT`` の拡張子を順に試す。見つからなければ ``None``。
    """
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
                return path
    return None


def _lookup(env: Mapping[str, str], key: str, *, platform: str) -> str | None:
    if platform != "win32":
        return env.get(key)
    return next((value for name, value in env.items() if name.upper() == key), None)
