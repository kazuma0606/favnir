"""子プロセスの実行。

- 標準出力と標準エラーをまとめて、ログのファイルにバイトのまま書く（読むときに UTF-8 として解釈する）
- 時間切れと ``KeyboardInterrupt`` では、プロセスツリーごと止める。
  cargo だけを止めると rustc やテストのプロセスが残り、target のファイルをつかんだままになるため
- 標準入力は ``DEVNULL``（入力を待って止まらないように）
- 終了は短い間隔で繰り返し待つ（Windows では長い待ちの間 Ctrl+C が届かないため）
- Windows の taskkill は、根のプロセスから親子関係をたどる。根が先に終わっていると、残った子孫は止められない
  （ジョブオブジェクトで囲むのは、メモリの上限と合わせて v0.7.0 で扱う）

OS で分かれる処理（``kill_tree`` と ``start_new_session``）は、このファイルだけ ``sys.platform`` で分ける。
型の定義上 ``os.killpg`` が Windows に無いため。Windows 以外の分岐は、Windows のテストでは実行しない。
"""

import os
import re
import signal
import subprocess
import sys
import time
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from dele.evaluator.model import StepResult

_KILL_WAIT_SECONDS = 60
_POLL_SECONDS = 0.5


@dataclass(frozen=True)
class Redactor:
    """表示用に、絶対パスを ``<candidate>`` などの名前に置き換える。

    長いパスから順に置き換える（``<target>`` の中に ``<out>`` がある、などの入れ子に備える）。
    Windows では大文字と小文字を区別しない。
    """

    replacements: tuple[tuple[str, str], ...]
    ignore_case: bool

    @classmethod
    def of(cls, names: Mapping[str, Path], *, ignore_case: bool) -> "Redactor":
        pairs: list[tuple[str, str]] = []
        for name, path in names.items():
            text = str(path)
            pairs.append((text, name))
            if "\\" in text:
                # git などは Windows のパスも / 区切りで書く
                pairs.append((text.replace("\\", "/"), name))
        pairs.sort(key=lambda pair: len(pair[0]), reverse=True)
        return cls(replacements=tuple(pairs), ignore_case=ignore_case)

    def __call__(self, text: str) -> str:
        flags = re.IGNORECASE if self.ignore_case else 0
        for path, name in self.replacements:
            text = re.sub(re.escape(path), lambda _match, name=name: name, text, flags=flags)
        return text


def run_step(
    name: str,
    argv: Sequence[str],
    *,
    cwd: Path,
    env: Mapping[str, str],
    log_path: Path,
    log_name: str,
    timeout: float,
    redact: Redactor,
) -> StepResult:
    """``argv`` を実行し、出力を ``log_path`` に書く。

    起動できないとき（コマンドが無いなど）は例外にせず、``error`` に理由を入れて返す。
    """
    log_path.parent.mkdir(parents=True, exist_ok=True)
    started = time.perf_counter()
    exit_code: int | None = None
    timed_out = False
    error: str | None = None
    with log_path.open("wb") as log:
        try:
            process = subprocess.Popen(
                list(argv),
                cwd=cwd,
                env=dict(env),
                stdin=subprocess.DEVNULL,
                stdout=log,
                stderr=subprocess.STDOUT,
                start_new_session=sys.platform != "win32",
            )
        except OSError as caught:
            error = f"起動できません: {caught.strerror or caught}"
            log.write(f"dele: {error}\n".encode())
        else:
            try:
                exit_code = _wait(process, timeout)
            except subprocess.TimeoutExpired:
                timed_out = True
                kill_tree(process)
                exit_code = _wait_after_kill(process)
                log.write(f"\ndele: {timeout:g} 秒を過ぎたので、プロセスツリーごと止めました\n".encode())
            except BaseException:
                # KeyboardInterrupt など。子を残さずに抜ける
                kill_tree(process)
                _wait_after_kill(process)
                raise
    return StepResult(
        name=name,
        argv=tuple(redact(arg) for arg in argv),
        cwd=redact(str(cwd)),
        exit_code=exit_code,
        seconds=time.perf_counter() - started,
        timed_out=timed_out,
        error=error,
        log=log_name,
    )


def _wait(process: subprocess.Popen[bytes], timeout: float) -> int:
    """``timeout`` 秒まで終了を待つ。短い間隔で繰り返し待ち、その合間に ``KeyboardInterrupt`` を受けられるようにする。"""
    deadline = time.monotonic() + timeout
    while True:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise subprocess.TimeoutExpired(process.args, timeout)
        try:
            return process.wait(timeout=min(_POLL_SECONDS, remaining))
        except subprocess.TimeoutExpired:
            continue


def taskkill_path() -> Path:
    """Windows の taskkill.exe の絶対パス（名前だけで起動すると、カレントディレクトリから探すため）。"""
    system_root = os.environ.get("SystemRoot") or os.environ.get("SYSTEMROOT") or r"C:\Windows"
    return Path(system_root) / "System32" / "taskkill.exe"


def kill_tree(process: subprocess.Popen[bytes]) -> None:
    """プロセスと、その子孫をすべて止める。"""
    if sys.platform == "win32":
        try:
            subprocess.run(
                [str(taskkill_path()), "/F", "/T", "/PID", str(process.pid)],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=False,
                timeout=_KILL_WAIT_SECONDS,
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


def _wait_after_kill(process: subprocess.Popen[bytes]) -> int | None:
    try:
        return process.wait(timeout=_KILL_WAIT_SECONDS)
    except subprocess.TimeoutExpired:
        return None


def capture(argv: Sequence[str], *, cwd: Path, env: Mapping[str, str], timeout: float = 60) -> str | None:
    """短い出力（ツールのバージョンなど）を UTF-8 で読む。失敗したら ``None``。"""
    try:
        completed = subprocess.run(
            list(argv),
            cwd=cwd,
            env=dict(env),
            stdin=subprocess.DEVNULL,
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if completed.returncode != 0:
        return None
    return completed.stdout.strip()


def read_log(path: Path) -> str:
    """ログを UTF-8 として読む（読めないバイトは置き換える）。改行は ``\\n`` にそろえる。"""
    return path.read_bytes().decode("utf-8", errors="replace").replace("\r\n", "\n")
