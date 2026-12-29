"""試験で起動した書き手と、その下の別セッションの孫の生存確認。"""

import signal
import subprocess
import sys
import time
from pathlib import Path

import pytest

HEARTBEAT = """
import os,time
from pathlib import Path
Path("pid.tmp").write_bytes(str(os.getpid()).encode())
Path("pid.tmp").replace("heartbeat")
end = time.monotonic() + 30
while time.monotonic() < end:
    with open("heartbeat", "ab") as out:
        out.write(b"x")
    time.sleep(.01)
Path("heartbeat.expired").touch()
"""
SPAWN = f"""
import os,subprocess,sys,time
from pathlib import Path
subprocess.Popen([sys.executable, "-c", {HEARTBEAT!r}], start_new_session=sys.platform != "win32")
while not Path("heartbeat").exists():
    time.sleep(.01)
"""

# コマンドと孫のどちらかが自力で終了したら、監視役が回収したと判定しない。
WAIT_FOR_KILL = SPAWN + """
time.sleep(30)
Path("heartbeat.expired").touch()
"""


def wait_for_release(path: Path) -> None:
    end = time.monotonic() + 12
    while path.exists():
        if time.monotonic() > end:
            pytest.fail(f"子孫の監視が終わらず {path.name} が残っています")
        time.sleep(0.02)


def wait_for_heartbeat(path: Path, writer: subprocess.Popen[bytes]) -> None:
    # ファイルを作った直後に孫が落ちた場合を成功としない。
    end = time.monotonic() + 60
    seen: int | None = None
    while writer.poll() is None and time.monotonic() < end:
        if path.is_file():
            size = path.stat().st_size
            if seen is not None and size > seen:
                return
            seen = size
        time.sleep(0.02)
    pytest.fail(f"孫の書き込みを確認できません（書き手の終了コード {writer.poll()}）")


def assert_stopped(path: Path) -> None:
    before = path.read_bytes()
    time.sleep(0.25)
    assert before and path.read_bytes() == before
    assert not path.with_suffix(".expired").exists(), "監視役が止める前にコマンドか孫が自然終了しました"
    if sys.platform == "linux":
        pid = int(before.split(b"x", 1)[0])
        assert not Path(f"/proc/{pid}").exists()


def terminate_writer(writer: subprocess.Popen[bytes]) -> None:
    if sys.platform == "win32":
        # 仮想環境のランチャーを経由しても、パイプを読んでいる書き手自身を終了させる。
        assert writer.stdin
        writer.stdin.close()
        assert writer.wait(timeout=10) == 77
    else:
        writer.kill()
        assert writer.wait(timeout=10) == -signal.SIGKILL
