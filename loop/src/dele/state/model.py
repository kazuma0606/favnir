"""イベントの境界で形を確かめる。遷移の前提と ID の採番は machine が扱う。"""

import json
import math
import re
import uuid
from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from typing import cast

from dele.evaluator.model import JsonObject, JsonValue
from dele.precheck.model import RULES, SCHEMA, Decision, Rule

MAX_PAYLOAD = 64 * 1024
MAX_NOTES = 20
MAX_ARTIFACT_SIZE = 1024**3
_ID = re.compile(r"[0-9a-z][0-9a-z-]{0,63}")
_RULE = re.compile(r"[A-Z][0-9]+")
_COMMIT = re.compile(r"[0-9a-f]{40}")
_SHA256 = re.compile(r"[0-9a-f]{64}")
_NAME = re.compile(r"[0-9A-Za-z._-]+(?:/[0-9A-Za-z._-]+)*")
_CONTROL = re.compile(r"[\x00-\x1f\x7f-\x9f]")
_SURROGATE = re.compile(r"[\ud800-\udfff]")


class EventError(ValueError):
    """イベントの形または ID の誤り。"""


class TransitionError(ValueError):
    """遷移の前提を満たさない。"""

    def __init__(self, rule: str, detail: str):
        self.rule = rule
        super().__init__(f"{rule}: {detail}")


class DuplicateTaskKey(TransitionError):
    def __init__(self, task_id: str):
        self.task_id = task_id
        super().__init__("task.added", f"同じ key の task が既にあります: {task_id}")


class EventConflict(ValueError):
    """確定したイベントと ID だけが同じ。"""


class RunState(StrEnum):
    RUNNING = "running"
    STOPPED = "stopped"
    COMPLETED = "completed"


class TaskState(StrEnum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    PASSED = "passed"
    NEEDS_HUMAN = "needs_human"


class AttemptState(StrEnum):
    RUNNING = "running"
    PASSED = "passed"
    FAILED = "failed"
    ABORTED = "aborted"


class StepState(StrEnum):
    OPEN = "open"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    ERROR = "error"
    ABANDONED = "abandoned"


class StepKind(StrEnum):
    WORKTREE = "worktree"
    WORKER = "worker"
    APPLY = "apply"
    PRECHECK = "precheck"
    EVALUATE = "evaluate"
    COMMIT = "commit"
    CLEANUP = "cleanup"
    REPORT = "report"


class StopReason(StrEnum):
    NEEDS_HUMAN = "needs_human"
    ENVIRONMENT = "environment"
    MANUAL = "manual"
    LIMIT = "limit"


class FailReason(StrEnum):
    PATCH_FAILED = "patch_failed"
    PRECHECK_REJECTED = "precheck_rejected"
    GATE_FAILED = "gate_failed"
    CANDIDATE_ERROR = "candidate_error"
    NO_CHANGE = "no_change"
    TIMEOUT = "timeout"


class AbortReason(StrEnum):
    ENVIRONMENT = "environment"
    INTERRUPTED = "interrupted"
    MANUAL = "manual"
    LIMIT = "limit"


class EventKind(StrEnum):
    RUN_STARTED = "run.started"
    RUN_STOPPED = "run.stopped"
    RUN_RESUMED = "run.resumed"
    RUN_COMPLETED = "run.completed"
    TASK_ADDED = "task.added"
    TASK_STARTED = "task.started"
    TASK_PASSED = "task.passed"
    TASK_ESCALATED = "task.escalated"
    TASK_REOPENED = "task.reopened"
    ATTEMPT_STARTED = "attempt.started"
    ATTEMPT_FINISHED = "attempt.finished"
    STEP_STARTED = "step.started"
    STEP_FINISHED = "step.finished"
    STEP_ABANDONED = "step.abandoned"


@dataclass(frozen=True, slots=True)
class ArtifactRef:
    sha256: str
    size: int
    name: str


@dataclass(frozen=True, slots=True)
class Ids:
    run_id: str
    task_id: str | None = None
    attempt_id: str | None = None
    step_id: str | None = None


@dataclass(frozen=True, slots=True, kw_only=True)
class Event(Ids):
    event_id: str
    kind: EventKind
    payload: JsonObject
    artifacts: tuple[ArtifactRef, ...] = ()


@dataclass(frozen=True, slots=True, kw_only=True)
class StoredEvent(Event):
    seq: int
    recorded_at: str


def new_id(prefix: str) -> str:
    if prefix not in ("run", "task", "att", "step", "store"):
        raise EventError(f"未知の ID の接頭辞: {prefix}")
    return f"{prefix}-{uuid.uuid7().hex}"


def validate_name(name: object) -> None:
    if (not isinstance(name, str) or len(name) > 200 or not _NAME.fullmatch(name)
            or any(part in {".", ".."} for part in name.split("/"))):
        raise EventError(f"成果物の名前が不正です: {name!r}")


def validate_digest(digest: object) -> None:
    if not isinstance(digest, str) or not _SHA256.fullmatch(digest):
        raise EventError("成果物の sha256 が不正です")


def _check_json(value: object, depth: int) -> None:
    if isinstance(value, str):
        if _SURROGATE.search(value):
            raise EventError("JSON の文字列にサロゲートがあります")
    elif value is None or isinstance(value, bool):
        return
    elif isinstance(value, int):
        if not -(2**63) <= value < 2**63:
            raise EventError("JSON の整数は符号付き 64 ビットまでです")
    elif isinstance(value, float):
        if not math.isfinite(value):
            raise EventError("JSON の浮動小数は有限の値にしてください")
    elif isinstance(value, (list, dict)):
        if depth >= 32:
            raise EventError("JSON の入れ子は 32 段までです")
        if isinstance(value, dict):
            for key, child in cast(dict[object, object], value).items():
                if not isinstance(key, str):
                    raise EventError("JSON のキーは文字列にしてください")
                _check_json(key, depth + 1)
                _check_json(child, depth + 1)
        else:
            for child in cast(list[object], value):
                _check_json(child, depth + 1)
    else:
        raise EventError(f"JSON でない値です: {type(value).__name__}")


def canonical_json(payload: JsonObject) -> str:
    _check_json(payload, 0)
    result = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)
    if len(result.encode("utf-8")) > MAX_PAYLOAD:
        raise EventError("イベントの中身は 64 KiB までです")
    return result


def _fields(obj: JsonObject, required: str = "", optional: str = "") -> None:
    missing = set(required.split()).difference(obj)
    extra = set(obj).difference(required.split(), optional.split())
    if missing or extra:
        raise EventError(f"項目が違います（不足 {sorted(missing)}、余分 {sorted(extra)}）")


def _object(value: JsonValue, key: str) -> JsonObject:
    if not isinstance(value, dict):
        raise EventError(f"{key} は object にしてください")
    return value


def _text(obj: JsonObject, key: str, limit: int = 2000, *, label: bool = False) -> str:
    value = obj.get(key)
    if not isinstance(value, str) or len(value) > limit or (label and (not value or _CONTROL.search(value))):
        raise EventError(f"{key} の文字列が不正です（{limit} 文字まで）")
    return value


def _integer(value: JsonValue, key: str, minimum: int) -> int:
    if type(value) is not int or value < minimum:
        raise EventError(f"{key} は {minimum} 以上の整数にしてください")
    return value


def _choice[T: StrEnum](obj: JsonObject, key: str, enum: type[T]) -> T:
    value = _text(obj, key)
    try:
        return enum(value)
    except ValueError as error:
        raise EventError(f"{key} の値が不正です: {value!r}") from error


def _rule(value: JsonValue, decision: Decision, rules: Mapping[str, Rule] | None) -> str:
    if not isinstance(value, str) or not _RULE.fullmatch(value):
        raise EventError(f"規則の形が不正です: {value!r}")
    if rules is not None and (value not in rules or rules[value].decision != decision):
        raise EventError(f"{value} は {decision} の規則ではありません")
    return value


def _precheck(
    status: StepState, summary: JsonObject, artifacts: tuple[ArtifactRef, ...], rules: Mapping[str, Rule] | None,
) -> None:
    if status == StepState.ERROR:
        _fields(summary, optional="detail cause")
        if "cause" in summary and summary["cause"] not in ("limit", "environment"):
            raise EventError("事前検査の停止理由が不正です")
        if "detail" in summary:
            _text(summary, "detail")
        return
    if sum(ref.name == "precheck.json" for ref in artifacts) != 1:
        raise EventError("precheck.json の参照がちょうど 1 つ必要です")
    if status == StepState.FAILED:
        _fields(summary, "verdict reject_rules notes notes_total")
        rejected = summary["reject_rules"]
        if not isinstance(rejected, list) or not rejected:
            raise EventError("reject_rules は空でない配列にしてください")
        codes = [_rule(code, Decision.REJECT, rules) for code in rejected]
        if codes != sorted(set(codes)):
            raise EventError("reject_rules は重複のない昇順にしてください")
    else:
        _fields(summary, "verdict notes notes_total")
    if summary["verdict"] != ("reject" if status == StepState.FAILED else "pass"):
        raise EventError("precheck の verdict と status が合いません")
    notes = summary["notes"]
    if not isinstance(notes, list) or len(notes) > MAX_NOTES:
        raise EventError(f"notes は {MAX_NOTES} 件までの配列にしてください")
    _integer(summary["notes_total"], "notes_total", len(notes))
    for entry in notes:
        note = _object(entry, "note")
        _fields(note, "rule path detail")
        _rule(note["rule"], Decision.NOTE, rules)
        _text(note, "path", 200)
        _text(note, "detail", 400)


def _check_header(kind: object, event_id: object, artifacts: object) -> None:
    # dataclass の型注釈だけでは、型検査を通していない呼び出し元の値は制限できない。
    if not isinstance(kind, EventKind):
        raise EventError(f"イベントの種類が不正です: {kind!r}")
    if not isinstance(event_id, str) or not event_id.isascii():
        raise EventError("event_id は ASCII の文字列にしてください")
    if not isinstance(artifacts, tuple):
        raise EventError("成果物の参照はタプルにしてください")
    for ref in cast(tuple[object, ...], artifacts):
        if not isinstance(ref, ArtifactRef):
            raise EventError("成果物の参照は ArtifactRef にしてください")
        validate_digest(ref.sha256)
        validate_name(ref.name)
        if _integer(ref.size, "size", 0) > MAX_ARTIFACT_SIZE:
            raise EventError("成果物は 1 GiB までです")


def validate_event(
    event: Event, *, rules: Mapping[str, Rule] | None, step_kind: StepKind | None = None,
) -> str:
    """形を確かめ、DB と比較する正規化済みの中身を返す。step の種類は開始記録から引く。"""
    kind = event.kind
    _check_header(kind, event.event_id, event.artifacts)
    prefixes = ("run", "task", "att", "step")
    count = {"run": 1, "task": 2, "attempt": 3, "step": 4}[kind.partition(".")[0]]
    for i, (prefix, value) in enumerate(zip(prefixes, (event.run_id, event.task_id, event.attempt_id, event.step_id))):
        if i < count:
            if not isinstance(value, str) or not value.startswith(prefix + "-") or not _ID.fullmatch(value[len(prefix) + 1:]):
                raise EventError(f"{prefix} の ID が不正です")
        elif value is not None:
            raise EventError(f"{kind} に {prefix} の ID は不要です")
    data = _object(event.payload, "payload")
    encoded = canonical_json(data)
    match kind:
        case EventKind.RUN_STARTED:
            _fields(data, "base_commit roadmap dele_version", "evaluator_commit")
            for field in ("base_commit", "evaluator_commit"):
                if field in data and not _COMMIT.fullmatch(_text(data, field)):
                    raise EventError(f"{field} は小文字の 16 進 40 桁にしてください")
            _text(data, "roadmap", 500)
            _text(data, "dele_version", 50, label=True)
        case EventKind.RUN_STOPPED:
            _fields(data, "reason detail")
            _choice(data, "reason", StopReason)
            _text(data, "detail")
        case EventKind.RUN_RESUMED | EventKind.TASK_ESCALATED | EventKind.TASK_REOPENED | EventKind.STEP_ABANDONED:
            _fields(data, "detail")
            _text(data, "detail")
        case EventKind.TASK_ADDED:
            _fields(data, "key title")
            _text(data, "key", 200, label=True)
            _text(data, "title", 500)
        case EventKind.ATTEMPT_STARTED:
            _fields(data, "number")
            _integer(data["number"], "number", 1)
        case EventKind.ATTEMPT_FINISHED:
            _fields(data, "outcome reason detail")
            outcome = _choice(data, "outcome", AttemptState)
            if outcome == AttemptState.FAILED:
                _choice(data, "reason", FailReason)
            elif outcome == AttemptState.ABORTED:
                _choice(data, "reason", AbortReason)
            elif outcome != AttemptState.PASSED or data["reason"] is not None:
                raise EventError("attempt の outcome と reason が合いません")
            _text(data, "detail")
        case EventKind.STEP_STARTED:
            _fields(data, "step intent")
            _choice(data, "step", StepKind)
            _object(data["intent"], "intent")
        case EventKind.STEP_FINISHED:
            _fields(data, "status summary")
            status = _choice(data, "status", StepState)
            if status not in (StepState.SUCCEEDED, StepState.FAILED, StepState.ERROR):
                raise EventError("step.finished の status が不正です")
            summary = _object(data["summary"], "summary")
            if step_kind == StepKind.PRECHECK:
                _precheck(status, summary, event.artifacts, rules)
            if step_kind == StepKind.EVALUATE:
                expected = {StepState.SUCCEEDED: "pass", StepState.FAILED: "fail", StepState.ERROR: "error"}
                if summary.get("verdict") != expected[status]:
                    raise EventError("evaluate の verdict と status が合いません")
        case EventKind.RUN_COMPLETED | EventKind.TASK_STARTED | EventKind.TASK_PASSED:
            _fields(data)
    return encoded


def printable(text: str) -> str:
    return "".join(char if char.isprintable() else char.encode("unicode_escape").decode("ascii") for char in text)


def precheck_summary(report: JsonObject) -> tuple[StepState, JsonObject]:
    """報告全体は成果物に残し、ここでは表示と問い合わせに使う分だけ取り出す。"""
    if report.get("schema") != SCHEMA:
        raise EventError("事前検査の schema が違います")
    findings = report.get("findings")
    if not isinstance(findings, list):
        raise EventError("事前検査の findings は配列にしてください")
    notes: list[JsonValue] = []
    total = 0
    rejected: set[str] = set()
    for item in findings:
        entry = _object(item, "finding")
        decision = _choice(entry, "decision", Decision)
        code = _rule(entry.get("rule"), decision, RULES)
        if decision == Decision.REJECT:
            rejected.add(code)
        else:
            total += 1
            if len(notes) < MAX_NOTES:
                path, detail = entry.get("path"), entry.get("detail")
                if not isinstance(path, str) or not isinstance(detail, str):
                    raise EventError("印の path と detail は文字列にしてください")
                notes.append({"rule": code, "path": printable(path)[:200], "detail": printable(detail)[:400]})
    verdict = "reject" if rejected else "pass"
    if report.get("verdict") != verdict:
        raise EventError("事前検査の verdict と findings が合いません")
    summary: JsonObject = {"verdict": verdict, "notes": notes, "notes_total": total}
    if rejected:
        summary["reject_rules"] = [code for code in sorted(rejected)]
        return StepState.FAILED, summary
    return StepState.SUCCEEDED, summary
