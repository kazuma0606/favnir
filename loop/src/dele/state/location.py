"""置き場の境界と目印。検査はリンクをたどる前に行う（ADR-005 §1）。"""

import json
import os
import re
import stat
import sys
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import cast

from dele.config import Config
from dele.errors import ConfigError
from dele.paths import HomeGetter, is_within, normalize, overlaps
from dele.state.model import new_id

FORMAT = "dele.state/1"
MARKER = ".dele-state"
PENDING = ".dele-state.tmp"
MAX_MARKER = 16 * 1024
MARKER_KEYS = {"format", "store_id", "created_at", "path"}
INCOMPLETE = "作成が途中です。dele state init をやり直してください"
NOT_INITIALIZED = "置き場がありません。dele state init で作ってください"


@dataclass(frozen=True)
class StateContext:
    env: Mapping[str, str]
    home: HomeGetter
    now: Callable[[], datetime]


def default_state_context() -> StateContext:
    return StateContext(dict(os.environ), Path.home, lambda: datetime.now(UTC))


def timestamp(context: StateContext) -> str:
    return context.now().astimezone(UTC).isoformat(timespec="milliseconds")


@dataclass(frozen=True)
class StateLocation:
    path: Path
    store_id: str
    created_at: str

    @property
    def database(self) -> Path:
        return self.path / "state.db"

    @property
    def meta(self) -> dict[str, str]:
        return {"format": FORMAT, "store_id": self.store_id, "created_at": self.created_at}


def is_name_surrogate(attributes: int, tag: int) -> bool:
    """Windows で別の名前を指すリンクを判定する。クラウドのプレースホルダーは含めない。"""
    return bool(attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT and tag & 0x20000000)


def is_link(info: os.stat_result) -> bool:
    if sys.platform == "win32":
        return is_name_surrogate(info.st_file_attributes, info.st_reparse_tag)
    return stat.S_ISLNK(info.st_mode)


def inspect_path(path: Path) -> os.stat_result | None:
    try:
        return os.lstat(path)
    except FileNotFoundError:
        return None
    except (OSError, ValueError) as error:
        raise ConfigError(f"パスを lstat できません: {path}: {error}") from error


def _check_parts(path: Path) -> None:
    # ない部分の後でも .. で既存の階層に戻れる。戻る前の部分も一つずつ調べる。
    current = Path(path.anchor)
    for part in path.parts[1:]:
        probe = current / part
        try:
            info = inspect_path(probe)
        except ConfigError as error:
            raise ConfigError(f"規則 4: {error}") from error
        if info is not None and is_link(info):
            raise ConfigError(f"規則 4: リンクを含むパスは使えません: {probe}")
        current = current.parent if part == ".." else probe


def check_location(config: Config, context: StateContext) -> None:
    path = config.state_dir
    if path == path.parent:
        raise ConfigError(f"規則 1: ドライブのルートは使えません: {path}")
    protected = {key: context.env.get(key, "") for key in ("LOCALAPPDATA", "XDG_STATE_HOME", "TEMP", "TMP")}
    try:
        protected["ホーム"] = str(context.home())
    except (RuntimeError, OSError):
        pass
    for key, raw in protected.items():
        if not raw or not Path(raw).is_absolute():
            continue
        try:
            place = normalize(Path(raw), what=key)
        except ConfigError:
            continue
        if is_within(place, path):
            raise ConfigError(f"規則 2: {key} と同じかそれを含む場所は使えません: {path}")
    for directory in (config.repo_root, *config.git_dirs):
        if directory is not None and overlaps(path, directory):
            raise ConfigError(f"規則 3: リポジトリと重なっています: {path} と {directory}")
    _check_parts(config.state_dir_given)
    if normalize(config.state_dir_given, what="状態の置き場") != path:
        raise ConfigError(f"規則 4: 置き場のパスが変わりました: {config.state_dir_given}")
    info = inspect_path(path)
    if info is not None and not stat.S_ISDIR(info.st_mode):
        raise ConfigError(f"規則 5: 置き場がディレクトリではありません: {path}")


def check_file(path: Path, *, single: bool = True) -> os.stat_result | None:
    info = inspect_path(path)
    if info is not None:
        if is_link(info) or not stat.S_ISREG(info.st_mode):
            raise ConfigError(f"リンクでない通常のファイルが必要です: {path}")
        if single and info.st_nlink != 1:
            raise ConfigError(f"ハードリンクの数が 1 ではありません: {path}")
    return info


def check_directory(path: Path) -> bool:
    info = inspect_path(path)
    if info is None:
        return False
    if is_link(info) or not stat.S_ISDIR(info.st_mode):
        raise ConfigError(f"リンクでない通常のディレクトリが必要です: {path}")
    return True


def check_entries(path: Path) -> None:
    _check_parts(path)
    if not check_directory(path):
        raise ConfigError(f"{NOT_INITIALIZED}: {path}")
    # Windows では DirEntry.stat() の st_nlink が 0 になる。SQLite が扱う補助ファイルも個別に見る。
    for name in (MARKER, PENDING, "lock", "state.db", "state.db-wal", "state.db-shm", "state.db-journal"):
        info = check_file(path / name)
        if name == "lock" and info is not None and info.st_size:
            raise ConfigError(f"lock は 0 バイトにしてください: {path / name}")
    artifacts = path / "artifacts"
    if check_directory(artifacts):
        check_directory(artifacts / "tmp")
        root = artifacts / "sha256"
        if check_directory(root):
            for directory in root.iterdir():
                check_directory(directory)


def check_initial_contents(path: Path) -> None:
    names = {entry.name for entry in path.iterdir()}
    if MARKER not in names and not names <= {"lock", PENDING}:
        raise ConfigError(f"目印のない空でないディレクトリは使えません: {path}")
    check_entries(path)


def retry_permission(operation: Callable[[], object]) -> None:
    """Windows の読み手やウイルス対策による短時間のロックを待つ。"""
    deadline = time.monotonic() + 1.0
    while True:
        try:
            operation()
            return
        except PermissionError:
            if time.monotonic() >= deadline:
                raise
            time.sleep(0.02)


def sync_directory(path: Path) -> None:
    if sys.platform != "win32":
        fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)


def write_marker(path: Path, context: StateContext) -> StateLocation:
    """書き手のロックを持ち、既存の目印がないときだけ呼ぶ。"""
    location = StateLocation(path, new_id("store"), timestamp(context))
    data = json.dumps({**location.meta, "path": str(path)}, ensure_ascii=False).encode("utf-8")
    if len(data) > MAX_MARKER:
        raise ConfigError(f"目印が 16 KiB を超えます: {path}")
    tmp = path / PENDING
    if check_file(tmp) is not None:
        retry_permission(tmp.unlink)
    with tmp.open("xb") as file:
        file.write(data)
        file.flush()
        os.fsync(file.fileno())
    retry_permission(lambda: os.replace(tmp, path / MARKER))
    sync_directory(path)
    return location


def read_marker(path: Path) -> StateLocation:
    marker = path / MARKER
    try:
        with marker.open("rb") as file:
            raw = file.read(MAX_MARKER + 1)
        if len(raw) > MAX_MARKER:
            raise ConfigError(f"目印が 16 KiB を超えています: {marker}")
        value: object = json.loads(raw.decode("utf-8"))
        if not isinstance(value, dict):
            raise ValueError("JSON の object ではありません")
        fields = cast(dict[str, object], value)
        if fields.keys() != MARKER_KEYS or not all(isinstance(v, str) for v in fields.values()):
            raise ValueError("項目が違います")
        obj = cast(dict[str, str], fields)
        if obj["format"] != FORMAT:
            raise ValueError("形式が違います")
        if not re.fullmatch(r"store-[0-9a-f]{12}7[0-9a-f]{3}[89ab][0-9a-f]{15}", obj["store_id"]):
            raise ValueError("store_id が不正です")
        if datetime.fromisoformat(obj["created_at"]).tzinfo != UTC:
            raise ValueError("created_at は UTC にしてください")
        if os.path.normcase(obj["path"]) != os.path.normcase(str(path)):
            raise ConfigError(f"置き場が作られた場所と違います。写した置き場や移した置き場は使えません。"
                              f"新しい場所で dele state init をしてください: {path}")
        return StateLocation(path, obj["store_id"], obj["created_at"])
    except (ValueError, OSError, RecursionError) as error:
        raise ConfigError(f"目印を読めません: {marker}: {error}") from error


def open_location(config: Config, context: StateContext) -> StateLocation:
    check_location(config, context)
    path = config.state_dir
    if not check_directory(path):
        raise ConfigError(f"{NOT_INITIALIZED}: {path}")
    check_entries(path)
    if not (path / MARKER).exists():
        reason = INCOMPLETE if (path / PENDING).exists() else NOT_INITIALIZED
        raise ConfigError(f"{reason}: {path}")
    location = read_marker(path)
    if not location.database.exists():
        raise ConfigError(f"{INCOMPLETE}: {path}")
    return location
