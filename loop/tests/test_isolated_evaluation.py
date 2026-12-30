"""信頼済みの評価器が出した分離と各コマンドの証跡を照合する。"""

import json
import subprocess
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest
from controller_support import experiment
from ollama_support import simulated_evaluation
from support import GitHelper

from dele.controller import evaluate
from dele.controller.result import Evaluation, ResultError, read_evidence
from dele.state.artifacts import ArtifactStore
from dele.state.model import StepState


def test_isolation_is_requested_in_the_pinned_child(tmp_path: Path, git_helper: GitHelper, monkeypatch: pytest.MonkeyPatch) -> None:
    control = experiment(tmp_path, git_helper).control
    job = Evaluation(tmp_path / "candidate", tmp_path / "area", "e" * 64, isolated=True)

    def capture(args: list[str], **kwargs: object) -> subprocess.CompletedProcess[bytes]:
        assert "--isolate" in args and "--receipt-stdin" in args
        assert kwargs["data"] == job.receipt.encode("ascii") and job.receipt not in args
        return subprocess.CompletedProcess(args, 0, b"")

    monkeypatch.setattr(evaluate, "command", capture)
    assert evaluate.invoke(control, job) == (0, b"")


@pytest.mark.parametrize("build_error", [False, True])
def test_all_commands_and_rebuilds_must_have_isolation_evidence(
    tmp_path: Path, git_helper: GitHelper, build_error: bool,
) -> None:
    env = experiment(tmp_path, git_helper)
    c = env.control
    root = git_helper.add_worktree(c.evaluator.root, tmp_path / "candidate")
    git_helper.run("switch", "--detach", c.base, cwd=root)
    job = Evaluation(root, tmp_path / "area", "c" * 64, isolated=True)
    job.area.mkdir()
    code, _ = simulated_evaluation(c, job, build_error=build_error)
    store = ArtifactStore(env.location)
    evidence = read_evidence(c, job, code, store)
    assert evidence.status == (StepState.FAILED if build_error else StepState.SUCCEEDED)
    assert evidence.summary["isolation"] == "bubblewrap"
    logs = [ref.name for ref in evidence.artifacts if ref.name.startswith("logs/")]
    assert any("G7-wasm" in log for log in logs)
    assert not any("G4-" in log for log in logs)
    assert sum("metric-rebuild-" in log for log in logs) == (0 if build_error else 3)
    path = job.out / "result.json"
    original = path.read_bytes()
    for field in ("mode", "io_uring", "probe", "gpu", "gpu_free_mib", "offline", "order", "missing"):
        doc: dict[str, Any] = json.loads(original)
        proof = doc["environment"]["isolation"]
        commands = proof["commands"]
        if field == "mode":
            proof["mode"] = "disabled"
        elif field == "probe":
            commands.pop(0)
        elif field in ("io_uring", "gpu", "gpu_free_mib", "offline"):
            del doc["environment"]["readiness"][field]
        elif field == "order":
            commands.reverse()
        else:
            commands.remove(logs[-1])
        path.write_bytes(json.dumps(doc).encode())
        with pytest.raises(ResultError, match="分離"):
            read_evidence(c, job, code, store)
    path.write_bytes(original)
    # 保存された照合値が正しくても、分離の記録がない評価は使わない。
    doc = json.loads(original)
    del doc["environment"]["isolation"]
    path.write_bytes(json.dumps(doc).encode())
    with pytest.raises(ResultError):
        read_evidence(c, job, code, store)
    assert read_evidence(c, replace(job, isolated=False), code, store).status == evidence.status
