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
from dele.evaluator.model import JsonObject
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


def test_events_read_committed_suffix_with_open_writer(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    path = tmp_path / "履歴"
    assert command(path, "events", "--json") == 2
    assert not path.exists()
    assert command(path, "init") == 0
    capsys.readouterr()
    ctx = default_state_context()
    loc = open_location(load_config(state_dir=str(path), config_path=None), ctx)
    assert command(path, "events", "--json") == 0
    empty = json.loads(capsys.readouterr().out)
    assert empty == {
        "schema": "dele.state.events/1", "dele_version": __version__, "format": FORMAT, "store_id": loc.store_id,
        "after": 0, "last_seq": None, "events": [],
    }
    payload: JsonObject = {"base_commit": "e" * 40, "roadmap": "版の計画", "dele_version": "0.4.0"}
    with StateWriter.open(loc, ctx) as writer:
        run = Ids("run-x")
        task = Ids("run-x", "task-x")
        writer.append(make_event(writer.model, K.RUN_STARTED, run, payload))
        when = writer.model.last_recorded_at
        assert command(path, "events", "--json") == 0
        first = json.loads(capsys.readouterr().out)
        assert first["events"] == [{
            "seq": 1, "event_id": "run-x:started", "kind": "run.started", "run_id": "run-x",
            "task_id": None, "attempt_id": None, "step_id": None, "payload": payload,
            "artifacts": [], "recorded_at": when,
        }]
        refs = (writer.artifacts.put_bytes(b"abc", "z.txt"), writer.artifacts.put_bytes(b"", "a.txt"))
        writer.append(make_event(writer.model, K.TASK_ADDED, task, {"key": "k", "title": "題"}, refs))
        writer.append(make_event(writer.model, K.TASK_STARTED, task, {}))
        with closing(sqlite3.connect(loc.database, autocommit=True)) as db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("INSERT INTO events(event_id,kind,run_id,payload,recorded_at) VALUES('uncommitted','bad','x','{}','')")
            assert command(path, "events", "--after", "1", "--json") == 0
            tail = json.loads(capsys.readouterr().out)
            assert tail["last_seq"] == 3 and tail["after"] == 1
            assert [e["seq"] for e in tail["events"]] == [2, 3]
            assert tail["events"][0]["artifacts"] == [
                {"name": ref.name, "sha256": ref.sha256, "size": ref.size} for ref in refs
            ]
            assert tail["events"][1]["artifacts"] == []
            db.execute("ROLLBACK")
        assert command(path, "events", "--json", "--after", "0") == 0
        assert json.loads(capsys.readouterr().out)["events"] == first["events"] + tail["events"]
        for after in ("3", "999"):
            assert command(path, "events", "--json", "--after", after) == 0
            assert json.loads(capsys.readouterr().out) == {**empty, "after": int(after), "last_seq": 3}


@pytest.mark.parametrize("value", ["-1", "1.5", "9223372036854775808"])
def test_events_invalid_cursor_does_not_open_store(tmp_path: Path, value: str) -> None:
    with pytest.raises(SystemExit) as error:
        command(tmp_path / "missing", "events", "--json", "--after", value)
    assert error.value.code == 2
    assert not (tmp_path / "missing").exists()


def test_events_after_does_not_decode_old_payloads(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert command(tmp_path, "init") == 0
    capsys.readouterr()
    with closing(sqlite3.connect(tmp_path / "state.db", autocommit=True)) as db:
        db.execute("INSERT INTO events(event_id,kind,run_id,payload,recorded_at) VALUES('bad','bad','x','{}','')")
    assert command(tmp_path, "events", "--json") == 3
    assert capsys.readouterr().out == ""
    assert command(tmp_path, "events", "--json", "--after", "1") == 0
    assert json.loads(capsys.readouterr().out)["events"] == []


def test_artifact_writes_only_verified_committed_bytes(
    tmp_path: Path, capsysbinary: pytest.CaptureFixture[bytes],
) -> None:
    path = tmp_path / "記録"
    assert command(path, "init") == 0
    capsysbinary.readouterr()
    ctx = default_state_context()
    loc = open_location(load_config(state_dir=str(path), config_path=None), ctx)
    with StateWriter.open(loc, ctx) as writer:
        body = b"\x00\xff\r\n" + b"a" * (1024 * 1024 + 37)
        ref = writer.artifacts.put_bytes(body, "binary")
        empty = writer.artifacts.put_bytes(b"", "empty")
        # 配置済みでも DB での確定前には公開しない。
        assert command(path, "artifact", ref.sha256) == 3
        error = capsysbinary.readouterr()
        assert error.out == b"" and error.err
        writer.append(make_event(writer.model, K.RUN_STARTED, Ids("run-x"),
                                 {"base_commit": "a" * 40, "roadmap": "", "dele_version": "1"}, (empty, ref)))
        assert command(path, "artifact", empty.sha256) == 0
        assert capsysbinary.readouterr() == (b"", b"")
        assert command(path, "artifact", ref.sha256) == 0
        assert capsysbinary.readouterr() == (body, b"")
        saved = writer.artifacts.path_of(ref.sha256)
        for bad in (body[:-1], body[:-1] + b"b"):
            saved.write_bytes(bad)
            assert command(path, "artifact", ref.sha256) == 3
            error = capsysbinary.readouterr()
            assert error.out == b"" and error.err
        saved.unlink()
        assert command(path, "artifact", ref.sha256) == 3
        assert capsysbinary.readouterr().out == b""


def test_artifact_rejects_link_even_for_matching_bytes(tmp_path: Path, capsysbinary: pytest.CaptureFixture[bytes]) -> None:
    path = tmp_path / "記録"
    assert command(path, "init") == 0
    capsysbinary.readouterr()
    ctx = default_state_context()
    loc = open_location(load_config(state_dir=str(path), config_path=None), ctx)
    outside = tmp_path / "outside"
    outside.write_bytes(b"matching")
    with StateWriter.open(loc, ctx) as writer:
        ref = writer.artifacts.put_file(outside, "source")
        writer.append(make_event(writer.model, K.RUN_STARTED, Ids("run-x"),
                                 {"base_commit": "a" * 40, "roadmap": "", "dele_version": "1"}, (ref,)))
        saved = writer.artifacts.path_of(ref.sha256)
        saved.unlink()
        try:
            saved.symlink_to(outside)
        except OSError:
            pytest.skip("シンボリックリンクを作成できない")
        assert command(path, "artifact", ref.sha256) == 2
        assert capsysbinary.readouterr().out == b"" and outside.read_bytes() == b"matching"


@pytest.mark.parametrize("invalid", ["../file", "a" * 63, "A" * 64, "g" * 64])
def test_artifact_rejects_non_digest(tmp_path: Path, invalid: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert command(tmp_path, "init") == 0
    capsys.readouterr()
    assert command(tmp_path, "artifact", invalid) == 2
    assert capsys.readouterr().out == ""
