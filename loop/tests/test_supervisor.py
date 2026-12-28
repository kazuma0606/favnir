"""小さな外部コマンドだけで、終了と親の強制終了の両方を確認する。"""

import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

from dele.resources.budget import START_BYTES, Budget, ResourceStop
from dele.resources.process import ACTIVE, UnconfirmedProcess, command, monitor, watch


def run(tmp_path: Path, code: str, *, memory: int = 12 * 2**30) -> subprocess.CompletedProcess[bytes]:
    return command([sys.executable, "-c", code], cwd=tmp_path, env=os.environ, timeout=15, memory=memory)


def test_exact_standard_streams_and_exit_code(tmp_path: Path) -> None:
    body = bytes(range(256)) * 1400
    args = [sys.executable, "-c", "import sys;sys.stdout.buffer.write(sys.stdin.buffer.read());"
            "sys.stderr.buffer.write(b'err\\x00');sys.exit(37)"]
    with monitor(tmp_path):
        result = command(args, cwd=tmp_path, env=os.environ, data=body, timeout=30)
        assert (result.stdout, result.stderr, result.returncode) == (body, b"err\x00", 37)
        assert not (tmp_path / ACTIVE).exists()
        with pytest.raises(OSError):
            command([str(tmp_path / "missing.exe")], cwd=tmp_path, env=os.environ)
    assert not (tmp_path / ACTIVE).exists()


def test_guarded_command_blocks_when_previous_guard_did_not_confirm_exit(tmp_path: Path) -> None:
    marker = tmp_path / ACTIVE
    marker.write_bytes(b"previous")
    with pytest.raises(UnconfirmedProcess), monitor(tmp_path):
        run(tmp_path, "open('started', 'wb').close()")
    assert not (tmp_path / "started").exists() and marker.read_bytes() == b"previous"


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
"""
SPAWN = f"""
import os,subprocess,sys,time
from pathlib import Path
subprocess.Popen([sys.executable, "-c", {HEARTBEAT!r}], start_new_session=sys.platform != "win32")
while not Path("heartbeat").exists():
    time.sleep(.01)
"""


def wait_for(path: Path, *, exists: bool) -> None:
    end = time.monotonic() + 12
    while path.exists() != exists:
        if time.monotonic() > end:
            pytest.fail(f"{path.name} が期待した状態になりません")
        time.sleep(0.02)


def assert_stopped(path: Path) -> None:
    before = path.read_bytes()
    time.sleep(0.25)
    assert before and path.read_bytes() == before
    if sys.platform == "linux":
        pid = int(before.split(b"x", 1)[0])
        assert not Path(f"/proc/{pid}").exists()


@pytest.mark.parametrize("exit_code", [0, 43])
def test_root_exits_before_detached_grandchild(tmp_path: Path, exit_code: int) -> None:
    with monitor(tmp_path):
        result = run(tmp_path, SPAWN + f"sys.exit({exit_code})")
    assert result.returncode == exit_code and not (tmp_path / ACTIVE).exists()
    assert_stopped(tmp_path / "heartbeat")


def test_terminated_writer_loses_its_pipe_and_guard_drains_descendants(tmp_path: Path) -> None:
    code = f"""
import os,sys,threading
from pathlib import Path
from dele.resources.process import command, monitor

def terminate():
    sys.stdin.buffer.read(1)
    os._exit(77)

threading.Thread(target=terminate, daemon=True).start()
with monitor(Path.cwd()):
    command([sys.executable, "-c", {(SPAWN + "time.sleep(30)")!r}], cwd=Path.cwd(), env=os.environ)
"""
    with subprocess.Popen([sys.executable, "-I", "-c", code], cwd=tmp_path, stdin=subprocess.PIPE) as writer:
        try:
            wait_for(tmp_path / "heartbeat", exists=True)
            assert (tmp_path / ACTIVE).is_file()
        finally:
            if sys.platform == "win32":
                # 仮想環境のランチャーでなく、実際の書き手だけを後片付けなしに強制終了させる。
                assert writer.stdin
                writer.stdin.close()
            else:
                writer.kill()
            assert writer.wait(timeout=10) != 0
    wait_for(tmp_path / ACTIVE, exists=False)
    assert_stopped(tmp_path / "heartbeat")


def test_small_memory_allowance_terminates_waiting_command(tmp_path: Path) -> None:
    # 大きな領域を実際に割り当てずに制限を超える。
    with monitor(tmp_path), pytest.raises(ResourceStop) as error:
        run(tmp_path, "import time; time.sleep(30)", memory=4096)
    assert error.value.limit and error.value.code == "memory"
    assert not (tmp_path / ACTIVE).exists()


def test_disk_drop_while_child_runs_stops_only_this_tree(tmp_path: Path) -> None:
    def available(_: Path) -> int:
        return 0 if (tmp_path / "heartbeat").exists() else START_BYTES

    budget = Budget(tmp_path, tmp_path, available=available)
    with subprocess.Popen([sys.executable, "-c", "import time;time.sleep(30)"]) as unrelated:
        try:
            with monitor(tmp_path), watch(budget), pytest.raises(ResourceStop) as error:
                run(tmp_path, SPAWN + "time.sleep(30)")
            assert error.value.code == "disk"
            assert_stopped(tmp_path / "heartbeat")
            assert unrelated.poll() is None and not (tmp_path / ACTIVE).exists()
        finally:
            unrelated.kill()
            unrelated.wait(timeout=10)


def test_replaced_marker_blocks_next_command_after_the_child_exits(tmp_path: Path) -> None:
    marker = tmp_path / ACTIVE
    with monitor(tmp_path):
        with pytest.raises(UnconfirmedProcess):
            run(tmp_path, f"from pathlib import Path;Path({ACTIVE!r}).write_bytes(b'changed')")
        with pytest.raises(UnconfirmedProcess):
            run(tmp_path, "open('next', 'wb').close()")
    assert marker.read_bytes() == b"changed" and not (tmp_path / "next").exists()


@pytest.mark.skipif(sys.platform != "linux", reason="Linux の RSS 合計と subreaper")
def test_rss_monitor_includes_a_detached_child(tmp_path: Path) -> None:
    # 親ではなく別セッションの孫がメモリを使う。実運用の 12 GiB まで増やさない。
    allocate = """
import time
from pathlib import Path
Path('allocating').touch()
data = bytearray(48 * 2**20)
time.sleep(15)
"""
    launch = f"""
import subprocess, sys
child = subprocess.Popen([sys.executable, "-c", {allocate!r}], start_new_session=True)
child.wait()
"""
    budget = Budget(tmp_path, tmp_path, available=lambda _: START_BYTES)
    limit = 40 * 2**20
    with monitor(tmp_path), watch(budget), pytest.raises(ResourceStop) as error:
        run(tmp_path, launch, memory=limit)
    assert (tmp_path / "allocating").is_file() and not (tmp_path / ACTIVE).exists()
    assert error.value.code == "memory" and budget.peak_bytes >= limit
