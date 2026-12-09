"""ループの設定。v0.1.0 で扱うのは、実行時の状態の置き場（``state_dir``）だけ。

状態の置き場は、上から順に強い。

1. ``--state-dir``（相対パスはカレントディレクトリが基準）
2. 環境変数 ``DELE_STATE_DIR``（空文字は未設定とみなす。相対パスはカレントディレクトリが基準）
3. ``--config`` の TOML の ``[paths] state_dir``（相対パスは設定ファイルのあるディレクトリが基準）
4. 既定値（Windows は ``%LOCALAPPDATA%\\dele``、その他は ``$XDG_STATE_HOME/dele`` か ``~/.local/state/dele``）

指定されたものは、上書きされるものも含めてすべて検証する（誤りを隠さない）。

状態の置き場とリポジトリは、どちらの向きにも重なってはいけない（ADR-001）。
Worker はリポジトリを書き換えるので、状態がリポジトリの中にあると Worker が状態を壊せる。
逆に、リポジトリを含む場所を状態の置き場にすると、後のバージョンで状態の置き場の下を掃除するときにリポジトリが巻き込まれる。
重なりは、正規化したパスの比較と、実在する部分についての同じ実体かどうかの比較（``os.path.samefile``）の両方で調べる。

判定は :func:`resolve_config` にまとめ、環境から読む値はすべて引数で受け取る（テストで差し替えるため）。
"""

import os
import re
import sys
import tomllib
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path, PureWindowsPath
from typing import cast

ENV_STATE_DIR = "DELE_STATE_DIR"

_UTF8_BOM = b"\xef\xbb\xbf"
_MAX_CONFIG_BYTES = 1024 * 1024
_TOP_LEVEL_KEYS = frozenset({"paths"})
_PATHS_KEYS = frozenset({"state_dir"})
_CONTROL_CHARS = re.compile(r"[\x00-\x1f\x7f]")
# %NAME%、$NAME、${NAME} の形。環境変数は展開しないので、黙って文字どおりのパスにしないようエラーにする
_ENV_VAR_FORMS = re.compile(r"%[^%\\/]+%|\$\{?[A-Za-z_]")
_DRIVE_LETTER = re.compile(r"[A-Za-z]:")
_EXTENDED_PREFIX = "\\\\?\\"
_EXTENDED_UNC_PREFIX = "\\\\?\\UNC\\"

type HomeGetter = Callable[[], Path]


class Source(StrEnum):
    """値の出どころ。"""

    CLI = "cli"
    ENV = "env"
    FILE = "file"
    DEFAULT = "default"


class ConfigError(Exception):
    """設定の誤り。CLI は終了コード 2 で止める。"""


@dataclass(frozen=True)
class Config:
    """有効な設定。パスはすべて正規化した絶対パス。"""

    state_dir: Path
    state_dir_source: Source
    config_file: Path | None
    repo_root: Path | None


def find_repo_root(start: Path) -> Path | None:
    """``start`` から上にたどって ``.git``（ディレクトリかファイル）のあるディレクトリを返す。"""
    for directory in (start, *start.parents):
        if (directory / ".git").exists():
            return directory
    return None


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
    return _get_home(home, what="既定の状態の置き場") / ".local" / "state" / "dele"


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
    """
    resolved_repo_root = None if repo_root is None else _normalize(repo_root, what="リポジトリのルート")

    config_file: Path | None = None
    candidates: list[tuple[Path, Source]] = []
    if cli_state_dir is not None:
        candidates.append((_absolute(cli_state_dir, base=cwd, home=home, what="--state-dir"), Source.CLI))
    env_state_dir = env.get(ENV_STATE_DIR, "")
    if env_state_dir != "":
        candidates.append((_absolute(env_state_dir, base=cwd, home=home, what=ENV_STATE_DIR), Source.ENV))
    if config_path is not None:
        config_file = _absolute(config_path, base=cwd, home=home, what="--config")
        file_state_dir = _read_config_file(config_file, home=home)
        if file_state_dir is not None:
            candidates.append((file_state_dir, Source.FILE))
    if not candidates:
        default = _normalize(default_state_dir(env, platform, home), what="既定の状態の置き場")
        candidates.append((default, Source.DEFAULT))

    # 上書きされるものも含めて、指定された場所をすべて検証する
    for candidate, _ in candidates:
        _check_state_dir_location(candidate, resolved_repo_root)

    state_dir, source = candidates[0]
    return Config(
        state_dir=state_dir,
        state_dir_source=source,
        config_file=config_file,
        repo_root=resolved_repo_root,
    )


def load_config(*, state_dir: str | None, config_path: str | None) -> Config:
    """実際の環境の値を集めて :func:`resolve_config` に渡す。"""
    return resolve_config(
        cli_state_dir=state_dir,
        config_path=config_path,
        env=os.environ,
        cwd=Path.cwd(),
        platform=sys.platform,
        home=Path.home,
        repo_root=find_repo_root(Path(__file__).resolve().parent),
    )


def _get_home(home: HomeGetter, *, what: str) -> Path:
    try:
        return home()
    except RuntimeError as error:
        raise ConfigError(f"{what}: ホームディレクトリを決められません: {error}") from error


def _check_raw(raw: str, *, what: str) -> None:
    """パスの文字列そのものの誤りを調べる。"""
    if raw == "":
        raise ConfigError(f"{what} が空です")
    if _CONTROL_CHARS.search(raw):
        raise ConfigError(f"{what} に制御文字が含まれています: {raw!r}")
    try:
        raw.encode("utf-8")
    except UnicodeEncodeError as error:
        raise ConfigError(f"{what} に UTF-8 で表せない文字が含まれています: {raw!r}") from error
    if _ENV_VAR_FORMS.search(raw):
        raise ConfigError(f"{what}: 環境変数（%NAME% や $NAME の形）は展開しません: {raw!r}")


def _expand_home(raw: str, home: HomeGetter, what: str) -> Path:
    """``~`` と ``~/...``（``~\\...``）を ``home`` で展開する。

    ``Path.expanduser()`` は環境変数からホームを読み、注入した ``home`` を使わないので使わない。
    """
    if not raw.startswith("~"):
        return Path(raw)
    rest = raw[1:]
    if rest == "":
        return _get_home(home, what=what)
    if rest[0] in ("/", "\\"):
        return _get_home(home, what=what) / rest.lstrip("/\\")
    raise ConfigError(f"{what}: ~user の形には対応していません: {raw!r}")


def _check_parts(path: Path, *, raw: str, what: str) -> None:
    """Windows で作れない名前と、Windows のドライブ相対・ルート相対の形を拒否する。"""
    parts = path.parts[1:] if path.anchor else path.parts
    for part in parts:
        # 末尾の空白と「.」は Win32 では落とされる。打ち間違いか、すり抜けを狙った入力しかない
        if part not in (".", "..") and part != part.rstrip(" ."):
            raise ConfigError(f"{what}: 末尾が空白か「.」の名前は使えません: {raw!r}")
    if isinstance(path, PureWindowsPath) and bool(path.drive) != bool(path.root):
        # C:foo（ドライブ相対）と \foo（ルート相対）は、どこを指すかがプロセスの状態で変わる
        raise ConfigError(f"{what}: ドライブ相対・ルート相対のパスは使えません。絶対パスか相対パスで指定してください: {raw!r}")


def _absolute(raw: str, *, base: Path, home: HomeGetter, what: str) -> Path:
    """``raw`` を検証し、``base`` 基準の絶対パスにしてから正規化する。

    ``Path.resolve()`` は相対パスをプロセスのカレントで解決するので、先に ``base`` で絶対パスにする。
    """
    _check_raw(raw, what=what)
    path = _expand_home(raw, home, what)
    _check_parts(path, raw=raw, what=what)
    if not path.is_absolute():
        path = base / path
    return _normalize(path, what=what)


def _strip_extended_prefix(path: Path) -> Path:
    """``\\\\?\\C:\\...`` を ``C:\\...`` に、``\\\\?\\UNC\\srv\\share`` を ``\\\\srv\\share`` に戻す。"""
    text = str(path)
    if text.startswith(_EXTENDED_UNC_PREFIX):
        return Path("\\\\" + text[len(_EXTENDED_UNC_PREFIX) :])
    rest = text[len(_EXTENDED_PREFIX) :]
    if text.startswith(_EXTENDED_PREFIX) and _DRIVE_LETTER.match(rest[:2]):
        return Path(rest)
    return path


def _normalize(path: Path, *, what: str) -> Path:
    """絶対パスに正規化する。Windows の ``\\\\?\\`` の接頭辞は外す。"""
    try:
        normalized = path.resolve()
        for _ in range(2):
            stripped = _strip_extended_prefix(normalized)
            if stripped == normalized:
                break
            normalized = stripped.resolve()
    except (OSError, ValueError) as error:
        raise ConfigError(f"{what} のパスを正規化できません: {path}: {error}") from error
    if not normalized.is_absolute():
        raise ConfigError(f"{what} が絶対パスになりません: {normalized}")
    return normalized


def _check_state_dir_location(state_dir: Path, repo_root: Path | None) -> None:
    if isinstance(state_dir, PureWindowsPath) and not _DRIVE_LETTER.fullmatch(state_dir.drive):
        # UNC（\\server\share）、デバイス（\\?\Volume{...}、\\.\）の形は、同じ場所を別の名前で指せるので使わない
        raise ConfigError(f"状態の置き場はドライブ文字で始まるパスにしてください（UNC やデバイスの形は使えません）: {state_dir}")
    if repo_root is not None and _overlaps(state_dir, repo_root):
        raise ConfigError(
            "状態の置き場とリポジトリが重なっています。リポジトリの外で、リポジトリを含まない場所を指定してください"
            f"（状態の置き場: {state_dir}、リポジトリ: {repo_root}）"
        )


def _overlaps(state_dir: Path, repo_root: Path) -> bool:
    # is_relative_to はパスの部品単位で比べる（文字列の前方一致ではない）。Windows では大文字と小文字を区別しない
    if state_dir.is_relative_to(repo_root) or repo_root.is_relative_to(state_dir):
        return True
    # 名前の比較で見落とす別名（大文字と小文字を区別しないファイルシステム、ドライブの割り当てなど）に備えて、
    # 実在する部分について同じ実体かどうかも調べる
    if any(_same_file(directory, repo_root) for directory in (state_dir, *state_dir.parents)):
        return True
    return any(_same_file(state_dir, directory) for directory in (repo_root, *repo_root.parents))


def _same_file(a: Path, b: Path) -> bool:
    try:
        return os.path.samefile(a, b)
    except (OSError, ValueError):
        return False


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
    return _absolute(state_dir, base=path.parent, home=home, what=f"設定ファイルの paths.state_dir（{path}）")
