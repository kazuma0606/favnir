"""外部の推論サービスを使わず、同じシナリオを繰り返せる。"""

import time

import pytest
from worker_support import REQUEST

from dele.worker.fake import FakeWorker, Scenario, WorkerCrash
from dele.worker.model import Worker, WorkerResponse, WorkerTimeout


def ask(worker: Worker) -> WorkerResponse:
    return worker.generate(REQUEST, timeout_seconds=1)


@pytest.mark.parametrize(("scenario", "expected"), [
    ("correct", ("-tonic =", "-prost =", "-petgraph =", "+++ b/fav/Cargo.lock")),
    ("bad_patch", ("@@ -1 +1 @@", "-[package]")),
    ("build_error", ("+    compile_error!",)),
    ("remove_test", ("-    #[test]", "-    fn lint_snake_case_ok()")),
    ("edit_evaluator", ("+++ b/loop/",)),
])
def test_patch_is_reproducible(scenario: str, expected: tuple[str, ...]) -> None:
    first = ask(FakeWorker(scenario))
    assert all(part in first.text for part in expected)
    assert "\r" not in first.text
    assert first == ask(FakeWorker(scenario))
    assert first.duration_ns is first.model_digest is None


def test_no_change_is_empty_and_unknown_scenario_cannot_masquerade_as_empty() -> None:
    assert ask(FakeWorker("no_change")).text == ""
    with pytest.raises(ValueError):
        FakeWorker("unknown")


def test_timeout_observes_deadline_and_crash_interrupts_instead_of_returning_a_result() -> None:
    worker = FakeWorker(Scenario.TIMEOUT)
    with pytest.raises(ValueError):
        worker.generate(REQUEST, timeout_seconds=-1)
    start = time.monotonic()
    with pytest.raises(WorkerTimeout):
        worker.generate(REQUEST, timeout_seconds=0.005)
    assert time.monotonic() - start >= 0.005
    with pytest.raises(WorkerCrash):
        ask(FakeWorker("crash"))


def test_duplicate_repeats_the_delivery_and_returns_the_same_candidate() -> None:
    task = object()
    single, double = FakeWorker("correct"), FakeWorker("duplicate")
    assert single.deliveries(task) == (task,)
    assert double.deliveries(task) == (task, task)
    assert ask(single) == ask(double)
    assert single.name != double.name
