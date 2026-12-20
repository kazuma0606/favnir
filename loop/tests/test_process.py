"""子プロセスの実行（ログ、終了コード、時間切れでプロセスツリーごと止める）。"""

import os
import subprocess
import sys
import time
from pathlib import Path


import pytest

import dele.evaluator.process as process
from dele.evaluator.model import StepResult
from dele.evaluator.process import Redactor, capture, read_log, run_step

NO_REDACT = Redactor.of({}, ignore_case=False)

# 子は孫を起こして眠る。孫は自分の PID をファイルに書き、0.05 秒ごとにもう 1 つのファイルへ書き足し続ける
CHILD = """\
import subprocess, sys, time
HEART = (
    "import os, sys, time\\n"
    "open(sys.argv[2], 'w', encoding='utf-8').write(str(os.getpid()))\\n"
    "while True:\\n"
    "    with open(sys.argv[1], 'a', encoding='utf-8') as f:\\n"
    "        f.write('x')\\n"
    "    time.sleep(0.05)\\n"
)
subprocess.Popen([sys.executable, "-c", HEART, sys.argv[1], sys.argv[2]])
time.sleep(600)
"""


def step(tmp_path: Path, argv: list[str], env: dict[str, str], *, timeout: float = 60) -> StepResult:
    return run_step(
        "sample",
        argv,
        cwd=tmp_path,
        env=env,
        log_path=tmp_path / "logs" / "01-sample.log",
        log_name="logs/01-sample.log",
        timeout=timeout,
        redact=NO_REDACT,
    )


def test_success_writes_stdout_and_stderr_to_the_log(tmp_path: Path, isolated_env: dict[str, str]) -> None:
    code = "import sys, time; time.sleep(0.3); print('out 🙂'); print('err', file=sys.stderr)"

    result = step(tmp_path, [sys.executable, "-c", code], {**isolated_env, "PYTHONIOENCODING": "utf-8"})

    assert result.ok
    assert result.exit_code == 0
    assert result.error is None
    assert not result.timed_out
    assert result.log == "logs/01-sample.log"
    assert 0.3 <= result.seconds < 60  # 所要時間（子が眠った分を含む）
    log = read_log(tmp_path / "logs" / "01-sample.log")
    assert "out 🙂" in log
    assert "err" in log


def test_nonzero_exit_is_not_ok(tmp_path: Path, isolated_env: dict[str, str]) -> None:
    result = step(tmp_path, [sys.executable, "-c", "raise SystemExit(3)"], isolated_env)

    assert not result.ok
    assert result.exit_code == 3
    assert result.error is None


def test_missing_command_is_an_error_not_an_exception(tmp_path: Path, isolated_env: dict[str, str]) -> None:
    result = step(tmp_path, [str(tmp_path / "no-such-tool.exe")], isolated_env)

    assert not result.ok
    assert result.exit_code is None
    assert result.error is not None
    assert "起動できません" in read_log(tmp_path / "logs" / "01-sample.log")


def test_timeout_kills_the_whole_process_tree(tmp_path: Path, isolated_env: dict[str, str]) -> None:
    child = tmp_path / "child.py"
    child.write_text(CHILD, encoding="utf-8")
    heartbeat = tmp_path / "heartbeat.txt"
    pid_file = tmp_path / "grandchild.pid"

    result = step(tmp_path, [sys.executable, str(child), str(heartbeat), str(pid_file)], isolated_env, timeout=3)

    try:
        assert result.timed_out
        assert not result.ok
        assert heartbeat.stat().st_size > 0  # 孫は動いていた
        time.sleep(0.3)
        size = heartbeat.stat().st_size
        time.sleep(1.0)
        assert heartbeat.stat().st_size == size  # 孫も止まった
        assert "プロセスツリーごと止めました" in read_log(tmp_path / "logs" / "01-sample.log")
    finally:
        _kill_if_alive(pid_file)


def _kill_if_alive(pid_file: Path) -> None:
    """テストが失敗したときに孫を残さない。"""
    if not pid_file.exists():
        return
    pid = int(pid_file.read_text(encoding="utf-8"))
    if sys.platform == "win32":
        subprocess.run(["taskkill", "/F", "/PID", str(pid)], capture_output=True, check=False)
    else:
        try:
            os.kill(pid, 9)
        except ProcessLookupError:
            pass


def test_keyboard_interrupt_kills_the_tree_and_propagates(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    killed: list[int] = []

    class InterruptedPopen:
        pid = 12345

        def __init__(self, *_args: object, **_kwargs: object) -> None:
            self.waits = 0

        def wait(self, timeout: float | None = None) -> int:
            self.waits += 1
            if self.waits == 1:
                raise KeyboardInterrupt
            return 0

        def kill(self) -> None:
            pass

    monkeypatch.setattr(process.subprocess, "Popen", InterruptedPopen)
    monkeypatch.setattr(process, "kill_tree", lambda proc: killed.append(proc.pid))  # pyright: ignore[reportUnknownLambdaType, reportUnknownMemberType, reportUnknownArgumentType]

    with pytest.raises(KeyboardInterrupt):
        step(tmp_path, ["anything"], {})

    assert killed == [12345]


def test_redactor_replaces_longest_paths_first(tmp_path: Path) -> None:
    candidate = tmp_path / "wt"
    target = tmp_path / "wt-target"
    redact = Redactor.of({"<candidate>": candidate, "<target>": target}, ignore_case=False)

    assert redact(f"{target}{os.sep}fav") == f"<target>{os.sep}fav"
    assert redact(f"{candidate}{os.sep}fav") == f"<candidate>{os.sep}fav"
    assert redact("unrelated") == "unrelated"


@pytest.mark.skipif(sys.platform != "win32", reason="大文字と小文字を区別しないのは Windows だけ")
def test_redactor_ignores_case_on_windows() -> None:
    redact = Redactor.of({"<candidate>": Path("C:/Work/WT")}, ignore_case=True)

    assert redact("c:\\work\\wt\\fav") == "<candidate>\\fav"


def test_capture_returns_stripped_stdout_or_none(tmp_path: Path, isolated_env: dict[str, str]) -> None:
    assert capture([sys.executable, "-c", "print('  v1.2  ')"], cwd=tmp_path, env=isolated_env) == "v1.2"
    assert capture([sys.executable, "-c", "raise SystemExit(1)"], cwd=tmp_path, env=isolated_env) is None
    assert capture([str(tmp_path / "missing.exe")], cwd=tmp_path, env=isolated_env) is None


def test_read_log_normalizes_newlines_and_replaces_bad_bytes(tmp_path: Path) -> None:
    log = tmp_path / "x.log"
    log.write_bytes(b"a\r\nb\xff\n")

    assert read_log(log) == "a\nb\ufffd\n"


def test_waits_in_short_intervals(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # Windows では長い wait の間 Ctrl+C が届かないので、短い間隔で待ち直す
    timeouts: list[float | None] = []

    class SlowPopen:
        pid = 1

        def __init__(self, *_args: object, **_kwargs: object) -> None:
            pass

        def wait(self, timeout: float | None = None) -> int:
            timeouts.append(timeout)
            if len(timeouts) < 3:
                raise subprocess.TimeoutExpired("x", timeout or 0)
            return 0

    monkeypatch.setattr(process.subprocess, "Popen", SlowPopen)

    result = step(tmp_path, ["anything"], {}, timeout=3600)

    assert result.exit_code == 0
    assert len(timeouts) == 3
    assert all(timeout is not None and timeout <= 0.5 for timeout in timeouts)


def test_redactor_also_replaces_forward_slash_forms() -> None:
    # git などは Windows のパスも C:/... の形で書く
    redact = Redactor.of({"<candidate>": Path("C:\\Work\\WT")}, ignore_case=True)

    assert redact("C:/Work/WT/fav and C:\\Work\\WT\\fav") == "<candidate>/fav and <candidate>\\fav"


def test_taskkill_is_called_by_absolute_path(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    if sys.platform != "win32":
        # POSIX ではドライブ文字から始まるパスは絶対パスにならない。
        monkeypatch.setenv("SystemRoot", str(tmp_path))
    path = process.taskkill_path()

    assert path.is_absolute()
    assert path.name == "taskkill.exe"
