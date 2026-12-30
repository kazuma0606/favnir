"""監視下でコマンドを実行する。書き手と監視役の間で制御用の pipe を一つだけ開く。"""

import json
import os
import secrets
import subprocess
import sys
import tempfile
import time
from collections.abc import Generator, Mapping, Sequence
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path

from dele.evaluator.environ import find_executable
from dele.evaluator.model import JsonObject
from dele.resources.budget import MEMORY_BYTES, POLL_SECONDS, Budget, ResourceStop
from dele.resources.supervisor import Request, Result, Stream

ACTIVE = ".dele-active"
_DIRECTORY = ContextVar[Path | None]("guard_directory", default=None)
_BUDGET = ContextVar[Budget | None]("active_budget", default=None)
# -S で仮想環境の .pth も読み込まない。実行元の検証済みパッケージからだけ読み込む。
_ENTRY = "import sys;sys.path.insert(0,sys.argv[1]);from resources.supervisor import main;main()"


class UnconfirmedProcess(BaseException):
    """制御を通常の例外処理や後片付けに渡さず、開いた step を照合用に残す。"""


def ensure_idle(directory: Path) -> None:
    try:
        (directory / ACTIVE).lstat()
    except FileNotFoundError:
        return
    except OSError:
        pass
    raise UnconfirmedProcess(f"{ACTIVE} が残っているか、確認できません。子孫の終了を確認して復旧してください")


@contextmanager
def monitor(directory: Path) -> Generator[None]:
    """書き手の排他下で使う。読み取りのためのコマンドには要求しない。"""
    ensure_idle(directory)
    with _DIRECTORY.set(directory):
        yield


@contextmanager
def watch(budget: Budget | None) -> Generator[None]:
    with _BUDGET.set(budget):
        yield


def check_budget() -> None:
    if (budget := _BUDGET.get()) is not None:
        budget.check()


def evaluation_resources() -> JsonObject | None:
    budget = _BUDGET.get()
    if budget is None:
        return None
    budget.check()
    return budget.snapshot()


def worker_timeout(requested: float) -> float:
    budget = _BUDGET.get()
    if budget is None:
        return requested
    seconds = budget.remaining
    if seconds <= 0:
        raise ResourceStop("time", "実行の制限時間に達しました", limit=True)
    return min(requested, seconds)


def _mark(directory: Path | None) -> tuple[str, str]:
    if directory is None:
        return "", ""
    ensure_idle(directory)
    path = directory / ACTIVE
    token = secrets.token_hex(16)
    with path.open("xb") as stream:
        stream.write(token.encode("ascii"))
        stream.flush()
        os.fsync(stream.fileno())
    return str(path), token


def _wait(child: subprocess.Popen[bytes], timeout: float, budget: Budget | None) -> int:
    end = time.monotonic() + timeout
    while True:
        remaining = end - time.monotonic()
        if budget:
            budget.check()
            remaining = min(remaining, budget.remaining)
        if remaining <= 0:
            raise subprocess.TimeoutExpired(child.args, timeout)
        try:
            return child.wait(timeout=min(POLL_SECONDS, remaining))
        except subprocess.TimeoutExpired:
            continue


def _join(child: subprocess.Popen[bytes]) -> None:
    # kill で監視役ごと止めると、Linux では孤児を引き取れない。
    if child.stdin:
        try:
            child.stdin.close()
        except BrokenPipeError:
            pass
    try:
        if child.wait(timeout=65):
            raise UnconfirmedProcess("監視役が異常終了し、子孫の終了を確認できません")
    except subprocess.TimeoutExpired as error:
        raise UnconfirmedProcess("子孫の終了を確認できません") from error


def _dispatch(
    request: Request, env: Mapping[str, str], timeout: float, data: bytes, reply: Stream, errors: Stream,
    budget: Budget | None,
) -> None:
    try:
        child = subprocess.Popen(
            [sys.executable, "-I", "-S", "-B", "-c", _ENTRY, str(Path(__file__).resolve().parents[1])],
            stdin=subprocess.PIPE, stdout=reply.fileno(), stderr=errors.fileno(), env=env, start_new_session=sys.platform != "win32",
            creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if sys.platform == "win32" else 0,
        )
    except OSError:
        if request.marker:
            Path(request.marker).unlink()
        raise
    try:
        assert child.stdin is not None
        child.stdin.write(json.dumps(request).encode("ascii") + b"\n")
        child.stdin.write(data)
        child.stdin.flush()
        _wait(child, timeout, budget)
    finally:
        _join(child)


def command(
    argv: Sequence[str], *, cwd: Path, env: Mapping[str, str], timeout: float = 300,
    data: bytes | None = None, merge: bool = False, log: Stream | None = None, memory: int = MEMORY_BYTES,
    isolated: bool = False,
) -> subprocess.CompletedProcess[bytes]:
    """終了を確定してから出力を返す。ログの指定時は stdout と stderr をそこにまとめる。"""
    directory = _DIRECTORY.get()
    budget = _BUDGET.get()
    if budget:
        budget.check()
    executable = Path(argv[0])
    if not executable.is_absolute():
        resolved = find_executable(argv[0], env, platform=sys.platform)
        if resolved is None:
            raise FileNotFoundError("外部コマンドがありません")
        executable = resolved
    if sys.platform == "win32" and executable.suffix.lower() in {".bat", ".cmd"}:
        raise OSError("コマンドスクリプトは実行できません")
    body = data or b""
    with tempfile.TemporaryFile("w+b") as reply, tempfile.TemporaryFile("w+b") as errors:
        request = Request([str(executable), *argv[1:]], str(cwd), len(body), merge or log is not None, log is not None,
                          memory, *_mark(directory), isolated)
        _dispatch(request, env, timeout, body, reply, log or errors, budget)
        if directory:
            ensure_idle(directory)
        reply.seek(0)
        try:
            result = Result(*json.loads(reply.readline(4096)))
        except (ValueError, TypeError) as error:
            raise UnconfirmedProcess("監視役の終了記録が読めません") from error
        if budget:
            budget.peak_bytes = max(budget.peak_bytes, result.peak)
        if result.status == "memory":
            raise ResourceStop("memory", f"子孫のメモリが {memory} バイトの上限に達しました", limit=True)
        if result.status == "isolation":
            raise ResourceStop("isolation", "bubblewrap の分離、起動または終了を確認できません")
        if result.status == "output":
            raise ResourceStop("output", "分離内のコマンドの出力が上限を超えました", limit=True)
        if result.status == "spawn":
            raise OSError("コマンドを起動できません")
        if result.status != "ok":
            raise ResourceStop("monitor", "プロセスの監視を開始または継続できません")
        errors.seek(0)
        return subprocess.CompletedProcess(list(argv), result.code, reply.read(), errors.read())
