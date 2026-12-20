"""SQLite の追記、再生、読み取り中の一貫性と破損の検出。"""

import sqlite3
from contextlib import closing
from copy import deepcopy
from dataclasses import replace
from itertools import islice
from pathlib import Path
from typing import Any, cast

import pytest
from state_gen import Generator

from dele.errors import ConfigError
from dele.evaluator.model import JsonObject
from dele.state import store
from dele.state.artifacts import ArtifactMissing
from dele.state.location import StateLocation, default_state_context, write_marker
from dele.state.lock import StateBusy, WriterLock
from dele.state.machine import StateCorrupt, make_event, notes_for_run
from dele.state.model import (
    ArtifactRef, AttemptState, Event, EventConflict, EventError, EventKind as K, Ids, TransitionError,
)
from dele.state.store import AppendResult, StateWriter, WriterBroken, WriterHooks, create_schema, read_state, verify

CONTEXT = default_state_context()
START = Event("run-1", event_id="run-1:started", kind=K.RUN_STARTED,
              payload={"base_commit": "b" * 40, "roadmap": "計画", "dele_version": "0.4.0"})


@pytest.fixture
def location(tmp_path: Path) -> StateLocation:
    path = tmp_path / "状態 # 100%"
    path.mkdir()
    with WriterLock(path):
        loc = write_marker(path, CONTEXT)
        assert create_schema(loc)
        for name in ("tmp", "sha256"):
            (path / "artifacts" / name).mkdir(parents=True)
    return loc


def execute(location: StateLocation, sql: str) -> None:
    with closing(sqlite3.connect(location.database, autocommit=True)) as db:
        db.execute(sql)


def snapshot(location: StateLocation) -> list[str]:
    with closing(sqlite3.connect(location.database)) as db:
        return list(db.iterdump())


def test_duplicate_every_kind_even_after_reopening(location: StateLocation) -> None:
    events: list[Event] = []
    with StateWriter.open(location, CONTEXT) as writer:
        for seed in range(20):
            gen = Generator(writer.model, seed, writer.artifacts.put_bytes)
            for source in (gen.recover(), islice(gen.events(), 27)):
                for event in source:
                    events.append(event)
                    assert writer.append(event) == AppendResult(len(events), True)
                    assert writer.append(event) == AppendResult(len(events), False)
        assert {e.kind for e in events} == set(K)
        model = writer.model
        assert read_state(location) == model
        assert verify(location).ok
    before = snapshot(location)
    with StateWriter.open(location, CONTEXT) as reopened:
        for seq, event in enumerate(events, 1):
            assert reopened.append(event) == AppendResult(seq, False)
        assert reopened.model == model
    assert snapshot(location) == before
    assert verify(location).ok


def test_only_identical_retries_are_ignored(location: StateLocation) -> None:
    with StateWriter.open(location, CONTEXT) as writer:
        assert writer.append(START) == AppendResult(1, True)
        same = replace(START, payload=dict(reversed(START.payload.items())))
        assert writer.append(same) == AppendResult(1, False)
        before = snapshot(location)
        original = deepcopy(writer.model)
        for conflict in (
            replace(START, payload={**START.payload, "roadmap": "別の計画"}),
            replace(START, run_id="run-x"), replace(START, artifacts=(ArtifactRef("0" * 64, 1, "x"),)),
        ):
            with pytest.raises(EventConflict, match="event_id"):
                writer.append(conflict)
        with pytest.raises(EventError, match="event_id"):
            writer.append(replace(START, event_id="run-1:forged"))
        with pytest.raises(TransitionError, match="実行中の run"):
            writer.append(replace(START, run_id="run-2", event_id="run-2:started"))
        assert writer.model == original
        assert snapshot(location) == before


def test_invalid_event_fields_never_enter_the_log(location: StateLocation) -> None:
    # 型注釈を使わない呼び出し元が渡した値でも、再生できない行を確定しない。
    complete = Event("run-1", kind=K.RUN_COMPLETED, event_id="run-1:completed", payload={})
    with StateWriter.open(location, CONTEXT) as writer:
        writer.append(START)
        before = snapshot(location)
        for bad, message in (
            (replace(complete, kind=cast(K, "run.unknown"), event_id="run-1:unknown"), "種類"),
            (replace(complete, event_id="run-1:\ud800"), "event_id"),
            (replace(complete, run_id=cast(str, object())), "run の ID"),
            (replace(complete, artifacts=cast(tuple[ArtifactRef, ...], object())), "成果物"),
            (replace(complete, artifacts=(cast(ArtifactRef, object()),)), "成果物"),
            (replace(complete, artifacts=(ArtifactRef(cast(str, None), 1, "a"),)), "sha256"),
            (replace(complete, artifacts=(ArtifactRef("a" * 64, 1, cast(str, None)),)), "名前"),
        ):
            with pytest.raises(EventError, match=message):
                writer.append(bad)
            assert writer.model.last_seq == 1 and snapshot(location) == before
        assert writer.append(complete) == AppendResult(2, True)
    assert verify(location).ok


def test_checks_artifacts_before_changes_and_keeps_reference_order(location: StateLocation) -> None:
    with StateWriter.open(location, CONTEXT) as writer:
        ref = writer.artifacts.put_bytes(b"data", "a")
        other = writer.artifacts.put_bytes(b"more", "b")
        before = snapshot(location)
        with pytest.raises(ArtifactMissing, match="ありません"):
            writer.append(replace(START, artifacts=(replace(ref, sha256="d" * 64),)))
        with pytest.raises(ArtifactMissing, match="大きさ"):
            writer.append(replace(START, artifacts=(replace(ref, size=1),)))
        assert snapshot(location) == before and writer.model.last_seq == 0
        writer.append(replace(START, artifacts=(ref, other)))
        with pytest.raises(EventConflict):
            writer.append(replace(START, artifacts=(other, ref)))
    assert verify(location).ok


def test_reader_does_not_see_uncommitted_rows_and_failure_rolls_back(location: StateLocation) -> None:
    attempts: list[int] = []

    def before_commit() -> None:
        attempts.append(read_state(location).last_seq)
        assert verify(location).ok
        if len(attempts) == 1:
            raise OSError("故障")

    with StateWriter.open(location, CONTEXT, WriterHooks(before_commit=before_commit)) as writer:
        with pytest.raises(StateBusy):
            with StateWriter.open(location, CONTEXT):
                pytest.fail("別の書き手が開けた")
        with pytest.raises(OSError, match="故障"):
            writer.append(START)
        assert writer.model.last_seq == 0 and read_state(location).last_seq == 0
        assert writer.append(START) == AppendResult(1, True)
        assert attempts == [0, 0]
        assert read_state(location).last_seq == 1


def test_outside_write_breaks_append_even_for_duplicate(location: StateLocation) -> None:
    with StateWriter.open(location, CONTEXT) as writer:
        writer.append(START)
        execute(location, "DELETE FROM events")
        with pytest.raises(StateCorrupt, match="ロックの外"):
            writer.append(START)


@pytest.mark.parametrize(("fail_on", "after"), [
    ("BEGIN IMMEDIATE", True), ("COMMIT", False), ("COMMIT", True), ("ROLLBACK", False),
])
def test_transaction_recovery_after_connection_error(
    location: StateLocation, monkeypatch: pytest.MonkeyPatch, fail_on: str, after: bool,
) -> None:
    connect = sqlite3.connect
    settings: dict[str, object] = {}

    class Broken(sqlite3.Connection):
        interrupted = False

        def execute(self, sql: str, parameters: Any = (), /) -> sqlite3.Cursor:
            if sql == fail_on and not self.interrupted:
                self.interrupted = True
                if after:
                    super().execute(sql, parameters)
                raise sqlite3.OperationalError("応答なし")
            cursor = super().execute(sql, parameters)
            if sql == "BEGIN IMMEDIATE":
                for name in ("journal_mode", "synchronous", "foreign_keys", "busy_timeout", "trusted_schema"):
                    settings[name] = super().execute("PRAGMA " + name).fetchone()[0]
            return cursor

    def broken_connect(database: str, *, uri: bool, autocommit: bool) -> sqlite3.Connection:
        return connect(database, uri=uri, autocommit=autocommit, factory=Broken)

    with monkeypatch.context() as patch:
        patch.setattr(sqlite3, "connect", broken_connect)
        with StateWriter.open(location, CONTEXT) as writer:
            if fail_on == "ROLLBACK":
                writer.append(START)
            with pytest.raises(sqlite3.OperationalError, match="応答なし"):
                writer.append(START)
            if fail_on == "BEGIN IMMEDIATE":
                # BEGIN が通ったところで中断された。ROLLBACK 後、同じ書き手で再試行できる。
                assert writer.model.last_seq == 0 and read_state(location).last_seq == 0
                assert writer.append(START) == AppendResult(1, True)
            else:
                with pytest.raises(WriterBroken):
                    writer.append(START)
    assert settings == {"journal_mode": "wal", "synchronous": 2, "foreign_keys": 1, "busy_timeout": 5000, "trusted_schema": 0}
    with StateWriter.open(location, CONTEXT) as writer:
        assert writer.append(START) == AppendResult(1, fail_on == "COMMIT" and not after)
    assert verify(location).ok


def test_notes_in_sequence_and_by_accepted_attempt(location: StateLocation) -> None:
    with StateWriter.open(location, CONTEXT) as writer:
        gen = Generator(writer.model, 15, writer.artifacts.put_bytes)
        for event in islice(gen.events(), 1100):
            writer.append(event)
    model = read_state(location)
    assert verify(location).ok
    assert notes_for_run(model, "run-absent") == []
    mixed = False
    for rid in model.runs:
        notes = notes_for_run(model, rid)
        assert all(n.run_id == rid and n.notes_total == 1 and n.rule == "N1" for n in notes)
        assert notes == sorted(notes, key=lambda n: (n.seq, n.position))
        accepted = notes_for_run(model, rid, accepted_only=True)
        assert accepted == [n for n in notes if model.attempts[n.attempt_id].state == AttemptState.PASSED]
        mixed |= 0 < len(accepted) < len(notes)
    assert mixed


@pytest.mark.parametrize("change", ["delete", "overwrite", "link"])
def test_verify_checks_referenced_files(location: StateLocation, change: str) -> None:
    with StateWriter.open(location, CONTEXT) as writer:
        ref = writer.artifacts.put_bytes(b"test", "log")
        writer.append(replace(START, artifacts=(ref,)))
        path = writer.artifacts.path_of(ref.sha256)
    path.unlink()
    if change == "overwrite":
        path.write_bytes(b"bad!")
    if change == "link":
        other = location.path / "other"
        other.write_bytes(b"test")
        try:
            path.symlink_to(other)
        except OSError:
            pytest.skip("シンボリックリンクを作成できない")
    report = verify(location)
    assert not report.ok
    assert {"delete": "ありません", "overwrite": "SHA-256", "link": "リンク"}[change] in report.artifacts


def test_orphans_and_partial_files_are_only_notices(location: StateLocation) -> None:
    with StateWriter.open(location, CONTEXT) as writer:
        writer.artifacts.put_bytes(b"unused", "x")
        (writer.artifacts.root / "tmp" / "x.part").touch()
    report = verify(location)
    assert report.ok and report.unreferenced == 1 and report.temporary == 1


def test_projection_and_first_invalid_event(location: StateLocation) -> None:
    with StateWriter.open(location, CONTEXT) as writer:
        writer.append(START)
        writer.append(make_event(writer.model, K.RUN_COMPLETED, Ids("run-1"), {}))
    execute(location, "UPDATE runs SET stops=1")
    report = verify(location)
    assert not report.ok and "runs" in report.projections and report.events == "ok"
    execute(location, "UPDATE events SET payload='{' WHERE seq=2")
    with pytest.raises(StateCorrupt, match="seq=2"):
        read_state(location)
    assert "seq=2" in verify(location).events
    execute(location, "UPDATE events SET event_id='wrong' WHERE seq=1")
    assert "seq=1" in verify(location).events
    assert "確かめられません" in verify(location).projections


def test_metadata_is_checked_and_readers_never_create_database(location: StateLocation) -> None:
    execute(location, "UPDATE meta SET value='bad' WHERE key='store_id'")
    with pytest.raises(ConfigError, match="meta"):
        read_state(location)
    assert not verify(location).ok and "meta" in verify(location).meta
    execute(location, "UPDATE meta SET value='other' WHERE key='format'")
    with pytest.raises(ConfigError, match="形式"):
        verify(location)
    with pytest.raises(ConfigError, match="形式"):
        with StateWriter.open(location, CONTEXT):
            pytest.fail("違う形式の DB を開けた")
    location.database.unlink()
    for reader in (read_state, verify):
        with pytest.raises(ConfigError, match="途中"):
            reader(location)
        assert not location.database.exists()


def test_truncated_notes_remain_readable_if_rules_change(location: StateLocation, monkeypatch: pytest.MonkeyPatch) -> None:
    rid = START.run_id
    with StateWriter.open(location, CONTEXT) as writer:
        writer.append(START)
        task = Ids(rid, "task-1")
        writer.append(make_event(writer.model, K.TASK_ADDED, task, {"key": "v1", "title": "変更"}))
        writer.append(make_event(writer.model, K.TASK_STARTED, task, {}))
        attempt = replace(task, attempt_id="att-1")
        writer.append(make_event(writer.model, K.ATTEMPT_STARTED, attempt, {"number": 1}))
        step = replace(attempt, step_id="step-1")
        writer.append(make_event(writer.model, K.STEP_STARTED, step, {"step": "precheck", "intent": {}}))
        summary: JsonObject = {
            "verdict": "pass", "notes_total": 27,
            "notes": [{"rule": "N1", "path": str(i), "detail": "確認"} for i in range(20)],
        }
        ref = writer.artifacts.put_bytes(b"{}", "precheck.json")
        event = make_event(writer.model, K.STEP_FINISHED, step, {"status": "succeeded", "summary": summary}, (ref,))
        writer.append(event)
    monkeypatch.setattr(store, "RULES", {})
    model = read_state(location)
    notes = notes_for_run(model, rid)
    assert [(n.position, n.path, n.notes_total) for n in notes] == [(i, str(i), 27) for i in range(20)]
    assert not notes_for_run(model, rid, accepted_only=True)
    assert verify(location).ok
    with StateWriter.open(location, CONTEXT) as reopened:
        with pytest.raises(EventError, match="N1 は note"):
            reopened.append(event)
