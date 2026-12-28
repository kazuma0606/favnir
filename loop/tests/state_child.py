"""強制終了する子と、試験・計測で共用する親。自分が起動したプロセスだけを止める。"""

import argparse
import os
import signal
import subprocess
import sys
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from itertools import chain
from pathlib import Path
from typing import BinaryIO

from state_gen import Generator

from dele.config import load_config
from dele.state.location import StateLocation, default_state_context, open_location
from dele.state.lock import StateBusy, WriterLock
from dele.state.store import StateWriter, VerifyReport, WriterHooks, verify
from dele.textio import child_env

HOOKS = ("after_artifact_tmp", "after_artifact_placed", "before_commit")


def taskkill_path() -> Path:
    """Windows の taskkill.exe の絶対パス（名前だけで起動すると、カレントディレクトリから探すため）。"""
    system_root = os.environ.get("SystemRoot") or os.environ.get("SYSTEMROOT") or r"C:\Windows"
    return Path(system_root) / "System32" / "taskkill.exe"


def kill_tree(process: subprocess.Popen[bytes]) -> None:
    """テストの補助プロセス専用。Windows の仮想環境では起動した子が Python の親になる。"""
    if process.poll() is not None:
        return
    if sys.platform == "win32":
        try:
            subprocess.run(
                [str(taskkill_path()), "/F", "/T", "/PID", str(process.pid)],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=False,
                timeout=60,
            )
        except (OSError, subprocess.TimeoutExpired):
            pass
    else:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    try:
        process.kill()
    except OSError:
        pass


def _child(path: Path, seed: int, hook: str) -> None:
    print("pid", os.getpid(), flush=True)
    watchdog = threading.Timer(60, os._exit, args=(60,))
    watchdog.daemon = True
    watchdog.start()

    def pause(name: str) -> Callable[[], None] | None:
        if hook != name:
            return None

        def reached() -> None:
            print(name, flush=True)
            threading.Event().wait(60)
            raise TimeoutError("親から停止されませんでした")
        return reached

    hooks = WriterHooks(pause("after_artifact_tmp"), pause("after_artifact_placed"), pause("before_commit"))
    context = default_state_context()
    location = open_location(load_config(state_dir=str(path), config_path=None), context)
    with StateWriter.open(location, context, hooks) as writer:
        print("ready", flush=True)
        if hook in ("after_artifact_tmp", "after_artifact_placed"):
            writer.artifacts.put_bytes(os.urandom(32), "unique")
            raise AssertionError("停止位置を通り過ぎました")
        generator = Generator(writer.model, seed, writer.artifacts.put_bytes)
        for event in chain(generator.recover(), generator.events()):
            result = writer.append(event)
            if not result.applied:
                raise AssertionError("生成器が重複したイベントを返しました")
            print("seq", result.seq, flush=True)


@dataclass(frozen=True)
class Observation:
    ready: bool
    different_pid: bool | None
    confirmed: list[int]
    killed_at: float


def stop_child(path: Path, *, seed: int, trigger: str, delay: float = 0) -> Observation:
    """start は起動から、ほかは指定行を親が読んでから delay 秒で止め、EOF まで回収する。"""
    hook = trigger if trigger in HOOKS else ""
    args = [sys.executable, str(Path(__file__).resolve()), str(path), "--seed", str(seed), "--hook", hook]
    received = threading.Event()
    lines: list[bytes] = []

    def drain(pipe: BinaryIO) -> None:
        try:
            for line in pipe:
                if not line.endswith(b"\n"):
                    break
                lines.append(line.rstrip(b"\r\n"))
                if line.split(maxsplit=1)[0] == trigger.encode("ascii"):
                    received.set()
        finally:
            received.set()

    with subprocess.Popen(
        args, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, env=child_env(), start_new_session=sys.platform != "win32",
    ) as process:
        started = time.perf_counter()
        assert process.stdout is not None
        thread = threading.Thread(target=drain, args=(process.stdout,), daemon=True)
        thread.start()
        try:
            if trigger != "start" and not received.wait(65):
                raise TimeoutError(f"{trigger} に到達しませんでした")
            origin = started if trigger == "start" else time.perf_counter()
            remaining = origin + delay - time.perf_counter()
            if remaining > 0:
                time.sleep(remaining)
            if process.poll() is not None:
                raise RuntimeError(f"子が停止前に終了しました: {process.returncode}")
        finally:
            killed_at = time.perf_counter()
            if process.poll() is None:
                kill_tree(process)
            process.wait(timeout=10)
            thread.join(timeout=10)
            if thread.is_alive():
                raise TimeoutError("子の標準出力が閉じられませんでした")
        if process.returncode in (0, 60) or (sys.platform != "win32" and process.returncode != -signal.SIGKILL):
            raise RuntimeError(f"子が強制終了以外の理由で止まりました: {process.returncode}")
    if trigger != "start" and not any(line.split(maxsplit=1)[0] == trigger.encode("ascii") for line in lines):
        raise AssertionError(f"停止位置に到達しませんでした: {trigger}")
    pid = next((int(line[4:]) for line in lines if line.startswith(b"pid ")), None)
    confirmed = [int(line[4:]) for line in lines if line.startswith(b"seq ")]
    return Observation(b"ready" in lines, None if pid is None else pid != process.pid, confirmed, killed_at)


@dataclass(frozen=True)
class Recovery:
    last_reported: int
    last_seq: int
    lost: int
    report: VerifyReport
    lock_seconds: float
    open_seconds: float
    total_seconds: float

    @property
    def ok(self) -> bool:
        return self.report.ok and self.lost == 0 and self.last_seq - self.last_reported in (0, 1)


def reopen(location: StateLocation, before: int, observation: Observation) -> Recovery:
    """ロックの取り直し、書き手の再生、別の読み取りトランザクションでの検査を行う。"""
    start = time.perf_counter()
    while True:
        try:
            with WriterLock(location.path):
                locked = time.perf_counter()
            break
        except StateBusy:
            if time.perf_counter() - start > 10:
                raise
            time.sleep(0.01)
    with StateWriter.open(location, default_state_context()) as writer:
        opened = time.perf_counter()
        last = writer.model.last_seq
        report = verify(location)
    # 再生は 1 からの連番を確かめる。親の受け取った各 seq がその範囲にあることも別に確かめる。
    confirmed = observation.confirmed
    if any(seq != before + i for i, seq in enumerate(confirmed, 1)):
        raise AssertionError("子が通知した seq が連続していません")
    reported = confirmed[-1] if confirmed else before
    lost = max(before - last, 0) + sum(seq > last for seq in confirmed)
    return Recovery(reported, last, lost, report, locked - start, opened - locked, opened - observation.killed_at)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("path", type=Path)
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--hook", choices=("", *HOOKS), default="")
    options = parser.parse_args()
    _child(options.path, options.seed, options.hook)
