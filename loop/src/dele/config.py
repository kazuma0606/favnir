"""ループの設定。扱うのは、実行時の状態の置き場（``state_dir``）だけ。

状態の置き場は、上から順に強い。

1. ``--state-dir``（相対パスはカレントディレクトリが基準）
2. 環境変数 ``DELE_STATE_DIR``（空文字は未設定とみなす。相対パスはカレントディレクトリが基準）
3. ``--config`` の TOML の ``[paths] state_dir``（相対パスは設定ファイルのあるディレクトリが基準）
4. 既定値（Windows は ``%LOCALAPPDATA%\\dele``、その他は ``$XDG_STATE_HOME/dele`` か ``~/.local/state/dele``）

指定されたものは、上書きされるものも含めてすべて検証する（誤りを隠さない）。

状態の置き場は、リポジトリ（ルート、git ディレクトリ、共通の git ディレクトリ）と、どちらの向きにも重なってはいけない（ADR-001）。
Worker はリポジトリを書き換えるので、状態がリポジトリの中にあると Worker が状態を壊せる。
逆に、リポジトリを含む場所を状態の置き場にすると、後のバージョンで状態の置き場の下を掃除するときにリポジトリが巻き込まれる。
worktree のチェックアウトでは ``.git`` がファイルになり、本当の git ディレクトリがルートの外にあるので、それも守る（v0.2.0）。

判定は :func:`resolve_config` にまとめ、環境から読む値はすべて引数で受け取る（テストで差し替えるため）。
"""

import os
import sys
import tomllib
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import cast

from dele.errors import ConfigError
from dele.paths import (
    HomeGetter,
    absolute_path_arg,
    check_drive_letter,
    find_git_dirs,
    find_repo_root,
    get_home,
    normalize,
    overlaps,
    resolve_path_arg,
)

__all__ = [
    "ENV_STATE_DIR",
    "Config",
    "ConfigError",
    "HomeGetter",
    "Source",
    "default_state_dir",
    "find_repo_root",
    "load_config",
    "resolve_config",
]

ENV_STATE_DIR = "DELE_STATE_DIR"

_UTF8_BOM = b"\xef\xbb\xbf"
_MAX_CONFIG_BYTES = 1024 * 1024
_TOP_LEVEL_KEYS = frozenset({"paths"})
_PATHS_KEYS = frozenset({"state_dir"})


class Source(StrEnum):
    """値の出どころ。"""

    CLI = "cli"
    ENV = "env"
    FILE = "file"
    DEFAULT = "default"


@dataclass(frozen=True)
class Config:
    """有効な設定。state_dir_given はリンクをたどる前、ほかは正規化済みの絶対パス。"""

    state_dir: Path
    state_dir_given: Path
    state_dir_source: Source
    config_file: Path | None
    repo_root: Path | None
    git_dirs: tuple[Path, ...]


def default_state_dir(env: Mapping[str, str], platform: str, home: HomeGetter) -> Path:
    """状態の置き場の既定値を返す。上位の指定が無いときだけ呼ぶ。"""
    if platform == "win32":
        base = env.get("LOCALAPPDATA", "")
        if base == "":
            raise ConfigError(
                "LOCALAPPDATA が設定されていません。"
                f"--state-dir か {ENV_STATE_DIR} で状態の置き場を指定してください"
            )
        base_path = Path(base)
        if not base_path.is_absolute():
            raise ConfigError(f"LOCALAPPDATA が絶対パスではありません: {base!r}")
        return base_path / "dele"
    xdg = env.get("XDG_STATE_HOME", "")
    if xdg != "" and Path(xdg).is_absolute():
        return Path(xdg) / "dele"
    return get_home(home, what="既定の状態の置き場") / ".local" / "state" / "dele"


def resolve_config(
    *,
    cli_state_dir: str | None,
    config_path: str | None,
    env: Mapping[str, str],
    cwd: Path,
    platform: str,
    home: HomeGetter,
    repo_root: Path | None,
) -> Config:
    """指定と環境から有効な設定を決める。誤りは :class:`ConfigError` で知らせる。

    ``home`` は、``~`` を展開するときと、Windows 以外の既定値を計算するときだけ呼ぶ。
    ``repo_root`` が ``None`` なら重なりを確かめない（単体テスト用。:func:`load_config` は ``None`` を渡さない）。
    """
    resolved_repo_root = None if repo_root is None else normalize(repo_root, what="リポジトリのルート")
    git_dirs = () if resolved_repo_root is None else find_git_dirs(resolved_repo_root)
    protected = () if resolved_repo_root is None else (resolved_repo_root, *git_dirs)

    config_file: Path | None = None
    candidates: list[tuple[Path, Source]] = []
    if cli_state_dir is not None:
        candidates.append((absolute_path_arg(cli_state_dir, base=cwd, home=home, what="--state-dir"), Source.CLI))
    env_state_dir = env.get(ENV_STATE_DIR, "")
    if env_state_dir != "":
        candidates.append((absolute_path_arg(env_state_dir, base=cwd, home=home, what=ENV_STATE_DIR), Source.ENV))
    if config_path is not None:
        config_file = resolve_path_arg(config_path, base=cwd, home=home, what="--config")
        file_state_dir = _read_config_file(config_file, home=home)
        if file_state_dir is not None:
            candidates.append((file_state_dir, Source.FILE))
    if not candidates:
        default = default_state_dir(env, platform, home)
        candidates.append((default, Source.DEFAULT))

    # 上書きされるものも含めて、指定された場所をすべて検証する
    normalized = [normalize(path, what="状態の置き場") for path, _ in candidates]
    for candidate in normalized:
        _check_state_dir_location(candidate, protected)

    given, source = candidates[0]
    return Config(
        state_dir=normalized[0],
        state_dir_given=given,
        state_dir_source=source,
        config_file=config_file,
        repo_root=resolved_repo_root,
        git_dirs=git_dirs,
    )


def load_config(*, state_dir: str | None, config_path: str | None) -> Config:
    """実際の環境の値を集めて :func:`resolve_config` に渡す。

    dele はリポジトリのチェックアウトから実行する前提なので、チェックアウトが見つからなければ :class:`ConfigError`
    （v0.1.0 では重なりの確認を黙って飛ばしていた）。
    """
    repo_root = find_repo_root(Path(__file__).resolve().parent)
    if repo_root is None:
        raise ConfigError("dele のチェックアウトが見つかりません。dele はリポジトリのチェックアウトから実行してください")
    return resolve_config(
        cli_state_dir=state_dir,
        config_path=config_path,
        env=os.environ,
        cwd=Path.cwd(),
        platform=sys.platform,
        home=Path.home,
        repo_root=repo_root,
    )


def _check_state_dir_location(state_dir: Path, protected: Sequence[Path]) -> None:
    check_drive_letter(state_dir, what="状態の置き場")
    for place in protected:
        if overlaps(state_dir, place):
            raise ConfigError(
                "状態の置き場とリポジトリが重なっています。リポジトリの外で、リポジトリを含まない場所を指定してください"
                f"（状態の置き場: {state_dir}、リポジトリ: {place}）"
            )


def _read_config_file(path: Path, *, home: HomeGetter) -> Path | None:
    """設定ファイルを読み、``[paths] state_dir`` を返す。書かれていなければ ``None``。"""
    try:
        with path.open("rb") as file:
            data = file.read(_MAX_CONFIG_BYTES + 1)
    except OSError as error:
        reason = error.strerror or str(error)
        raise ConfigError(f"設定ファイルを読めません: {path}: {reason}") from error
    if len(data) > _MAX_CONFIG_BYTES:
        raise ConfigError(f"設定ファイルが大きすぎます（上限 {_MAX_CONFIG_BYTES} バイト）: {path}")
    if data.startswith(_UTF8_BOM):
        raise ConfigError(f"設定ファイルが BOM 付きです。BOM なしの UTF-8 で保存してください: {path}")
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError as error:
        raise ConfigError(
            f"設定ファイルが UTF-8 ではありません。BOM なしの UTF-8 で保存してください: {path}"
        ) from error
    try:
        document = tomllib.loads(text)
    except tomllib.TOMLDecodeError as error:
        raise ConfigError(f"設定ファイルを TOML として読めません: {path}: {error}") from error
    except RecursionError as error:
        raise ConfigError(f"設定ファイルの入れ子が深すぎます: {path}") from error

    unknown = sorted(set(document) - _TOP_LEVEL_KEYS)
    if unknown:
        names = ", ".join(repr(key) for key in unknown)
        raise ConfigError(f"設定ファイルに知らないキーがあります: {names}（{path}）")
    if "paths" not in document:
        return None
    paths_value: object = document["paths"]
    if not isinstance(paths_value, dict):
        raise ConfigError(f"設定ファイルの paths は表でなければなりません（{path}）")
    paths = cast(dict[str, object], paths_value)

    unknown = sorted(set(paths) - _PATHS_KEYS)
    if unknown:
        names = ", ".join(repr(f"paths.{key}") for key in unknown)
        raise ConfigError(f"設定ファイルに知らないキーがあります: {names}（{path}）")
    if "state_dir" not in paths:
        return None
    state_dir = paths["state_dir"]
    if not isinstance(state_dir, str):
        raise ConfigError(f"設定ファイルの paths.state_dir は文字列でなければなりません（{path}）")
    return absolute_path_arg(state_dir, base=path.parent, home=home, what=f"設定ファイルの paths.state_dir（{path}）")
