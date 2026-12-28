"""進捗はゲートごとの表示だけに使い、結果の根拠にはしない。"""

import json
import os
from pathlib import Path
from typing import Any

import pytest
from support import EvalSetup, PathArg, Replace, baseline_toml

from dele.evaluator.gates import Session
from dele.evaluator.model import GateId, GateStatus, StepResult, Verdict
from dele.evaluator.run import evaluate, prepare


def test_progress_describes_every_gate_before_and_after_execution(
    eval_setup: EvalSetup, monkeypatch: pytest.MonkeyPatch,
) -> None:
    original: Replace = os.replace
    updates: list[dict[str, Any]] = []
    target = eval_setup.out / "progress.json"

    def observe(src: PathArg, dst: PathArg) -> None:
        original(src, dst)
        if Path(dst) == target:
            assert Path(src).parent == target.parent and not (target.parent / "result.json").exists()
            updates.append(json.loads(target.read_bytes()))

    monkeypatch.setattr(os, "replace", observe)
    context = eval_setup.context(baseline_text=baseline_toml(known_failures={"G4": "未検証"}))
    result = evaluate(prepare(eval_setup.options(), context), context)
    assert len(updates) == 2 * len(result.gates)
    for i, gate in enumerate(result.gates):
        start, end = updates[2*i:2*i+2]
        assert start["schema"] == "dele.eval.progress/1" and start["eval_run_id"] == result.run_id
        assert start["current_gate"] == gate.id and end["current_gate"] is None
        assert start["gates"][i] == {
            "id": gate.id, "status": "running", "started_at": start["updated_at"], "finished_at": None,
        }
        assert end["gates"][i] == {
            "id": gate.id, "status": gate.status, "started_at": start["updated_at"], "finished_at": end["updated_at"],
        }
        assert all(g["status"] == "pending" for g in start["gates"][i+1:])
    assert [g["status"] for g in updates[-1]["gates"]] == [g.status for g in result.gates]
    assert updates[-1]["gates"][3]["status"] == "known_failure"
    assert result.verdict == Verdict.PASS
    assert str(eval_setup.root) not in target.read_text(encoding="utf-8")


@pytest.mark.parametrize("damage", ["forged", "directory", "missing", "symlink"])
def test_progress_cannot_hide_a_failure(
    eval_setup: EvalSetup, monkeypatch: pytest.MonkeyPatch, damage: str,
) -> None:
    original = Session.run
    path = eval_setup.out / "progress.json"
    other = eval_setup.root / "other"
    other.write_bytes(b"keep")

    def change(self: Session, label: str, *args: Any, **kwargs: Any) -> StepResult:
        assert json.loads(path.read_bytes())["current_gate"] == "G2"
        path.unlink()
        if damage == "forged":
            path.write_bytes(b'{"verdict":"pass","gates":[]}')
        elif damage == "directory":
            path.mkdir()
        elif damage == "symlink":
            try:
                path.symlink_to(other)
            except OSError:
                pytest.skip("シンボリックリンクを作成できない")
        return original(self, label, *args, **kwargs)

    monkeypatch.setattr(Session, "run", change)
    eval_setup.scenario.set("cargo:clippy", exit=101)
    context = eval_setup.context()
    result = evaluate(prepare(eval_setup.options(gates=(GateId.G2,)), context), context)
    assert result.verdict == Verdict.FAIL and result.gates[0].status == GateStatus.FAIL
    assert other.read_bytes() == b"keep"
    if damage != "directory":
        assert json.loads(path.read_bytes())["gates"][0]["status"] == "fail"
    assert sorted(item.name for item in path.parent.iterdir()) == ["logs", "progress.json"]


def test_interrupt_ends_display_without_confirming_a_result(eval_setup: EvalSetup, monkeypatch: pytest.MonkeyPatch) -> None:
    def interrupt(*_args: object, **_kwargs: object) -> StepResult:
        raise KeyboardInterrupt

    monkeypatch.setattr(Session, "run", interrupt)
    context = eval_setup.context()
    with pytest.raises(KeyboardInterrupt):
        evaluate(prepare(eval_setup.options(gates=(GateId.G3,)), context), context)
    data = json.loads((eval_setup.out / "progress.json").read_bytes())
    assert data["current_gate"] is None and data["gates"][0]["status"] == "interrupted"
    assert not (eval_setup.out / "result.json").exists()
