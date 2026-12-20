"""自分で起動した子だけを止め、OS がロックを解放することを確かめる。"""

import subprocess
import sys
from pathlib import Path

import pytest

from dele.evaluator.process import kill_tree
from dele.state.lock import StateBusy, WriterLock
from dele.textio import child_env


def test_same_process_exclusion(tmp_path: Path) -> None:
    with WriterLock(tmp_path):
        with pytest.raises(StateBusy, match="別の dele"):
            with WriterLock(tmp_path):
                pytest.fail("同時に書き手が開けた")
        assert (tmp_path / "lock").stat().st_size == 0
    with WriterLock(tmp_path):
        assert (tmp_path / "lock").stat().st_size == 0


def test_writer_death_releases_lock(tmp_path: Path) -> None:
    script = """
import sys
from pathlib import Path
from dele.state.lock import WriterLock
with WriterLock(Path(sys.argv[1])):
    print("ready", flush=True)
    sys.stdin.buffer.read(1)
"""
    with subprocess.Popen(
        [sys.executable, "-c", script, str(tmp_path)], env=child_env(),
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, start_new_session=sys.platform != "win32",
    ) as child:
        try:
            assert child.stdout is not None and child.stdout.readline().strip() == b"ready"
            with pytest.raises(StateBusy, match="別の dele"):
                with WriterLock(tmp_path):
                    pytest.fail("子のロックが効いていない")
        finally:
            if child.poll() is None:
                kill_tree(child)
            child.communicate(timeout=10)
    assert child.returncode != 0
    with WriterLock(tmp_path):
        assert (tmp_path / "lock").stat().st_size == 0
