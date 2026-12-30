"""Linux の監視役の中で実行する。分離の成否を通常の出力と別の FD から受け取る。"""

import sys

if sys.platform == "linux":
    import json
    import os
    import select
    import subprocess
    import time
    from typing import cast

    from . import MEMORY_POLL_MS, linux
    from .supervisor import Request, Result, Stream

    _MAX_LOG_BYTES = 64 * 1024 * 1024
    _MAX_PROBE_BYTES = 1024 * 1024

    def confirmed(status: bytes, code: int) -> bool:
        """exec する前の失敗では終了の記録が来ない。ホストと同じ名前空間も認めない。"""
        try:
            start, end = status.splitlines()
            first = cast(object, json.loads(start))
            last = cast(object, json.loads(end))
            if not isinstance(first, dict) or not isinstance(last, dict):
                return False
            initial = cast(dict[str, object], first)
            final = cast(dict[str, object], last)
            pid = initial.get("child-pid")
            if type(pid) is not int or pid <= 0 or type(final.get("exit-code")) is not int or final["exit-code"] != code:
                return False
            for name in ("mnt", "pid", "ipc", "net", "uts"):
                ns = initial.get(f"{name}-namespace")
                if type(ns) is not int or ns <= 0 or ns == os.stat(f"/proc/self/ns/{name}").st_ino:
                    return False
            return True
        except (ValueError, RecursionError, OSError):
            return False

    def _collect(child: subprocess.Popen[bytes], status: int, target: Stream, request: Request) -> Result:
        peak = size = 0
        capacity = _MAX_LOG_BYTES if request.log else _MAX_PROBE_BYTES
        assert child.stdout is not None
        fd = child.stdout.fileno()
        live = True
        sample = 0.0
        while True:
            if time.monotonic() >= sample:
                if linux.disconnected():
                    return Result(-1, peak, "cancel")
                peak = max(peak, linux.memory())
                if peak >= request.memory:
                    return Result(-1, peak, "memory")
                sample = time.monotonic() + MEMORY_POLL_MS / 1000
            if not live and (code := child.poll()) is not None:
                os.set_blocking(status, False)
                proof = os.read(status, 4097)
                if len(proof) > 4096 or not confirmed(proof, code):
                    return Result(-1, peak, "isolation")
                return Result(code, peak)
            wait = max(0, sample - time.monotonic())
            if not select.select([fd] if live else [], [], [], wait)[0]:
                continue
            block = os.read(fd, 65536)
            if not block:
                live = False
                continue
            size += len(block)
            if size > capacity:
                return Result(-1, peak, "output")
            while block:
                written = os.write(target.fileno(), block)
                if not written:
                    raise OSError("log")
                block = block[written:]

    def execute(request: Request, target: Stream) -> Result:
        if request.size or not request.merge:
            return Result(-1, 0, "isolation")
        read_fd, write_fd = os.pipe()
        try:
            try:
                child = subprocess.Popen(
                    [request.argv[0], "--json-status-fd", str(write_fd), *request.argv[1:]],
                    cwd="/", env={}, start_new_session=True, pass_fds=(write_fd,),
                    stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                )
            except OSError:
                return Result(-1, 0, "isolation")
            finally:
                os.close(write_fd)
            try:
                return _collect(child, read_fd, target, request)
            except OSError:
                return Result(-1, 0, "monitor")
            finally:
                if child.poll() is None:
                    child.kill()
                    child.wait(timeout=30)
                linux.drain()
                if child.stdout is not None:
                    child.stdout.close()
        finally:
            os.close(read_fd)
