"""Windows 10 以降。起動時の属性で Job に所属させ、三つの標準ハンドルだけを渡す。"""

import stat
import sys
from pathlib import Path
from typing import Protocol

from . import MEMORY_POLL_MS
from .supervisor import Request, Result, Stream


def _probe_binary(path: Path) -> None:
    if sys.platform != "win32":
        raise OSError("Windows")
    # GENERIC_WRITE | DELETE、共有は読み書きと削除を許す。OPEN_EXISTING で内容を変えない。
    # FILE_FLAG_OPEN_REPARSE_POINT で検査直後に置き換えられたリンクもたどらない。
    handle = _winapi.CreateFile(str(path), 0x40010000, 7, 0, 3, 0x00200000, 0)
    _winapi.CloseHandle(handle)


def check_binaries(debug: Path, *, include_main: bool) -> None:
    """実行中の deps 側は debug/fav.exe のハードリンクを一つ消せてもロックが残る。"""
    for directory in (debug, debug / "deps"):
        try:
            mode = directory.lstat().st_mode
        except FileNotFoundError:
            return
        if not stat.S_ISDIR(mode) or directory.is_junction():
            raise OSError("実行ファイルの置き場が不正です")
        if directory == debug and not include_main:
            continue
        for entry in directory.iterdir():
            name = entry.name.lower()
            if (name == "fav.exe" if directory == debug else name.startswith("fav-") and name.endswith(".exe")):
                if not stat.S_ISREG(entry.lstat().st_mode):
                    raise OSError("実行ファイルが通常のファイルではありません")
                _probe_binary(entry)


class Job(Protocol):
    def launch(self) -> None: ...
    def disconnected(self) -> bool: ...
    def wait(self) -> int | None: ...
    def memory_limit(self) -> bool: ...
    def drain(self) -> int: ...


def supervise(job: Job) -> Result:
    code, status = -1, "monitor"
    try:
        job.launch()
        while True:
            if job.disconnected():
                status = "cancel"
                break
            if job.memory_limit():
                status = "memory"
                break
            if (result := job.wait()) is not None:
                code, status = result, "ok"
                break
    except FileNotFoundError:
        status = "spawn"
    except OSError:
        status = "monitor"
    finally:
        # 監視失敗のときも Job を空にする。失敗したら終了の目印は消さない。
        peak = job.drain()
    if job.memory_limit():
        status = "memory"
    return Result(code, peak, status)


def execute(request: Request, source: Stream, target: Stream) -> Result:
    if sys.platform != "win32":
        raise OSError("Job Object")
    from contextlib import ExitStack

    with ExitStack() as handles:
        try:
            job = _Job(handles, request, source, target)
        except (OSError, OverflowError):
            return Result(-1, 0, "monitor")
        return supervise(job)


if sys.platform == "win32":
    import _winapi
    import ctypes as c
    import msvcrt
    import os
    import subprocess
    import time
    from contextlib import ExitStack

    _HANDLE = c.c_void_p
    _DWORD = c.c_uint32
    _SIZE = c.c_size_t
    _KERNEL = c.WinDLL("kernel32", use_last_error=True)
    _KERNEL.CreateJobObjectW.restype = _HANDLE
    _KERNEL.CreateIoCompletionPort.restype = _HANDLE
    _KERNEL.DeleteProcThreadAttributeList.restype = None

    # JOBOBJECT_EXTENDED_LIMIT_INFORMATION とその中の二つの構造体。
    class _BasicLimit(c.Structure):
        _fields_ = [
            ("process_time", c.c_int64), ("job_time", c.c_int64), ("flags", _DWORD),
            ("min_ws", _SIZE), ("max_ws", _SIZE), ("max_active", _DWORD),
            ("affinity", _SIZE), ("priority", _DWORD), ("schedule", _DWORD),
        ]

    class _Limits(c.Structure):
        _fields_ = [
            ("basic", _BasicLimit), ("io", c.c_uint64 * 6),
            ("process_bytes", _SIZE), ("job_bytes", _SIZE), ("peak_process", _SIZE), ("peak_job", _SIZE),
        ]

    class _Accounting(c.Structure):
        _fields_ = [("times", c.c_int64 * 4), ("faults", _DWORD), ("total", _DWORD),
                    ("active", _DWORD), ("terminated", _DWORD)]

    class _StartupEx(c.Structure):
        _fields_ = [
            ("cb", _DWORD), ("reserved", _HANDLE), ("desktop", _HANDLE), ("title", _HANDLE),
            ("position_and_size", _DWORD * 7), ("flags", _DWORD), ("show", c.c_uint16),
            ("reserved_size", c.c_uint16), ("reserved_pointer", _HANDLE),
            ("stdin", _HANDLE), ("stdout", _HANDLE), ("stderr", _HANDLE), ("attributes", _HANDLE),
        ]

    class _Process(c.Structure):
        _fields_ = [("process", _HANDLE), ("thread", _HANDLE), ("pid", _DWORD), ("tid", _DWORD)]

    def _check(success: object) -> None:
        if not success:
            raise c.WinError(c.get_last_error())

    def _handle(stack: ExitStack, value: int | None) -> int:
        if not value:
            raise c.WinError(c.get_last_error())
        stack.callback(_winapi.CloseHandle, value)
        return value

    class _Job:
        def __init__(self, stack: ExitStack, request: Request, source: Stream, target: Stream):
            self.stack = stack
            self.request = request
            self.source = source
            self.target = target
            if request.memory > _SIZE(-1).value:
                raise OverflowError
            self.job = _HANDLE(_handle(stack, _KERNEL.CreateJobObjectW(None, None)))
            self.port = _HANDLE(_handle(stack, _KERNEL.CreateIoCompletionPort(_HANDLE(-1), None, 0, 1)))
            self.process = 0
            # JobObjectAssociateCompletionPortInformation、JobObjectExtendedLimitInformation
            port = (_HANDLE * 2)(1, self.port)
            _check(_KERNEL.SetInformationJobObject(self.job, 7, c.byref(port), c.sizeof(port)))
            limits = _Limits()
            limits.basic.flags = 0x2000 | 0x200  # KILL_ON_JOB_CLOSE | JOB_MEMORY
            limits.job_bytes = request.memory
            _check(_KERNEL.SetInformationJobObject(self.job, 9, c.byref(limits), c.sizeof(limits)))

        def launch(self) -> None:
            size = _SIZE()
            _KERNEL.InitializeProcThreadAttributeList(None, 2, 0, c.byref(size))
            _check(size.value)
            attrs = c.create_string_buffer(size.value)
            _check(_KERNEL.InitializeProcThreadAttributeList(attrs, 2, 0, c.byref(size)))
            with ExitStack() as restore:
                restore.callback(_KERNEL.DeleteProcThreadAttributeList, attrs)
                startup = _StartupEx()
                startup.cb = c.sizeof(startup)
                startup.flags = 0x100  # STARTF_USESTDHANDLES
                startup.attributes = c.addressof(attrs)
                handles = [msvcrt.get_osfhandle(stream.fileno()) for stream in (
                    self.source, self.target, self.target if self.request.merge else sys.stderr.buffer,
                )]
                startup.stdin, startup.stdout, startup.stderr = handles
                selected = list(dict.fromkeys(handles))
                for handle in selected:
                    old = os.get_handle_inheritable(handle)
                    os.set_handle_inheritable(handle, True)
                    restore.callback(os.set_handle_inheritable, handle, old)
                # HANDLE_LIST、JOB_LIST。Job のハンドルは継承せず、未所属で実行される隙間を作らない。
                streams = (_HANDLE * len(selected))(*selected)
                jobs = (_HANDLE * 1)(self.job)
                for key, data in ((0x20002, streams), (0x2000D, jobs)):
                    _check(_KERNEL.UpdateProcThreadAttribute(
                        attrs, _SIZE(0), _SIZE(key), data, _SIZE(c.sizeof(data)), None, None,
                    ))
                info = _Process()
                line = c.create_unicode_buffer(subprocess.list2cmdline(self.request.argv))
                _check(_KERNEL.CreateProcessW(
                    c.c_wchar_p(self.request.argv[0]), line, None, None, 1, 0x80000,  # EXTENDED_STARTUPINFO_PRESENT
                    None, c.c_wchar_p(self.request.cwd), c.byref(startup), c.byref(info),
                ))
                self.process = _handle(self.stack, info.process)
                _winapi.CloseHandle(info.thread)

        def wait(self) -> int | None:
            if _winapi.WaitForSingleObject(self.process, MEMORY_POLL_MS) == _winapi.WAIT_TIMEOUT:
                return None
            return _winapi.GetExitCodeProcess(self.process)

        def disconnected(self) -> bool:
            try:
                _winapi.PeekNamedPipe(msvcrt.get_osfhandle(sys.stdin.fileno()))
            except BrokenPipeError:
                return True
            return False

        def memory_limit(self) -> bool:
            message, key, ptr = _DWORD(), _SIZE(), _HANDLE()
            while _KERNEL.GetQueuedCompletionStatus(
                self.port, c.byref(message), c.byref(key), c.byref(ptr), 0,
            ):
                if message.value == 10:  # JOB_OBJECT_MSG_JOB_MEMORY_LIMIT
                    return True
            if c.get_last_error() != _winapi.WAIT_TIMEOUT:
                raise c.WinError(c.get_last_error())
            return False

        def drain(self) -> int:
            _check(_KERNEL.TerminateJobObject(self.job, 1))
            end = time.monotonic() + 30
            counts = _Accounting()
            while True:
                _check(_KERNEL.QueryInformationJobObject(self.job, 1, c.byref(counts), c.sizeof(counts), None))
                if not counts.active:
                    break
                if time.monotonic() >= end:
                    raise TimeoutError("Job Object")
                time.sleep(0.01)
            limits = _Limits()
            _check(_KERNEL.QueryInformationJobObject(self.job, 9, c.byref(limits), c.sizeof(limits), None))
            return limits.peak_job
