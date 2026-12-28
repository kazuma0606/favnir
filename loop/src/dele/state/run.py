"""dele state の操作と表示。表示は確定したイベントを元にする。"""

import json
from collections import Counter
from typing import BinaryIO, TypedDict

from dele import __version__
from dele.config import Config
from dele.state.artifacts import ArtifactStore
from dele.state.init import InitResult, init_store
from dele.state.location import FORMAT, StateContext, StateLocation, open_location
from dele.state.machine import StateModel
from dele.state.model import AttemptState, StepState, TaskState, printable
from dele.state.store import VerifyReport, read_artifact_ref, read_events, read_state, verify


class _Run(TypedDict):
    run_id: str
    state: str
    stop_reason: str | None
    started_at: str
    tasks: dict[str, int]


class _Task(TypedDict):
    task_id: str
    key: str
    state: str
    attempts: int
    failed: int
    aborted: int
    open_step: dict[str, str] | None


def state_init(config: Config, context: StateContext) -> InitResult:
    return init_store(config, context)


def state_verify(config: Config, context: StateContext) -> VerifyReport:
    return verify(open_location(config, context))


def format_init(result: InitResult) -> str:
    status = {"created": "作成しました", "completed": "続きを作成しました", "existing": "既にあります"}
    return (f"状態の置き場: {printable(str(result.location.path))}\n"
            f"store_id: {result.location.store_id}\n形式: {FORMAT}\n結果: {status[result.status]}")


def format_verify(report: VerifyReport) -> str:
    checks = (("SQLite の整合性", report.integrity), ("目印と meta", report.meta), ("イベントの再生", report.events),
              ("状態の写し", report.projections), ("成果物", report.artifacts))
    lines = [f"{label}: {printable(result)}" for label, result in checks]
    lines += [f"参照されない成果物: {report.unreferenced}", f"書きかけ: {report.temporary}"]
    return "\n".join(lines)


def _runs(model: StateModel) -> list[_Run]:
    counts = Counter((t.run_id, t.state) for t in model.tasks.values())
    return [
        _Run(run_id=r.run_id, state=r.state, stop_reason=r.stop_reason, started_at=r.started_at,
             tasks={state.value: counts[r.run_id, state] for state in TaskState})
        for r in model.runs.values()
    ]


def _tasks(model: StateModel, rid: str | None) -> list[_Task]:
    counts = Counter((a.task_id, a.state) for a in model.attempts.values() if a.run_id == rid)
    tasks: list[_Task] = []
    for task in model.tasks.values():
        if task.run_id != rid:
            continue
        tid = task.task_id
        attempt = model.latest_attempt(tid)
        step = model.latest_step(attempt.attempt_id) if attempt else None
        opened = {"step_id": step.step_id, "kind": step.kind.value} if step and step.state == StepState.OPEN else None
        tasks.append(_Task(task_id=tid, key=task.key, state=task.state,
                           attempts=sum(counts[tid, state] for state in AttemptState),
                           failed=counts[tid, AttemptState.FAILED], aborted=counts[tid, AttemptState.ABORTED], open_step=opened))
    return tasks


def _show(location: StateLocation, model: StateModel, as_json: bool) -> str:
    runs = _runs(model)
    rid = model.running or next(reversed(model.runs), None)
    tasks = _tasks(model, rid)
    if as_json:
        return json.dumps({
            "schema": "dele.state.show/1", "dele_version": __version__, "state_dir": str(location.path),
            "format": FORMAT, "store_id": location.store_id,
            "events": {"count": model.count, "last_seq": model.last_seq or None, "last_recorded_at": model.last_recorded_at},
            "runs": runs, "current_run": {"run_id": rid, "tasks": tasks} if rid else None,
            "notes": len(model.notes),
        }, ensure_ascii=False, indent=2)
    lines = [
        f"状態の置き場: {printable(str(location.path))}", f"dele {__version__} / {FORMAT} / {location.store_id}",
        f"イベント: {model.count} 件（最後の seq: {model.last_seq or 'なし'}、時刻: {model.last_recorded_at or 'なし'}）",
        f"事前検査の印: {len(model.notes)} 件",
    ]
    for run in runs:
        counts = "、".join(f"{name} {count}" for name, count in run["tasks"].items())
        lines.append(f"{run['run_id']} {run['state']}（停止理由: {run['stop_reason'] or 'なし'}、開始: {run['started_at']}） {counts}")
    lines.append(f"現在または最後の実行: {rid or 'なし'}")
    for task in tasks:
        opened = task["open_step"]
        step = f"{opened['step_id']} {opened['kind']}" if opened else "なし"
        lines.append(f"  {task['task_id']} {printable(task['key'])} {task['state']} 試行 {task['attempts']}、"
                     f"不合格 {task['failed']}、中断 {task['aborted']}、開いた段階: {step}")
    return "\n".join(lines)


def state_show(config: Config, context: StateContext, *, as_json: bool) -> str:
    location = open_location(config, context)
    return _show(location, read_state(location), as_json)


def state_events(config: Config, context: StateContext, *, after: int, as_json: bool) -> str:
    location = open_location(config, context)
    last, events = read_events(location, after=after)
    if not as_json:
        return "\n".join(f"{e.seq}  {e.recorded_at}  {e.kind.value}  {printable(e.event_id)}" for e in events)
    return json.dumps({
        "schema": "dele.state.events/1", "dele_version": __version__, "format": FORMAT,
        "store_id": location.store_id, "after": after, "last_seq": last,
        "events": [{
            "seq": e.seq, "event_id": e.event_id, "kind": e.kind.value, "run_id": e.run_id,
            "task_id": e.task_id, "attempt_id": e.attempt_id, "step_id": e.step_id, "payload": e.payload,
            "artifacts": [{"name": ref.name, "sha256": ref.sha256, "size": ref.size} for ref in e.artifacts],
            "recorded_at": e.recorded_at,
        } for e in events],
    }, ensure_ascii=False, allow_nan=False, indent=2)


def state_artifact(config: Config, context: StateContext, digest: str, output: BinaryIO) -> None:
    location = open_location(config, context)
    ref = read_artifact_ref(location, digest)
    ArtifactStore(location).copy_verified(ref, output)
