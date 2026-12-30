"""一実行で一つのタスクを扱う。中断した実行では後片付けと結果の確定だけを続ける。"""

import json
from dataclasses import dataclass
from pathlib import Path

from dele import __version__
from dele.controller.area import remove_temporary
from dele.controller.evaluate import check_candidate, evaluate_candidate
from dele.controller.outcome import decide
from dele.controller.publish import check_saved, reconcile, save_candidate
from dele.controller.report import write_report
from dele.controller.task import ROADMAP, TASK_KEY, TITLE, Control
from dele.errors import ConfigError
from dele.evaluator.model import JsonObject
from dele.evaluator.workspace import GitError
from dele.resources.budget import MAX_FAILURES, Budget, ResourceStop, policy
from dele.resources.process import ensure_idle, monitor, watch
from dele.resources.isolation import ISOLATION, LinuxTools, check_namespace
from dele.resources.readiness import check_ancestors, check_isolated_tools, check_offline
from dele.state.location import check_directory
from dele.state.lock import StateBusy, WriterLock
from dele.state.machine import AttemptRecord, StepRecord, TaskRecord, make_event, task_by_key
from dele.state.model import (
    AbortReason, ArtifactRef, AttemptState, EventKind as K, FailReason, Ids, RunState, StepKind, StepState,
    StopReason, TaskState, new_id,
)
from dele.state.steps import record_step
from dele.state.store import StateWriter
from dele.worker import FakeWorker, PreparedCandidate, Worker, prepare_candidate
from dele.worker.dependencies import DependencyTask, MODEL
from dele.worker.model import WorkerRequest, validate_timeout
from dele.worker.ollama import DEFAULT_WORKER_SECONDS, OllamaWorker
from dele.worker.worktree import recover_worktree


@dataclass(frozen=True, slots=True)
class RunResult:
    run_id: str
    state: RunState
    attempt: AttemptRecord | None
    report: Path | None
    commit: str | None
    ref: str | None
    stop_reason: StopReason | None
    detail: str
    failed: int

    @property
    def exit_code(self) -> int:
        if (self.attempt is None or self.attempt.state == AttemptState.ABORTED
                or self.stop_reason in (StopReason.ENVIRONMENT, StopReason.LIMIT, StopReason.MANUAL)):
            return 3
        return 0 if self.attempt.state == AttemptState.PASSED else 1

    def to_json(self) -> JsonObject:
        attempt = self.attempt
        return {
            "run_id": self.run_id, "state": self.state.value, "attempt_id": attempt.attempt_id if attempt else None,
            "stop_reason": self.stop_reason, "detail": self.detail,
            "attempts": attempt.number if attempt else 0, "failed": self.failed,
            "outcome": attempt.state.value if attempt else None,
            "reason": attempt.reason.value if attempt and attempt.reason else None,
            "report": str(self.report) if self.report else None, "commit": self.commit, "ref": self.ref,
        }


def _steps(writer: StateWriter, attempt: AttemptRecord) -> list[StepRecord]:
    return [s for s in writer.model.steps.values() if s.attempt_id == attempt.attempt_id]


def _report_ref(writer: StateWriter, step: StepRecord) -> ArtifactRef:
    refs = writer.event_artifacts(step.seq)
    if len(refs) != 1 or refs[0].name != "report.md" or refs[0].sha256 != (step.summary or {}).get("report"):
        raise ConfigError("報告の参照を確認できません")
    writer.artifacts.verify_file(refs[0])
    return refs[0]


def _temporary(writer: StateWriter, steps: list[StepRecord]) -> str:
    evaluation = next((s for s in steps if s.kind == StepKind.EVALUATE), None)
    if evaluation is None:
        return "none"
    if evaluation.state not in (StepState.SUCCEEDED, StepState.FAILED):
        return "retained"
    summary = evaluation.summary or {}
    owner = summary.get("owner")
    if owner is None:
        return "retained"
    if not isinstance(owner, dict) or evaluation.intent.get("area") != f"e/{evaluation.step_id}":
        raise ConfigError("評価の置き場の記録が不正です")
    refs = writer.event_artifacts(evaluation.seq)
    if not any(r.name == "result.json" and r.sha256 == summary.get("result") for r in refs):
        raise ConfigError("評価の根拠を確認できません")
    for ref in refs:
        writer.artifacts.verify_file(ref)
    ensure_idle(writer.location.path)
    remove_temporary(writer.location.path, evaluation.step_id, owner)
    return "removed"


def _cleanup(
    writer: StateWriter, control: Control, attempt: AttemptRecord, budget: Budget | None, stop: ResourceStop | None,
) -> None:
    ensure_idle(writer.location.path)
    steps = _steps(writer, attempt)
    creation = next((s for s in steps if s.kind == StepKind.WORKTREE), None)
    if creation is None:
        return
    path = creation.intent.get("path")
    owner = (creation.summary or {}).get("owner")
    if (not isinstance(path, str) or creation.intent.get("base_commit") != control.base
            or (creation.summary and "path" in creation.summary and path != creation.summary["path"])):
        raise ConfigError("作業ツリーの記録が一致しません")
    recovered = recover_worktree(writer.location, control.evaluator, control.base, creation.step_id, path,
                                 owner if isinstance(owner, str) else None)
    if any(s.kind == StepKind.CLEANUP and s.state == StepState.SUCCEEDED for s in steps):
        if recovered is not None:
            raise ConfigError("掃除済みの作業ツリーが残っています")
        return
    intent: JsonObject = {"path": path}
    previous = next((s for s in steps if s.kind == StepKind.CLEANUP), None)
    if previous:
        intent = dict(previous.intent)
    if budget:
        if not stop:
            budget.observe()
        intent["resources"] = budget.snapshot()
    if stop:
        intent.update(cause="limit" if stop.limit else "environment", detail=str(stop), resource=stop.code)
    with record_step(writer, attempt, StepKind.CLEANUP, intent) as result:
        temporary = _temporary(writer, steps)
        if recovered is not None:
            recovered.remove()
        result.summary = {"already_absent": recovered is None, "temporary": temporary}


def _recover_step(writer: StateWriter, control: Control, attempt: AttemptRecord) -> None:
    step = writer.model.latest_step(attempt.attempt_id)
    if step is None or step.state != StepState.OPEN:
        return
    if step.kind == StepKind.COMMIT:
        reconcile(writer, control, step)
        return
    ids = Ids(step.run_id, step.task_id, step.attempt_id, step.step_id)
    writer.append(make_event(writer.model, K.STEP_ABANDONED, ids, {"detail": "再開時に作用の完了を確定できません"}))


def _finish_attempt(
    writer: StateWriter, control: Control, attempt: AttemptRecord,
    budget: Budget | None = None, stop: ResourceStop | None = None,
) -> None:
    _cleanup(writer, control, attempt, budget, stop)
    steps = _steps(writer, attempt)
    outcome = decide(steps)
    if outcome.state == AttemptState.PASSED:
        check_saved(control, writer.model.steps[writer.model.commits[attempt.attempt_id]])
    finished = next((s for s in steps if s.kind == StepKind.REPORT and s.state == StepState.SUCCEEDED), None)
    if finished is None:
        write_report(writer, attempt, steps, outcome)
    else:
        _report_ref(writer, finished)
    ids = Ids(attempt.run_id, attempt.task_id, attempt.attempt_id)
    writer.append(make_event(writer.model, K.ATTEMPT_FINISHED, ids, {
        "outcome": outcome.state.value, "reason": outcome.reason.value if outcome.reason else None,
        "detail": outcome.detail,
    }))


def _stop_reason(attempt: AttemptRecord | None) -> StopReason:
    if attempt and attempt.reason == AbortReason.ENVIRONMENT:
        return StopReason.ENVIRONMENT
    if attempt and attempt.reason == AbortReason.LIMIT:
        return StopReason.LIMIT
    return StopReason.MANUAL


def _finish_run(writer: StateWriter, control: Control, run_id: str, task: TaskRecord | None) -> RunResult:
    model = writer.model
    attempt = model.latest_attempt(task.task_id) if task else None
    report: Path | None = None
    commit: str | None = None
    ref: str | None = None
    if attempt:
        if attempt.state == AttemptState.RUNNING:
            _finish_attempt(writer, control, attempt)
            attempt = model.attempts[attempt.attempt_id]
        last = model.latest_step(attempt.attempt_id)
        if not last or last.kind != StepKind.REPORT or last.state != StepState.SUCCEEDED:
            raise ConfigError("試行の報告が未確定です")
        report = writer.artifacts.path_of(_report_ref(writer, last).sha256)
        if attempt.state == AttemptState.PASSED:
            saved = model.steps[model.commits[attempt.attempt_id]]
            check_saved(control, saved)
            commit, ref = str(saved.intent["expected_commit"]), str(saved.intent["ref"])
    failures = sum(a.state == AttemptState.FAILED for a in model.attempts.values() if a.run_id == run_id)
    if model.runs[run_id].state == RunState.RUNNING:
        if task and attempt and attempt.state == AttemptState.PASSED:
            if task.state == TaskState.IN_PROGRESS:
                writer.append(make_event(model, K.TASK_PASSED, Ids(run_id, task.task_id), {}))
            writer.append(make_event(model, K.RUN_COMPLETED, Ids(run_id), {}))
        else:
            reason = _stop_reason(attempt)
            detail = attempt.detail if attempt else "最初の試行を始める前に中断しました"
            if task and (task.state == TaskState.NEEDS_HUMAN or failures > MAX_FAILURES):
                reason = StopReason.NEEDS_HUMAN
                detail = f"同じタスクで {failures} 回不合格となり、規定の {MAX_FAILURES} 回を超えました"
                if task.state == TaskState.IN_PROGRESS:
                    writer.append(make_event(model, K.TASK_ESCALATED, Ids(run_id, task.task_id), {"detail": detail}))
            elif attempt and attempt.state == AttemptState.FAILED:
                detail = "不合格の後で中断しました。再開では次の試行を始めません"
            writer.append(make_event(model, K.RUN_STOPPED, Ids(run_id), {"reason": reason.value, "detail": detail}))
    run = model.runs[run_id]
    return RunResult(run_id, run.state, attempt, report, commit, ref, run.stop_reason, run.detail, failures)


def resume(writer: StateWriter, control: Control, run_id: str) -> RunResult:
    with monitor(writer.location.path):
        return _resume(writer, control, run_id)


def _resume(writer: StateWriter, control: Control, run_id: str) -> RunResult:
    model = writer.model
    run = model.runs.get(run_id)
    if not run:
        raise ConfigError("指定した実行がありません")
    control.check(run)
    task = task_by_key(model, run_id, TASK_KEY)
    if any(t.run_id == run_id and t != task for t in model.tasks.values()):
        raise ConfigError("この版が扱える 1 タスクの実行ではありません")
    if task and (attempt := model.latest_attempt(task.task_id)) and attempt.state == AttemptState.RUNNING:
        _recover_step(writer, control, attempt)
    return _finish_run(writer, control, run_id, task)


def _snapshot(writer: StateWriter, data: JsonObject) -> tuple[ArtifactRef, ...]:
    raw = (json.dumps(data, ensure_ascii=False, allow_nan=False) + "\n").encode()
    return (writer.artifacts.put_bytes(raw, "resources.json"),)


def run_once(
    writer: StateWriter, control: Control, worker: Worker, *,
    timeout_seconds: float | None = None, followups: tuple[Worker, ...] = (),
) -> RunResult:
    """一つの実行。再試行用の応答が尽きたら最後の Worker を使う。"""
    with monitor(writer.location.path):
        if followups and any(isinstance(w, OllamaWorker) for w in (worker, *followups)):
            raise ConfigError("Ollama とほかの Worker の試行は混在できません")
        if timeout_seconds is None:
            timeout_seconds = DEFAULT_WORKER_SECONDS if isinstance(worker, OllamaWorker) else 1.0
        validate_timeout(timeout_seconds)
        if len(followups) > MAX_FAILURES:
            raise ConfigError(f"Worker の指定は最大 {MAX_FAILURES + 1} 回です")
        return _run(writer, control, (worker, *followups), timeout_seconds)


def check_inference_settings(control: Control, directory: Path) -> None:
    """候補をまだ作らず、予定の作業ツリーの上位にある設定を調べる。"""
    parent = directory / "w"
    check_directory(parent)  # 未作成は許す。リンクやディレクトリ以外は拒む。
    env = control.repo.env
    cargo = Path(env["CARGO_HOME"]) if "CARGO_HOME" in env else Path.home() / ".cargo"
    check_ancestors(parent / "probe", cargo)


def check_inference(control: Control, directory: Path) -> None:
    """試行前に、候補を実行するのと同じ OS の条件を確認する。"""
    check_inference_settings(control, directory)
    tools = LinuxTools.discover(control.repo.env, control.evaluator.root, (*control.evaluator.protected, directory))
    check_namespace(tools)
    check_isolated_tools(tools, control.repo.blob(f"{control.base}:crates/favnir-wasm/Cargo.lock"))
    check_offline(tools, control.repo, control.base, directory)


def _run(writer: StateWriter, control: Control, workers: tuple[Worker, ...], timeout_seconds: float) -> RunResult:
    model = writer.model
    if model.running:
        raise ConfigError(f"未完の実行があります。先に dele resume {model.running} で照合してください")
    budget = control.new_budget(writer.location.path, control.evaluator.common_dir)
    worker = workers[0]
    settings = policy()
    if isinstance(worker, OllamaWorker):
        settings.update(worker=worker.name, model_id=MODEL, isolation=ISOLATION, worker_timeout_seconds=timeout_seconds)
    initial = None if isinstance(worker, OllamaWorker) else control.request()
    dependencies: DependencyTask | None = None
    rid, tid = new_id("run"), new_id("task")
    writer.append(make_event(model, K.RUN_STARTED, Ids(rid), {
        "base_commit": control.base, "roadmap": ROADMAP, "evaluator_commit": control.commit, "dele_version": __version__,
    }, _snapshot(writer, settings)))
    keys = worker.deliveries(TASK_KEY) if isinstance(worker, FakeWorker) else (TASK_KEY,)
    for key in keys:
        if not task_by_key(model, rid, key):
            writer.append(make_event(model, K.TASK_ADDED, Ids(rid, tid), {"key": key, "title": TITLE}))
    writer.append(make_event(model, K.TASK_STARTED, Ids(rid, tid), {}))
    for number in range(1, MAX_FAILURES + 2):
        worker = workers[min(number, len(workers)) - 1]
        try:
            budget.check(start=True)
            if isinstance(worker, OllamaWorker):
                try:
                    with WriterLock.for_evaluation(control.evaluator.common_dir), watch(budget):
                        control.check(model.runs[rid])
                        check_inference(control, writer.location.path)
                        if dependencies is None:
                            dependencies = control.dependencies()
                        last = model.latest_attempt(tid)
                        previous = last.reason if last and isinstance(last.reason, FailReason) else None
                        request = dependencies.request(ROADMAP, control.task_text(), previous)
                        budget.check(start=True)
                        worker.ready()
                        budget.check(start=True)
                except StateBusy as error:
                    raise ResourceStop("busy", "同じ Git でほかの推論、評価または事前確認が進行中です") from error
                except (ConfigError, GitError, OSError, UnicodeError) as error:
                    raise ResourceStop("input", "評価器と基準の入力を確認できません") from error
            elif initial is not None:
                request = initial
            else:
                raise ConfigError("実行中に Worker の種類が変わりました")
        except ResourceStop as error:
            stopped = budget.snapshot()
            stopped["resource"] = error.code
            if isinstance(worker, OllamaWorker):
                stopped["worker"] = worker.name
            writer.append(make_event(model, K.RUN_STOPPED, Ids(rid), {
                "reason": "limit" if error.limit else "environment", "detail": str(error),
            }, _snapshot(writer, stopped)))
            break
        aid = new_id("att")
        writer.append(make_event(model, K.ATTEMPT_STARTED, Ids(rid, tid, aid), {"number": number},
                                 _snapshot(writer, budget.snapshot())))
        _attempt(writer, control, worker, request, timeout_seconds, budget, aid, dependencies)
        if model.attempts[aid].state != AttemptState.FAILED:
            break
    return _finish_run(writer, control, rid, model.tasks[tid])


def _attempt(
    writer: StateWriter, control: Control, worker: Worker, request: WorkerRequest,
    timeout_seconds: float, budget: Budget, aid: str, dependencies: DependencyTask | None,
) -> None:
    model = writer.model
    attempt = model.attempts[aid]
    stop: ResourceStop | None = None
    try:
        with watch(budget), prepare_candidate(
            writer, aid, worker, request, timeout_seconds=timeout_seconds, evaluator=control.evaluator, defer_cleanup=True, task=dependencies,
        ) as prepared:
            if isinstance(prepared, PreparedCandidate) and check_candidate(writer, attempt, control, prepared):
                if any(s.task_id == attempt.task_id and s.kind == StepKind.EVALUATE
                       and s.intent.get("tree") == prepared.tree for s in model.steps.values()):
                    raise ResourceStop("stalled", "改善が停滞しました。同じタスクで評価した木は再評価しません", limit=True)
                if evaluate_candidate(writer, attempt, control, prepared):
                    save_candidate(writer, attempt, control)
    except ResourceStop as error:
        stop = error
        last = model.latest_step(aid)
        if not writer.usable or last is None or last.state == StepState.OPEN:
            raise
    except Exception:
        # 作用の失敗が確定していれば中断の報告を作る。DB や保存の成否が不明なら開いたまま止める。
        last = model.latest_step(aid)
        failure = model.steps.get(model.unsuccessful.get(aid, ""))
        if (not writer.usable or last is None or last.state == StepState.OPEN
                or last.kind == StepKind.CLEANUP and last.state != StepState.SUCCEEDED
                or failure is None or failure.state != StepState.ERROR):
            raise
    _finish_attempt(writer, control, attempt, budget, stop)
