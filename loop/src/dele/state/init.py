"""置き場を作れる唯一の入口。中断された初期化を、同じ場所で続けられる。"""

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from dele.config import Config
from dele.errors import ConfigError
from dele.state.location import (
    MARKER, StateContext, StateLocation, check_directory, check_entries, check_initial_contents, check_location,
    read_marker, sync_directory, write_marker,
)
from dele.state.lock import WriterLock
from dele.state.store import create_schema


@dataclass(frozen=True)
class InitResult:
    location: StateLocation
    status: Literal["created", "completed", "existing"]


def init_store(
    config: Config, context: StateContext, *, after_mkdir: Callable[[Path], None] | None = None,
) -> InitResult:
    path = config.state_dir
    check_location(config, context)
    if not check_directory(path):
        if not path.parent.is_dir():
            raise ConfigError(f"親のディレクトリがありません: {path.parent}")
        path.mkdir(mode=0o700, exist_ok=True)
        if after_mkdir:
            after_mkdir(path)
    try:
        check_location(config, context)
        if not check_directory(path):
            raise ConfigError(f"置き場がありません: {path}")
    except ConfigError as error:
        raise ConfigError(f"{error}。安全のため作成したディレクトリも消しません") from error

    check_initial_contents(path)
    with WriterLock(path):
        # 検査後に別の init が完了している場合もあるのでロックの内側で読み直す。
        check_initial_contents(path)
        created = not (path / MARKER).exists()
        location = write_marker(path, context) if created else read_marker(path)
        completed = create_schema(location)
        root = path / "artifacts"
        for directory in (root, root / "sha256", root / "tmp"):
            if not check_directory(directory):
                directory.mkdir()
                sync_directory(directory.parent)
                completed = True
        check_entries(path)
        return InitResult(location, "created" if created else "completed" if completed else "existing")
