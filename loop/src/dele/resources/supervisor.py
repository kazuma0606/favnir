"""監視役の入口。指示は一回だけ stdin から読み、対象には制御用の pipe を渡さない。"""

import json
import os
import stat
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import NamedTuple, Protocol

from . import MEMORY_POLL_MS


class Stream(Protocol):
    def fileno(self) -> int: ...


class Request(NamedTuple):
    argv: list[str]
    cwd: str
    size: int
    merge: bool
    log: bool
    memory: int
    marker: str
    token: str
    isolated: bool = False


class Result(NamedTuple):
    code: int
    peak: int
    status: str = "ok"


def _run(request: Request, source: Stream, target: Stream) -> Result:
    if request.isolated and sys.platform != "linux":
        return Result(-1, 0, "isolation")
    if sys.platform == "win32":
        from .windows import execute
        return execute(request, source, target)
    if sys.platform != "linux":
        return Result(-1, 0, "unsupported")

    from . import linux
    try:
        linux.prepare()
    except OSError:
        return Result(-1, 0, "monitor")
    if linux.disconnected():
        return Result(-1, 0, "cancel")
    if request.isolated:
        from .bubblewrap import execute
        return execute(request, target)
    try:
        child = subprocess.Popen(
            request.argv, cwd=request.cwd, stdin=source.fileno(), stdout=target.fileno(),
            stderr=subprocess.STDOUT if request.merge else sys.stderr, start_new_session=True,
        )
    except OSError:
        return Result(-1, 0, "spawn")
    peak = 0
    try:
        while True:
            if linux.disconnected():
                return Result(-1, peak, "cancel")
            peak = max(peak, linux.memory())
            if peak >= request.memory:
                return Result(-1, peak, "memory")
            try:
                return Result(child.wait(timeout=MEMORY_POLL_MS / 1000), peak)
            except subprocess.TimeoutExpired:
                continue
    except OSError:
        return Result(-1, peak, "monitor")
    finally:
        if child.poll() is None:
            child.kill()
            child.wait(timeout=30)
        linux.drain()


def _check_marker(request: Request) -> None:
    if request.marker:
        path = Path(request.marker)
        info = path.lstat()
        if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size != len(request.token)
                or path.read_bytes() != request.token.encode("ascii")):
            raise OSError("guard marker changed")


def main() -> None:
    # stdout は書き手が独占する一時ファイル。対象にはそのハンドルを継承させない。
    request = Request(*json.loads(sys.stdin.buffer.readline()))
    _check_marker(request)
    with tempfile.TemporaryFile("w+b") as source, tempfile.TemporaryFile("w+b") as output:
        left = request.size
        while left:
            block = sys.stdin.buffer.read(min(left, 1024 * 1024))
            if not block:
                raise EOFError("incomplete input")
            source.write(block)
            left -= len(block)
        source.seek(0)
        result = _run(request, source, sys.stderr.buffer if request.log else output)
        # ここに来るのは管理下のプロセスがいないと証明できた場合だけ。
        _check_marker(request)
        if request.marker:
            os.unlink(request.marker)
        sys.stdout.buffer.write(json.dumps(result).encode("ascii") + b"\n")
        output.seek(0)
        while block := output.read(1024 * 1024):
            sys.stdout.buffer.write(block)
        sys.stdout.buffer.flush()
