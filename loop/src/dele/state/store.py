"""SQLite のイベント列と、その同じトランザクションで書く状態の写し（ADR-005）。"""

import json
import sqlite3
from collections.abc import Callable, Generator, Iterable, Iterator
from contextlib import closing, contextmanager
from dataclasses import dataclass, fields
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal, Self, cast

from dele.errors import ConfigError
from dele.evaluator.model import JsonObject
from dele.precheck.model import RULES
from dele.state import machine
from dele.state.artifacts import ArtifactMissing, ArtifactStore
from dele.state.location import (
    FORMAT, INCOMPLETE, StateContext, StateLocation, check_directory, check_entries, check_file, read_marker, timestamp,
)
from dele.state.lock import WriterLock
from dele.state.machine import (
    AttemptRecord, Changes, NoteRecord, Record, RunRecord, StateCorrupt, StateModel, StepRecord, TaskRecord,
)
from dele.state.model import (
    MAX_ARTIFACT_SIZE, ArtifactRef, Event, EventConflict, EventError, EventKind, StoredEvent,
    canonical_json, validate_digest, validate_event, validate_name,
)

_SCHEMA = (
    "CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL) STRICT",
    """CREATE TABLE events (
        seq INTEGER PRIMARY KEY AUTOINCREMENT, event_id TEXT NOT NULL UNIQUE, kind TEXT NOT NULL,
        run_id TEXT NOT NULL, task_id TEXT, attempt_id TEXT, step_id TEXT,
        payload TEXT NOT NULL, recorded_at TEXT NOT NULL
    ) STRICT""",
    """CREATE TABLE event_artifacts (
        seq INTEGER NOT NULL REFERENCES events(seq), position INTEGER NOT NULL,
        name TEXT NOT NULL, sha256 TEXT NOT NULL, size INTEGER NOT NULL, PRIMARY KEY(seq, position)
    ) STRICT""",
    """CREATE TABLE runs (
        run_id TEXT PRIMARY KEY, base_commit TEXT NOT NULL, roadmap TEXT NOT NULL, dele_version TEXT NOT NULL,
        evaluator_commit TEXT, started_at TEXT NOT NULL, state TEXT NOT NULL, stop_reason TEXT, detail TEXT NOT NULL,
        stops INTEGER NOT NULL, resumes INTEGER NOT NULL, seq INTEGER NOT NULL REFERENCES events(seq)
    ) STRICT""",
    """CREATE TABLE tasks (
        run_id TEXT NOT NULL REFERENCES runs, task_id TEXT PRIMARY KEY, key TEXT NOT NULL, title TEXT NOT NULL,
        state TEXT NOT NULL, detail TEXT NOT NULL, starts INTEGER NOT NULL, escalations INTEGER NOT NULL,
        reopens INTEGER NOT NULL, seq INTEGER NOT NULL REFERENCES events(seq), UNIQUE(run_id, key)
    ) STRICT""",
    """CREATE TABLE attempts (
        run_id TEXT NOT NULL REFERENCES runs, task_id TEXT NOT NULL REFERENCES tasks, attempt_id TEXT PRIMARY KEY,
        number INTEGER NOT NULL, state TEXT NOT NULL, reason TEXT, detail TEXT NOT NULL,
        seq INTEGER NOT NULL REFERENCES events(seq), UNIQUE(task_id, number)
    ) STRICT""",
    """CREATE TABLE steps (
        run_id TEXT NOT NULL REFERENCES runs, task_id TEXT NOT NULL REFERENCES tasks,
        attempt_id TEXT NOT NULL REFERENCES attempts, step_id TEXT PRIMARY KEY,
        kind TEXT NOT NULL, intent TEXT NOT NULL, state TEXT NOT NULL, summary TEXT, detail TEXT NOT NULL,
        seq INTEGER NOT NULL REFERENCES events(seq)
    ) STRICT""",
    """CREATE TABLE notes (
        run_id TEXT NOT NULL REFERENCES runs, task_id TEXT NOT NULL REFERENCES tasks,
        attempt_id TEXT NOT NULL REFERENCES attempts, step_id TEXT NOT NULL REFERENCES steps,
        position INTEGER NOT NULL, rule TEXT NOT NULL, path TEXT NOT NULL, detail TEXT NOT NULL,
        notes_total INTEGER NOT NULL, seq INTEGER NOT NULL REFERENCES events(seq), PRIMARY KEY(step_id, position)
    ) STRICT""",
)


class WriterBroken(Exception):
    """確定したか分からない。閉じて再生してから同じイベントを送る。"""


@dataclass(frozen=True)
class WriterHooks:
    after_artifact_tmp: Callable[[], None] | None = None
    after_artifact_placed: Callable[[], None] | None = None
    before_commit: Callable[[], None] | None = None


@dataclass(frozen=True)
class AppendResult:
    seq: int
    applied: bool


@dataclass(frozen=True)
class VerifyReport:
    integrity: str
    meta: str
    events: str
    projections: str
    artifacts: str
    unreferenced: int
    temporary: int

    @property
    def ok(self) -> bool:
        return all(check == "ok" for check in
                   (self.integrity, self.meta, self.events, self.projections, self.artifacts))


def _check_identity(location: StateLocation) -> None:
    check_entries(location.path)
    if read_marker(location.path) != location:
        raise ConfigError("置き場の目印が変わりました")


@contextmanager
def _connect(location: StateLocation, mode: Literal["rwc", "rw", "ro"]) -> Generator[sqlite3.Connection]:
    _check_identity(location)
    if mode != "rwc" and check_file(location.database) is None:
        raise ConfigError(INCOMPLETE)
    uri = f"{location.database.as_uri()}?mode={mode}"
    with closing(sqlite3.connect(uri, uri=True, autocommit=True)) as db:
        db.execute("PRAGMA busy_timeout=5000")
        db.execute("PRAGMA trusted_schema=OFF")
        if mode != "ro":
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("PRAGMA synchronous=FULL")
        yield db


def _has_schema(db: sqlite3.Connection) -> bool:
    return db.execute("SELECT 1 FROM sqlite_schema LIMIT 1").fetchone() is not None


def _check_db(db: sqlite3.Connection, location: StateLocation, *, verifying: bool = False) -> bool:
    if not _has_schema(db):
        raise ConfigError(INCOMPLETE)
    if db.execute("PRAGMA journal_mode").fetchone()[0] != "wal":
        raise ConfigError("状態 DB の journal_mode が WAL ではありません")
    if not db.execute("SELECT 1 FROM sqlite_schema WHERE type='table' AND name='meta'").fetchone():
        raise ConfigError("状態 DB に meta がありません")
    meta = dict(db.execute("SELECT key,value FROM meta"))
    if meta.get("format") != FORMAT:
        raise ConfigError(f"状態 DB の形式が違います。{FORMAT} が必要です")
    same = meta == location.meta
    if not same and not verifying:
        raise ConfigError("状態 DB の meta が目印と違います")
    return same


def create_schema(location: StateLocation) -> bool:
    """init のロック内だけで呼ぶ。既存の DB に対しては検査だけを行う。"""
    with _connect(location, "rwc") as db:
        if _has_schema(db):
            _check_db(db, location)
            return False
        if db.execute("PRAGMA journal_mode=WAL").fetchone()[0] != "wal":
            raise ConfigError("状態 DB を WAL にできません")
        db.execute("BEGIN IMMEDIATE")
        try:
            for statement in _SCHEMA:
                db.execute(statement)
            db.executemany("INSERT INTO meta VALUES (?,?)", location.meta.items())
            db.execute("COMMIT")
        except BaseException:
            if db.in_transaction:
                db.execute("ROLLBACK")
            raise
        return True


# 列名と表名は固定した記録型だけから作る。イベントや DB の文字列を SQL に埋め込まない。
@dataclass(frozen=True)
class _Projection:
    columns: tuple[str, ...]
    write: str
    read: str


def _projection(record: type[Record | NoteRecord], table: str, key: str) -> _Projection:
    columns = tuple(f.name for f in fields(record))
    names = ",".join(columns)
    params = ",".join("?" for _ in columns)
    write = f"INSERT INTO {table} ({names}) VALUES ({params})"
    if record is not NoteRecord:
        updates = ",".join(f"{col}=excluded.{col}" for col in columns if col != key)
        write += f" ON CONFLICT({key}) DO UPDATE SET {updates}"
    return _Projection(columns, write, f"SELECT {names} FROM {table}")


_PROJECTIONS = {
    RunRecord: _projection(RunRecord, "runs", "run_id"),
    TaskRecord: _projection(TaskRecord, "tasks", "task_id"),
    AttemptRecord: _projection(AttemptRecord, "attempts", "attempt_id"),
    StepRecord: _projection(StepRecord, "steps", "step_id"),
    NoteRecord: _projection(NoteRecord, "notes", "step_id"),
}


def _values(record: Record | NoteRecord, seq: int) -> tuple[object, ...]:
    values: list[object] = []
    for column in _PROJECTIONS[type(record)].columns:
        value: object = seq if column == "seq" else getattr(record, column)
        if isinstance(value, dict):
            value = canonical_json(cast(JsonObject, value))
        values.append(value)
    return tuple(values)


def _write_changes(db: sqlite3.Connection, changes: Changes, seq: int) -> None:
    record = changes.record
    db.execute(_PROJECTIONS[type(record)].write, _values(record, seq))
    if changes.notes:
        db.executemany(_PROJECTIONS[NoteRecord].write, (_values(note, seq) for note in changes.notes))


def _refs(db: sqlite3.Connection, seq: int) -> tuple[ArtifactRef, ...]:
    return tuple(ArtifactRef(digest, size, name) for digest, size, name in db.execute(
        "SELECT sha256,size,name FROM event_artifacts WHERE seq=? ORDER BY position", (seq,)
    ))


def _events(db: sqlite3.Connection, *, after: int | None = None) -> Iterator[StoredEvent]:
    # 2 つのカーソルを同じ読み取りトランザクションで順に進め、イベントごとの問い合わせを避ける。
    where = "" if after is None else " WHERE seq > ?"
    params = () if after is None else (after,)
    refs = iter(db.execute(
        "SELECT seq,position,sha256,size,name FROM event_artifacts" + where + " ORDER BY seq,position", params,
    ))
    ref = next(refs, None)
    for seq, eid, kind, rid, tid, aid, sid, raw, when in db.execute(
        "SELECT seq,event_id,kind,run_id,task_id,attempt_id,step_id,payload,recorded_at FROM events" + where + " ORDER BY seq", params,
    ):
        items: list[ArtifactRef] = []
        while ref is not None and ref[0] <= seq:
            if ref[0] != seq or ref[1] != len(items):
                raise StateCorrupt(ref[0], "成果物の参照の seq または位置が不正です")
            items.append(ArtifactRef(ref[2], ref[3], ref[4]))
            ref = next(refs, None)
        try:
            payload = cast(JsonObject, json.loads(raw))
            event_kind = EventKind(kind)
            if datetime.fromisoformat(when).tzinfo != UTC:
                raise ValueError("記録時刻が UTC ではありません")
        except (ValueError, RecursionError) as error:
            raise StateCorrupt(seq, f"イベントを読めません: {error}") from error
        yield StoredEvent(rid, tid, aid, sid, event_id=eid, kind=event_kind, payload=payload,
                          artifacts=tuple(items), seq=seq, recorded_at=when)
    if ref is not None:
        raise StateCorrupt(ref[0], "対応するイベントのない成果物の参照です")


@contextmanager
def _snapshot(location: StateLocation) -> Generator[sqlite3.Connection]:
    with _connect(location, "ro") as db:
        db.execute("BEGIN")
        try:
            yield db
        except BaseException:
            db.execute("ROLLBACK")
            raise
        else:
            db.execute("COMMIT")


def read_state(location: StateLocation) -> StateModel:
    with _snapshot(location) as db:
        _check_db(db, location)
        return machine.replay(_events(db))


def read_events(location: StateLocation, *, after: int = 0) -> tuple[int | None, list[StoredEvent]]:
    """同じ確定時点の末尾と差分を返す。過去のイベントの再生や写しの検査は行わない。"""
    if not 0 <= after < 2**63:
        raise ConfigError("seq の範囲が不正です")
    with _snapshot(location) as db:
        _check_db(db, location)
        last: int | None = db.execute("SELECT max(seq) FROM events").fetchone()[0]
        events: list[StoredEvent] = []
        for event in _events(db, after=after):
            try:
                validate_event(event, rules=None)
            except ValueError as error:
                raise StateCorrupt(event.seq, str(error)) from error
            events.append(event)
    return last, events


def read_artifact_ref(location: StateLocation, digest: str) -> ArtifactRef:
    """配置済みでもイベントの確定前や参照のない成果物は公開しない。"""
    try:
        validate_digest(digest)
    except EventError as error:
        raise ConfigError(str(error)) from error
    with _snapshot(location) as db:
        _check_db(db, location)
        row = db.execute(
            "SELECT seq,size,name FROM event_artifacts JOIN events USING(seq) WHERE sha256=? LIMIT 1", (digest,),
        ).fetchone()
    if row is None:
        raise ArtifactMissing("確定したイベントにこの成果物の参照がありません")
    seq, size, name = row
    try:
        validate_name(name)
    except EventError as error:
        raise StateCorrupt(seq, str(error)) from error
    if not 0 <= size <= MAX_ARTIFACT_SIZE:
        raise StateCorrupt(seq, "成果物の大きさが不正です")
    return ArtifactRef(digest, size, name)


class StateWriter:
    """開いてから閉じるまで置き場のロックと接続を持つ。"""

    def __init__(self, db: sqlite3.Connection, location: StateLocation, context: StateContext, hooks: WriterHooks):
        self._db = db
        self._location = location
        self._context = context
        self._hooks = hooks
        self._broken = False
        self.model = machine.replay(_events(db))
        self.artifacts = ArtifactStore(location, after_tmp=hooks.after_artifact_tmp, after_placed=hooks.after_artifact_placed)

    @property
    def location(self) -> StateLocation:
        return self._location

    @property
    def usable(self) -> bool:
        """確定が不明な場合や閉じた後には、掃除の意図も追記できない。"""
        return not self._broken

    @classmethod
    @contextmanager
    def open(cls, location: StateLocation, context: StateContext, hooks: WriterHooks | None = None) -> Generator[Self]:
        # 取得済みの location が古ければ、別のディレクトリに lock も作らない。
        _check_identity(location)
        with WriterLock(location.path), _connect(location, "rw") as db:
            _check_db(db, location)
            writer = cls(db, location, context, hooks or WriterHooks())
            try:
                yield writer
            finally:
                writer._broken = True

    def event_artifacts(self, seq: int) -> tuple[ArtifactRef, ...]:
        """確定済みのイベントの成果物を、記録した順に返す。"""
        if self._broken:
            raise WriterBroken("書き手を開き直してからやり直してください")
        return _refs(self._db, seq)

    def attempt_artifacts(self, attempt_id: str) -> tuple[ArtifactRef, ...]:
        """開始時に確定した依頼や観測を含め、同じ成果物は初出の位置で一度だけ返す。"""
        if self._broken:
            raise WriterBroken("書き手を開き直してからやり直してください")
        rows = self._db.execute(
            "SELECT sha256,size,name FROM events JOIN event_artifacts USING(seq) "
            "WHERE attempt_id=? ORDER BY seq,position", (attempt_id,),
        )
        return tuple(dict.fromkeys(ArtifactRef(*row) for row in rows))

    def _rollback(self) -> None:
        self._broken = True
        self._db.execute("ROLLBACK")
        self._broken = False

    def append(self, event: Event) -> AppendResult:
        if self._broken:
            raise WriterBroken("書き手を開き直してからやり直してください")
        payload = validate_event(event, rules=RULES, step_kind=self.model.step_kind(event.step_id))
        db = self._db
        try:
            db.execute("BEGIN IMMEDIATE")
            seq: int = db.execute("SELECT coalesce(max(seq),0) FROM events").fetchone()[0]
            if seq != self.model.last_seq:
                raise StateCorrupt(seq, "ロックの外でイベントが変更されました")
            previous = db.execute(
                "SELECT seq,kind,run_id,task_id,attempt_id,step_id,payload FROM events WHERE event_id=?",
                (event.event_id,),
            ).fetchone()
            values = (event.kind, event.run_id, event.task_id, event.attempt_id, event.step_id, payload)
            if previous is not None:
                if previous[1:] != values or _refs(db, previous[0]) != event.artifacts:
                    raise EventConflict(f"同じ event_id の記録と内容が違います: {event.event_id}")
                self._rollback()
                return AppendResult(previous[0], False)

            when = timestamp(self._context)
            changes = machine.plan(self.model, event, recorded_at=when)
            for ref in event.artifacts:
                self.artifacts.check(ref)
            cursor = db.execute(
                "INSERT INTO events(event_id,kind,run_id,task_id,attempt_id,step_id,payload,recorded_at)"
                " VALUES (?,?,?,?,?,?,?,?)", (event.event_id, *values, when)
            )
            if cursor.lastrowid != seq + 1:
                raise StateCorrupt(seq, "イベントの seq が連続していません")
            seq += 1
            if event.artifacts:
                db.executemany(
                    "INSERT INTO event_artifacts(seq,position,name,sha256,size) VALUES (?,?,?,?,?)",
                    ((seq, i, ref.name, ref.sha256, ref.size) for i, ref in enumerate(event.artifacts)),
                )
            _write_changes(db, changes, seq)
            if self._hooks.before_commit:
                self._hooks.before_commit()
        except BaseException:
            if not self._broken and db.in_transaction:
                self._rollback()
            raise

        # COMMIT の応答が消えた場合や、確定直後の中断では開き直すまで追記しない。
        self._broken = True
        db.execute("COMMIT")
        machine.commit(self.model, changes, seq)
        self._broken = False
        return AppendResult(seq, True)


def _compare(db: sqlite3.Connection, model: StateModel) -> str:
    tables: tuple[tuple[str, type[Record | NoteRecord], Iterable[Record | NoteRecord]], ...] = (
        ("runs", RunRecord, model.runs.values()), ("tasks", TaskRecord, model.tasks.values()),
        ("attempts", AttemptRecord, model.attempts.values()), ("steps", StepRecord, model.steps.values()),
        ("notes", NoteRecord, model.notes.values()),
    )
    errors: list[str] = []
    for table, record, records in tables:
        expected = {_values(row, row.seq) for row in records}
        for actual in db.execute(_PROJECTIONS[record].read):
            if actual not in expected:
                errors.append(table)
                break
            expected.remove(actual)
        else:
            if expected:
                errors.append(table)
    return f"再生と違う表: {', '.join(errors)}" if errors else "ok"


def _files(root: Path) -> Iterator[Path]:
    if check_directory(root):
        for directory in root.iterdir():
            if check_directory(directory):
                yield from directory.iterdir()


def _verify_artifacts(db: sqlite3.Connection, location: StateLocation) -> tuple[str, int, int]:
    store = ArtifactStore(location)
    checked: set[tuple[str, int]] = set()
    referenced: set[Path] = set()
    first_error = ""
    for digest, size, name in db.execute("SELECT sha256,size,name FROM event_artifacts ORDER BY seq,position"):
        if (digest, size) in checked:
            continue
        checked.add((digest, size))
        try:
            referenced.add(store.path_of(digest))
            store.verify_file(ArtifactRef(digest, size, name))
        except (ArtifactMissing, ConfigError, ValueError) as error:
            if not first_error:
                first_error = str(error)
    orphaned = sum(file not in referenced for file in _files(store.root / "sha256"))
    tmp = store.root / "tmp"
    temporary = sum(1 for _ in tmp.iterdir()) if check_directory(tmp) else 0
    return first_error or "ok", orphaned, temporary


def verify(location: StateLocation) -> VerifyReport:
    with _snapshot(location) as db:
        same = _check_db(db, location, verifying=True)
        integrity = " / ".join(row[0] for row in db.execute("PRAGMA integrity_check"))
        meta = "ok" if same else "目印と meta が違います"
        try:
            model = machine.replay(_events(db))
        except StateCorrupt as error:
            events = str(error)
            projections = "再生できないため確かめられません"
        else:
            events = "ok"
            projections = _compare(db, model)
        artifacts, unreferenced, temporary = _verify_artifacts(db, location)
        return VerifyReport(integrity, meta, events, projections, artifacts, unreferenced, temporary)
