"""コマンドのログと実行結果。起動と回収の手順は resources.process に集約する。"""

import re
import subprocess
import time
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from dele.evaluator.model import StepResult
from dele.resources.isolation import Sandbox
from dele.resources.process import command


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
    sandbox: Sandbox | None = None,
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
            if sandbox is None:
                exit_code = command(argv, cwd=cwd, env=env, log=log, timeout=timeout).returncode
            else:
                exit_code = sandbox.run(argv, cwd=cwd, env=env, log=log, timeout=timeout, label=log_name).returncode
        except subprocess.TimeoutExpired:
            timed_out = True
            log.write(f"\ndele: {timeout:g} 秒を過ぎたので、プロセスツリーごと止めました\n".encode())
        except OSError as caught:
            error = f"起動できません: {caught.strerror or caught}"
            log.write(f"dele: {error}\n".encode())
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


def capture(
    argv: Sequence[str], *, cwd: Path, env: Mapping[str, str], timeout: float = 60, sandbox: Sandbox | None = None,
) -> str | None:
    """短い出力（ツールのバージョンなど）を UTF-8 で読む。失敗したら ``None``。"""
    try:
        run = command if sandbox is None else sandbox.run
        completed = run(argv, cwd=cwd, env=env, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired):
        return None
    if completed.returncode != 0:
        return None
    return completed.stdout.decode("utf-8", errors="replace").strip()


def read_log(path: Path) -> str:
    """ログを UTF-8 として読む（読めないバイトは置き換える）。改行は ``\\n`` にそろえる。"""
    return path.read_bytes().decode("utf-8", errors="replace").replace("\r\n", "\n")
