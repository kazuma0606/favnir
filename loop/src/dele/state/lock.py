"""書き手だけが持つ OS の排他ロック。ファイルは 0 バイトのまま残す。"""

import errno
import os
import sys
from pathlib import Path
from types import TracebackType
from typing import Self

from dele.errors import ConfigError
from dele.state.location import check_directory, check_file


class StateBusy(Exception):
    """同じ置き場をほかの書き手が使用中。"""


def _lock(fd: int) -> None:
    if sys.platform == "win32":
        import msvcrt

        os.lseek(fd, 0, os.SEEK_SET)
        msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
    else:
        import fcntl

        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)


class WriterLock:
    def __init__(self, directory: Path):
        self.path = directory / "lock"
        self._fd: int | None = None

    @classmethod
    def for_evaluation(cls, common_dir: Path) -> Self:
        """同じ Git で推論と評価が重ならないよう、状態の置き場をまたいで排他する。"""
        directory = common_dir / "dele-eval"
        if not check_directory(directory):
            directory.mkdir(mode=0o700, exist_ok=True)
            if not check_directory(directory):
                raise ConfigError("評価用のディレクトリを作成できません")
        return cls(directory)

    def __enter__(self) -> Self:
        if self._fd is not None:
            raise StateBusy("この書き手は既にロックを持っています")
        check_file(self.path)
        flags = os.O_RDWR | os.O_CREAT
        if sys.platform != "win32":
            flags |= os.O_NOFOLLOW
        fd = os.open(self.path, flags, 0o600)
        try:
            info = os.fstat(fd)
            if info.st_size or info.st_nlink != 1:
                raise ConfigError(f"lock はハードリンクのない 0 バイトのファイルにしてください: {self.path}")
            try:
                _lock(fd)
            except OSError as error:
                if error.errno in (errno.EAGAIN, errno.EACCES, errno.EDEADLK):
                    raise StateBusy(f"別の dele がこの置き場を使っています: {self.path.parent}") from error
                raise
        except BaseException:
            os.close(fd)
            raise
        self._fd = fd
        return self

    def __exit__(self, exc_type: type[BaseException] | None, exc: BaseException | None, tb: TracebackType | None) -> None:
        if self._fd is not None:
            os.close(self._fd)
            self._fd = None
