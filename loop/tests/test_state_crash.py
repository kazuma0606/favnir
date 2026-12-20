"""確定通知と SQLite の実状態の両方で、書き手を強制終了した結果を確かめる。"""

import random
from pathlib import Path

import pytest
from state_child import reopen, stop_child
from state_gen import Generator

from dele.config import load_config
from dele.state.init import init_store
from dele.state.location import StateLocation, default_state_context
from dele.state.store import StateWriter, read_state


@pytest.fixture
def store(tmp_path: Path) -> StateLocation:
    context = default_state_context()
    loc = init_store(load_config(state_dir=str(tmp_path / "state"), config_path=None), context).location
    with StateWriter.open(loc, context) as writer:
        writer.append(next(Generator(writer.model, 12).events()))
    return loc


@pytest.mark.parametrize(("trigger", "temporary", "unreferenced"), [
    ("after_artifact_tmp", 1, 0), ("after_artifact_placed", 0, 1), ("before_commit", 0, 0),
])
def test_kill_at_barrier(store: StateLocation, trigger: str, temporary: int, unreferenced: int) -> None:
    before = read_state(store)
    stop = stop_child(store.path, seed=30, trigger=trigger)
    assert stop.ready and stop.confirmed == []
    recovery = reopen(store, before.last_seq, stop)
    assert recovery.ok and recovery.last_seq == recovery.last_reported == 1
    assert recovery.report.temporary == temporary
    assert recovery.report.unreferenced == unreferenced
    assert read_state(store) == before


def test_kill_during_writes_three_times(store: StateLocation) -> None:
    rng = random.Random(314)
    before = read_state(store).last_seq
    for seed in range(3):
        stop = stop_child(store.path, seed=seed, trigger="seq", delay=rng.uniform(0, 0.2))
        assert stop.ready and stop.confirmed
        recovery = reopen(store, before, stop)
        assert recovery.ok, recovery
        assert recovery.last_seq in (stop.confirmed[-1], stop.confirmed[-1] + 1)
        assert recovery.last_seq > before
        before = recovery.last_seq
