"""state の表示、公開 JSON と終了コード。"""

import io
import json
import sqlite3
import sys
from contextlib import closing
from pathlib import Path
from typing import Never

import pytest

import dele.cli as cli
from dele import __version__
from dele.config import load_config
from dele.state.location import FORMAT, default_state_context, open_location
from dele.state.lock import WriterLock
from dele.state.machine import make_event
from dele.state.model import EventKind as K, Ids
from dele.state.store import StateWriter


def command(path: Path, *args: str) -> int:
    return cli.main(["--state-dir", str(path), "state", *args])


def test_help_never_initializes(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    path = tmp_path / "state"
    assert command(path) == 0
    assert "init,show,verify" in capsys.readouterr().out
    assert not path.exists()


def test_init_empty_show_and_verify(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    path = tmp_path / "日本語"
    assert command(path, "show") == 2
    assert "dele state init" in capsys.readouterr().err
    assert not path.exists()
    assert command(path, "init") == 0
    output = capsys.readouterr().out
    assert str(path.resolve()) in output and "作成しました" in output and FORMAT in output
    assert command(path, "init") == 0
    assert "既にあります" in capsys.readouterr().out
    assert command(path, "show", "--json") == 0
    result = json.loads(capsys.readouterr().out)
    assert result["store_id"] in output
    assert result == {
        "schema": "dele.state.show/1", "dele_version": __version__, "state_dir": str(path.resolve()),
        "format": FORMAT, "store_id": result["store_id"],
        "events": {"count": 0, "last_seq": None, "last_recorded_at": None},
        "runs": [], "current_run": None, "notes": 0,
    }
    assert command(path, "verify") == 0
    output = capsys.readouterr().out
    assert "SQLite の整合性: ok" in output and "参照されない成果物: 0" in output and "書きかけ: 0" in output


def test_show_open_step_and_reasons_with_writer(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    path = tmp_path / "store"
    assert command(path, "init") == 0
    capsys.readouterr()
    ctx = default_state_context()
    loc = open_location(load_config(state_dir=str(path), config_path=None), ctx)
    with StateWriter.open(loc, ctx) as writer:
        model = writer.model
        r = Ids("run-x")
        t = Ids("run-x", "task-test")
        writer.append(make_event(model, K.RUN_STARTED, r, {"base_commit": "f"*40, "roadmap": "", "dele_version": "1"}))
        writer.append(make_event(model, K.TASK_ADDED, t, {"key": "作業\u202e", "title": "例"}))
        writer.append(make_event(model, K.TASK_STARTED, t, {}))
        for i, (outcome, reason) in enumerate((("failed", "timeout"), ("aborted", "manual")), 1):
            a = Ids("run-x", "task-test", f"att-{i}")
            writer.append(make_event(model, K.ATTEMPT_STARTED, a, {"number": i}))
            writer.append(make_event(model, K.ATTEMPT_FINISHED, a, {"outcome": outcome, "reason": reason, "detail": ""}))
        writer.append(make_event(model, K.RUN_STOPPED, r, {"reason": "environment", "detail": ""}))
        assert command(path, "show", "--json") == 0
        stopped = json.loads(capsys.readouterr().out)
        assert stopped["runs"][0]["stop_reason"] == "environment"
        assert stopped["current_run"]["run_id"] == "run-x"
        writer.append(make_event(model, K.RUN_RESUMED, r, {"detail": ""}))
        writer.append(make_event(model, K.ATTEMPT_STARTED, Ids("run-x", "task-test", "att-3"), {"number": 3}))
        writer.append(make_event(model, K.STEP_STARTED, Ids("run-x", "task-test", "att-3", "step-a"),
                                 {"step": "apply", "intent": {}}))
        assert command(path, "show", "--json") == 0
        result = json.loads(capsys.readouterr().out)
        assert result["events"] == {"count": 11, "last_seq": 11, "last_recorded_at": model.last_recorded_at}
        assert result["runs"] == [{
            "run_id": "run-x", "state": "running", "stop_reason": None, "started_at": model.runs["run-x"].started_at,
            "tasks": {"pending": 0, "in_progress": 1, "passed": 0, "needs_human": 0},
        }]
        assert result["current_run"] == {"run_id": "run-x", "tasks": [{
            "task_id": "task-test", "key": "作業\u202e", "state": "in_progress", "attempts": 3, "failed": 1,
            "aborted": 1, "open_step": {"step_id": "step-a", "kind": "apply"},
        }]}
        assert command(path, "show") == 0
        output = capsys.readouterr().out
        assert "作業\\u202e" in output and "不合格 1、中断 1" in output and "step-a apply" in output


def test_lock_blocks_only_init(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert command(tmp_path, "init") == 0
    with WriterLock(tmp_path):
        assert command(tmp_path, "init") == 3
        assert "別の dele" in capsys.readouterr().err
        assert command(tmp_path, "show") == command(tmp_path, "verify") == 0


def test_invalid_event_or_projection(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert command(tmp_path, "init") == 0
    with closing(sqlite3.connect(tmp_path / "state.db", autocommit=True)) as db:
        db.execute("UPDATE meta SET value='bad' WHERE key='store_id'")
        assert command(tmp_path, "verify") == 1
        assert "目印と meta が違います" in capsys.readouterr().out
        assert command(tmp_path, "show") == 2
        marker = json.loads((tmp_path / ".dele-state").read_text(encoding="utf-8"))
        db.execute("UPDATE meta SET value=? WHERE key='store_id'", (marker["store_id"],))
        db.execute("INSERT INTO events(event_id,kind,run_id,payload,recorded_at) VALUES('bad','unknown','run-1','{}','')")
    assert command(tmp_path, "show") == 3
    assert "dele state verify" in capsys.readouterr().err
    assert command(tmp_path, "verify") == 1
    assert "seq=1" in capsys.readouterr().out


@pytest.mark.parametrize("empty", [True, False])
def test_missing_or_empty_db(tmp_path: Path, empty: bool, capsys: pytest.CaptureFixture[str]) -> None:
    assert command(tmp_path, "init") == 0
    db = tmp_path / "state.db"
    db.unlink()
    if empty:
        db.touch()
    for sub in ("show", "verify"):
        assert command(tmp_path, sub) == 2
        assert "やり直して" in capsys.readouterr().err
        assert db.exists() == empty
    assert command(tmp_path, "init") == 0
    assert "続きを作成" in capsys.readouterr().out


@pytest.mark.parametrize(("error", "code"), [(RuntimeError(), 3), (KeyboardInterrupt(), 130)])
def test_internal_failure(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, error: BaseException, code: int) -> None:
    def fail() -> Never:
        raise error
    monkeypatch.setattr(cli, "default_state_context", fail)
    assert command(tmp_path, "init") == code


def test_display_failure_keeps_init_and_verify_status(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    class Broken(io.StringIO):
        def flush(self) -> None:
            raise BrokenPipeError

    monkeypatch.setattr(sys, "stdout", Broken())
    assert command(tmp_path, "init") == 0
    assert command(tmp_path, "show") == 3
    assert command(tmp_path, "verify") == 0
    with closing(sqlite3.connect(tmp_path / "state.db", autocommit=True)) as db:
        db.execute("UPDATE meta SET value='bad' WHERE key='store_id'")
    assert command(tmp_path, "verify") == 1
