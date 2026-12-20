"""パスの検証と正規化、リポジトリと git ディレクトリの検出。

設定（状態の置き場）と評価器（候補、``--out``、``--target-dir``）の両方で使う。
誤りはすべて :class:`ConfigError`（CLI は終了コード 2）。
"""

import os
import re
from collections.abc import Callable
from pathlib import Path, PureWindowsPath

from dele.errors import ConfigError

type HomeGetter = Callable[[], Path]

_CONTROL_CHARS = re.compile(r"[\x00-\x1f\x7f]")
# %NAME%、$NAME、${NAME} の形。環境変数は展開しないので、黙って文字どおりのパスにしないようエラーにする
_ENV_VAR_FORMS = re.compile(r"%[^%\\/]+%|\$\{?[A-Za-z_]")
_DRIVE_LETTER = re.compile(r"[A-Za-z]:")
_EXTENDED_PREFIX = "\\\\?\\"
_EXTENDED_UNC_PREFIX = "\\\\?\\UNC\\"
_GITDIR_PREFIX = "gitdir: "
_MAX_POINTER_BYTES = 64 * 1024


def get_home(home: HomeGetter, *, what: str) -> Path:
    """ホームディレクトリを取る。決められなければ :class:`ConfigError`。"""
    try:
        return home()
    except RuntimeError as error:
        raise ConfigError(f"{what}: ホームディレクトリを決められません: {error}") from error


def resolve_path_arg(raw: str, *, base: Path, home: HomeGetter, what: str) -> Path:
    """パスの検証後にリンクをたどり、正規化した絶対パスを返す。"""
    return normalize(absolute_path_arg(raw, base=base, home=home, what=what), what=what)


def absolute_path_arg(raw: str, *, base: Path, home: HomeGetter, what: str) -> Path:
    """パスの文字列を検証し、リンクをたどらず、``..`` を残した絶対パスを返す。

    ``Path.resolve()`` は相対パスをプロセスのカレントで解決するので、先に ``base`` で絶対パスにする。
    ``~`` と ``~/...`` は ``home`` で展開する（``Path.expanduser()`` は注入した ``home`` を使わないので使わない）。
    """
    _check_raw(raw, what=what)
    path = _expand_home(raw, home, what)
    _check_parts(path, raw=raw, what=what)
    if not path.is_absolute():
        path = base / path
    return path


def normalize(path: Path, *, what: str) -> Path:
    """絶対パスに正規化する。Windows の ``\\\\?\\`` の接頭辞は外して正規化し直す。"""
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


def check_drive_letter(path: Path, *, what: str) -> None:
    """Windows では、ドライブ文字で始まるパスに限る。

    UNC（``\\\\server\\share``）とデバイス（``\\\\?\\Volume{...}``、``\\\\.\\``）の形は、同じ場所を別の名前で指せるので使わない。
    """
    if isinstance(path, PureWindowsPath) and not _DRIVE_LETTER.fullmatch(path.drive):
        raise ConfigError(f"{what} はドライブ文字で始まるパスにしてください（UNC やデバイスの形は使えません）: {path}")


def overlaps(a: Path, b: Path) -> bool:
    """``a`` と ``b`` が、どちらかの向きに重なるか（同じ場所を含む）。どちらも正規化した絶対パスで渡す。

    パスの部品単位（``is_relative_to``）で比べる（文字列の前方一致ではないので、``<repo>-state`` は重ならない）。
    Windows では大文字と小文字を区別しない。名前の比較で見落とす別名（大文字と小文字を区別しないファイルシステム、
    ジャンクション、ドライブの割り当てなど）に備えて、実在する部分について同じ実体かどうかも調べる。
    """
    if a.is_relative_to(b) or b.is_relative_to(a):
        return True
    if any(same_file(directory, b) for directory in (a, *a.parents)):
        return True
    return any(same_file(a, directory) for directory in (b, *b.parents))


def is_within(inner: Path, outer: Path) -> bool:
    """``inner`` が ``outer`` と同じか、その中にあるか。どちらも正規化した絶対パスで渡す（別名は実体でも調べる）。"""
    if inner.is_relative_to(outer):
        return True
    return any(same_file(directory, outer) for directory in (inner, *inner.parents))


def same_file(a: Path, b: Path) -> bool:
    """``a`` と ``b`` が同じ実体か。どちらかが無ければ ``False``。"""
    try:
        return os.path.samefile(a, b)
    except (OSError, ValueError):
        return False


def find_repo_root(start: Path) -> Path | None:
    """``start`` から上にたどって ``.git``（ディレクトリかファイル）のあるディレクトリを返す。"""
    for directory in (start, *start.parents):
        if (directory / ".git").exists():
            return directory
    return None


def find_git_dirs(repo_root: Path) -> tuple[Path, ...]:
    """リポジトリの git ディレクトリと共通の git ディレクトリを返す（重複は除く）。git は起動しない。

    - ``.git`` が無ければ、空
    - ``.git`` がディレクトリなら、それだけ
    - ``.git`` がファイル（linked worktree など）なら、``gitdir:`` の先と、その ``commondir`` の先
      （``commondir`` が無ければ git ディレクトリ自身）

    worktree では本当の git ディレクトリがリポジトリのルートの外にあるので、守る対象に加える（spec 決めること 2 の 4）。
    """
    dot_git = repo_root / ".git"
    if not dot_git.exists(follow_symlinks=False):
        return ()
    if dot_git.is_dir(follow_symlinks=False):
        return (normalize(dot_git, what="git ディレクトリ"),)
    git_dir = normalize(read_gitdir_pointer(dot_git), what="git ディレクトリ")
    commondir_file = git_dir / "commondir"
    if commondir_file.is_file():
        common = read_pointer_text(commondir_file)
        common_path = Path(common)
        common_dir = normalize(common_path if common_path.is_absolute() else git_dir / common_path, what="共通の git ディレクトリ")
    else:
        common_dir = git_dir
    return tuple(dict.fromkeys((git_dir, common_dir)))


def read_gitdir_pointer(dot_git: Path) -> Path:
    """``.git`` ファイルの ``gitdir: <パス>`` を読み、絶対パスで返す（相対パスは ``.git`` のあるディレクトリが基準）。"""
    text = read_pointer_text(dot_git)
    if not text.startswith(_GITDIR_PREFIX) or text == _GITDIR_PREFIX:
        raise ConfigError(f".git ファイルの形が違います（gitdir: <パス> の 1 行ではありません）: {dot_git}")
    target = Path(text[len(_GITDIR_PREFIX) :])
    return target if target.is_absolute() else dot_git.parent / target


def read_pointer_text(path: Path) -> str:
    """git の小さな指し先のファイル（``.git``、``gitdir``、``commondir``）を 1 行として読む。"""
    try:
        with path.open("rb") as file:
            data = file.read(_MAX_POINTER_BYTES + 1)
    except OSError as error:
        raise ConfigError(f"{path} を読めません: {error.strerror or error}") from error
    if len(data) > _MAX_POINTER_BYTES:
        raise ConfigError(f"{path} が大きすぎます")
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError as error:
        raise ConfigError(f"{path} が UTF-8 ではありません") from error
    stripped = text.rstrip("\r\n")
    if stripped == "" or "\n" in stripped or "\r" in stripped or _CONTROL_CHARS.search(stripped):
        raise ConfigError(f"{path} の形が違います（1 行のパスではありません）")
    return stripped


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
    if not raw.startswith("~"):
        return Path(raw)
    rest = raw[1:]
    if rest == "":
        return get_home(home, what=what)
    if rest[0] in ("/", "\\"):
        return get_home(home, what=what) / rest.lstrip("/\\")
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


def _strip_extended_prefix(path: Path) -> Path:
    """``\\\\?\\C:\\...`` を ``C:\\...`` に、``\\\\?\\UNC\\srv\\share`` を ``\\\\srv\\share`` に戻す。"""
    text = str(path)
    if text.startswith(_EXTENDED_UNC_PREFIX):
        return Path("\\\\" + text[len(_EXTENDED_UNC_PREFIX) :])
    rest = text[len(_EXTENDED_PREFIX) :]
    if text.startswith(_EXTENDED_PREFIX) and _DRIVE_LETTER.match(rest[:2]):
        return Path(rest)
    return path
