"""Windows 以外でも、Job の終了・通知・解放の順序は同じ制御で試す。"""

import pytest

from dele.resources.windows import supervise


class Job:
    def __init__(self, cause: str) -> None:
        self.cause = cause
        self.calls: list[str] = []

    def launch(self) -> None:
        self.calls.append("launch")
        if self.cause == "start":
            raise FileNotFoundError
        if self.cause == "assign":
            raise PermissionError

    def disconnected(self) -> bool:
        return self.cause == "exit"

    def wait(self) -> int | None:
        self.calls.append("wait")
        if self.cause == "error":
            raise OSError
        return 42 if self.cause in {"normal", "late", "drain"} else None

    def memory_limit(self) -> bool:
        self.calls.append("notice")
        return self.cause == "limit" or self.cause == "late" and "drain" in self.calls

    def drain(self) -> int:
        self.calls.append("drain")
        if self.cause == "drain":
            raise TimeoutError
        return 73


@pytest.mark.parametrize(("cause", "status"), [
    ("normal", "ok"), ("exit", "cancel"), ("limit", "memory"), ("late", "memory"),
    ("error", "monitor"), ("start", "spawn"), ("assign", "monitor"),
])
def test_job_is_drained_before_result_including_exit_and_error(cause: str, status: str) -> None:
    job = Job(cause)
    result = supervise(job)
    assert result.status == status and result.peak == 73
    assert job.calls.count("drain") == 1 and job.calls[-1] == "notice"
    if cause == "normal":
        assert result.code == 42
    if cause in {"start", "assign", "exit"}:
        assert "wait" not in job.calls


def test_unconfirmed_job_is_not_reported_as_stopped() -> None:
    with pytest.raises(TimeoutError):
        supervise(Job("drain"))
