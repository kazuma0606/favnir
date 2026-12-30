"""宣言前の資料に使う読み取り専用の照合。実モデルの代わりにテスト用の応答と評価を使う。"""

import hashlib
import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest

import check_ollama_baseline
import precheck_real_controls as controls
import verify_ollama_pair as pair
from controller_support import CONTEXT, Experiment
from ollama_support import Service, completion, ollama_experiment, simulated_evaluation
from support import GitHelper
from worker_support import REQUEST

from dele.config import load_config
from dele.controller import evaluate, run
from dele.controller.task import Control
from dele.resources.budget import ResourceStop
from dele.state.init import init_store
from dele.state.location import StateLocation
from dele.state.store import StateWriter, read_events
from dele.worker import FakeWorker
from dele.worker.ollama import OllamaWorker


def test_controls_need_standalone_hits_and_an_unmarked_pass() -> None:
    cases = controls.WALKING_CONTROLS
    assert controls.covers_rules(cases)
    assert not controls.covers_rules(controls.CONTROLS)
    # N5 には R7・N3 と同時に当たる対照もある。単独で通過した根拠にはできない。
    assert not controls.covers_rules(tuple(c for c in cases if c.rules != {"N5"}))
    assert not controls.covers_rules(tuple(c for c in cases if c.rules))


@dataclass
class Records:
    env: Experiment
    baseline: StateLocation
    server: Service

    def start(self) -> run.RunResult:
        with StateWriter.open(self.env.location, CONTEXT) as writer:
            return run.run_once(writer, self.env.control, OllamaWorker({}, self.env.location.path))

    def inspect(self, result: run.RunResult) -> dict[str, Any]:
        return pair.inspect_pair(self.env.control, self.baseline, self.env.location, result.run_id)


@pytest.fixture
def records(tmp_path: Path, git_helper: GitHelper, monkeypatch: pytest.MonkeyPatch) -> Records:
    env = ollama_experiment(tmp_path, git_helper)
    baseline = init_store(load_config(state_dir=str(tmp_path / "baseline"), config_path=None), CONTEXT).location
    server = Service(monkeypatch)

    def preflight(control: Control, directory: Path) -> None:
        assert control == env.control and directory in (baseline.path, env.location.path)

    monkeypatch.setattr(check_ollama_baseline, "check_inference", preflight)
    monkeypatch.setattr(run, "check_inference", preflight)
    monkeypatch.setattr(evaluate, "invoke", simulated_evaluation)
    with StateWriter.open(baseline, CONTEXT) as writer:
        code, _ = check_ollama_baseline.measure(writer, env.control)
        assert code == 0 and not server.chats
    return Records(env, baseline, server)


def test_same_evaluator_and_report_survive_resume(records: Records) -> None:
    records.server.replies = [[completion(FakeWorker("correct").generate(REQUEST, timeout_seconds=1).text)]]
    result = records.start()
    assert result.report and result.commit
    location = records.env.location
    before = read_events(location)
    reference = read_events(records.baseline)
    assert reference == (None, [])
    calls = records.server.calls.copy()
    report = records.inspect(result)
    assert report["task_outcome"] == "passed"
    assert report["report_sha256"] == hashlib.sha256(result.report.read_bytes()).hexdigest()
    assert report["baseline"]["crates"] == 645 and report["baseline"]["unverified_gates"] == ["G4"]
    assert report["run"]["attempts"][0]["evaluation"]["crates"] == 619
    assert report["run"]["candidate_commit"] == result.commit
    with StateWriter.open(location, CONTEXT) as writer:
        assert run.resume(writer, records.env.control, result.run_id) == result
    assert records.inspect(result) == report and read_events(location) == before
    assert read_events(records.baseline) == reference and records.server.calls == calls
    assert str(location.path.parent) not in json.dumps(report)

    manifest, = (records.baseline.path / "e").glob("*/baseline.json")
    raw = manifest.read_bytes()
    data = json.loads(raw)
    data["evaluator_commit"] = "0" * 40
    manifest.write_bytes(json.dumps(data).encode())
    with pytest.raises(ValueError, match="基準と評価器"):
        records.inspect(result)
    manifest.write_bytes(raw)
    original = manifest.parent / "out" / "result.json"
    original.write_bytes(b" " * original.stat().st_size)
    with pytest.raises(ValueError, match="結果原本"):
        records.inspect(result)


def test_failed_task_is_distinct_from_stops(
    records: Records, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    records.server.replies = [[completion("")]]
    failed = records.start()
    assert failed.failed == 3 and failed.report

    def pin(location: StateLocation) -> Control:
        assert location == records.env.location
        return records.env.control

    def inspect(result: run.RunResult, code: int) -> dict[str, Any]:
        monkeypatch.setattr(sys, "argv", [
            "verify_ollama_pair.py", "--state-dir", str(records.env.location.path),
            "--baseline-dir", str(records.baseline.path), result.run_id,
        ])
        calls = records.server.calls.copy()
        assert pair.main() == code and records.server.calls == calls
        output = capsys.readouterr()
        assert not output.err and str(records.env.location.path.parent) not in output.out
        return json.loads(output.out)

    monkeypatch.setattr(pair, "default_control", pin)
    report = inspect(failed, 0)
    assert report["task_outcome"] == "failed" and report["run"]["stop_reason"] == "needs_human"
    assert report["report_sha256"] == hashlib.sha256(failed.report.read_bytes()).hexdigest()
    assert report["run"]["candidate_commit"] is None

    remaining = 1

    def preflight(_: Control, _directory: Path) -> None:
        nonlocal remaining
        if remaining == 0:
            raise ResourceStop("disk", "空き不足", limit=True)
        remaining -= 1

    monkeypatch.setattr(run, "check_inference", preflight)
    partial = inspect(records.start(), 3)
    assert partial["task_outcome"] is None and partial["report_sha256"] is None
    assert partial["run"]["attempts"][0]["outcome"] == "failed" and partial["run"]["stop_reason"] == "limit"
    empty = inspect(records.start(), 3)
    assert empty["task_outcome"] is None and empty["run"]["attempts"] == []
    assert inspect(failed, 0) == report
