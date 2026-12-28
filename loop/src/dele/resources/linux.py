"""専用の単一スレッドの監視プロセスからだけ使う。"""

import sys

if sys.platform == "linux":
    import ctypes
    import os
    import select
    import signal
    import time
    from pathlib import Path

    def prepare() -> None:
        # PR_SET_CHILD_SUBREAPER。二重 fork や setsid の後にも残った子孫を引き取る。
        if ctypes.CDLL(None, use_errno=True).prctl(36, 1, 0, 0, 0) != 0:
            raise OSError(ctypes.get_errno(), "subreaper")
        os.close(os.pidfd_open(os.getpid()))
        children()

    def disconnected() -> bool:
        # 開始指示と入力を受け取った後、書き手は pipe を閉じることしかない。
        return bool(select.select([sys.stdin], [], [], 0)[0])

    def children() -> dict[int, list[tuple[int, int]]]:
        # カーネルによっては /proc/thread-self/children がない。stat の comm は空白や ) を含む。
        result: dict[int, list[tuple[int, int]]] = {}
        for entry in Path("/proc").iterdir():
            if not entry.name.isdecimal():
                continue
            try:
                fields = (entry / "stat").read_bytes().rpartition(b") ")[2].split()
            except (FileNotFoundError, ProcessLookupError):
                continue
            if len(fields) < 22:
                raise OSError("incomplete proc stat")
            result.setdefault(int(fields[1]), []).append((int(entry.name), int(fields[21])))
        return result

    def memory() -> int:
        table = children()
        pending = [os.getpid()]
        pages = 0
        while pending:
            for pid, rss in table.pop(pending.pop(), []):
                pending.append(pid)
                pages += rss
        return pages * os.sysconf("SC_PAGE_SIZE")

    def _terminate_child(pid: int) -> None:
        # 親子関係の一覧を読んでから PID が再利用されても、現在の直接の子にしか送らない。
        try:
            fd = os.pidfd_open(pid)
            try:
                if os.waitid(os.P_PIDFD, fd, os.WEXITED | os.WNOHANG | os.WNOWAIT) is None:
                    signal.pidfd_send_signal(fd, signal.SIGKILL)
            finally:
                os.close(fd)
        except (ProcessLookupError, ChildProcessError):
            pass

    def drain() -> None:
        end = time.monotonic() + 30
        while True:
            try:
                pid, _ = os.waitpid(-1, os.WNOHANG)
            except ChildProcessError:
                return  # 一覧が空に見えたことだけではなく ECHILD で確定する。
            if pid:
                continue
            if time.monotonic() >= end:
                raise TimeoutError("descendants")
            for child, _ in children().get(os.getpid(), []):
                _terminate_child(child)
            time.sleep(0.01)
