"""実際のディスクを埋めずに、二つの置き場と時間の制限を調べる。"""

import json
from pathlib import Path

import pytest

from dele.resources.budget import ABORT_BYTES, RUN_SECONDS, START_BYTES, Budget, ResourceStop


@pytest.mark.parametrize(("begin", "threshold"), [(True, 30_000_000_000), (False, 15_000_000_000)])
@pytest.mark.parametrize("margin", [-1, 0, 1])
@pytest.mark.parametrize("small", ["state", "git"])
def test_lower_volume_decides_without_combining_free_space(begin: bool, threshold: int, margin: int, small: str) -> None:
    def volume(path: Path) -> int:
        return threshold + margin if path.name == small else 3 * START_BYTES

    budget = Budget(Path("state"), Path("git"), available=volume)
    if margin >= 0:
        budget.check(start=begin)
    else:
        with pytest.raises(ResourceStop) as error:
            budget.check(start=begin)
        assert error.value.limit and error.value.code == "disk"
        assert small in str(error.value)
    assert budget.snapshot()["free_bytes"] == {small: threshold + margin,
                                               "git" if small == "state" else "state": 3 * START_BYTES}


def test_records_minimum_during_an_attempt_and_checks_start_again(tmp_path: Path) -> None:
    space = START_BYTES
    budget = Budget(tmp_path, tmp_path, available=lambda _: space)
    budget.check(start=True)
    space = ABORT_BYTES
    budget.check()
    space += 1
    budget.check()
    sample = budget.snapshot()
    assert sample["minimum_bytes"] == {"state": ABORT_BYTES, "git": ABORT_BYTES}
    assert str(tmp_path) not in json.dumps(sample)
    with pytest.raises(ResourceStop):
        budget.check(start=True)
    space = ABORT_BYTES - 1
    with pytest.raises(ResourceStop):
        budget.check()
    assert sample["free_bytes"] == {"state": ABORT_BYTES + 1, "git": ABORT_BYTES + 1}


def test_inaccessible_volume_is_not_disk_exhaustion() -> None:
    def volume(path: Path) -> int:
        if path.name == "git":
            raise PermissionError("private information")
        return 0

    budget = Budget(Path("state"), Path("git"), available=volume)
    with pytest.raises(ResourceStop) as error:
        budget.check()
    assert not error.value.limit and error.value.code == "disk_read"
    assert "private" not in str(error.value)
    assert budget.snapshot()["free_bytes"] == {"state": 0, "git": None}


def test_whole_run_includes_previous_attempts_and_exact_deadline() -> None:
    now = 100.0
    budget = Budget(Path("state"), Path("git"), clock=lambda: now, available=lambda _: START_BYTES)
    budget.check(start=True)
    now += 6 * 3600 - 0.5
    budget.check(start=True)
    assert budget.remaining == 0.5
    now += 0.5
    with pytest.raises(ResourceStop) as error:
        budget.check()
    assert error.value.limit and error.value.code == "time"
    now += 10
    assert budget.snapshot()["remaining_seconds"] == 0
    assert RUN_SECONDS == 21600
