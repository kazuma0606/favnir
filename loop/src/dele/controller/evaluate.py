"""適用後の木の事前検査と、一回限りの評価。"""

import json
import os
import secrets
import sys
from pathlib import Path

from dele.resources.budget import RUN_SECONDS
from dele.resources.process import command, evaluation_resources, watch
from dele.controller.area import create_area
from dele.controller.result import Evaluation, ResultError, read_evidence
from dele.controller.task import Control
from dele.errors import ConfigError
from dele.evaluator.model import JsonObject
from dele.precheck.run import PrecheckContext, PrecheckOptions, prepare_precheck, run_precheck
from dele.state.location import check_directory
from dele.state.lock import WriterLock
from dele.state.machine import AttemptRecord
from dele.state.model import StepKind, StepState, new_id, precheck_summary
from dele.state.steps import record_step
from dele.state.store import StateWriter
from dele.worker import PreparedCandidate


def check_candidate(
    writer: StateWriter, attempt: AttemptRecord, control: Control, prepared: PreparedCandidate,
) -> bool:
    intent: JsonObject = {"base_commit": control.base, "tree": prepared.tree}
    with record_step(writer, attempt, StepKind.PRECHECK, intent) as step:
        control.check(writer.model.runs[attempt.run_id])
        context = PrecheckContext(
            control.evaluator, control.repo.git, control.repo.env, control.evaluator.root, Path.home,
            os.process_cpu_count() or os.cpu_count() or 1,
        )
        options = PrecheckOptions(str(prepared.candidate.root), control.base)
        result = run_precheck(prepare_precheck(options, context), context)
        if result.base != control.base or result.candidate_head != control.base:
            raise ConfigError("事前検査の基準と候補の HEAD が一致しません")
        report = result.to_json()
        data = (json.dumps(report, ensure_ascii=False, indent=2) + "\n").encode()
        step.artifacts = (writer.artifacts.put_bytes(data, "precheck.json"),)
        step.status, step.summary = precheck_summary(report)
    return step.status == StepState.SUCCEEDED


def _directory(path: Path) -> Path:
    if not check_directory(path):
        path.mkdir(mode=0o700, exist_ok=True)
        if not check_directory(path):
            raise ConfigError("評価用のディレクトリを作成できません")
    return path


def invoke(control: Control, job: Evaluation) -> tuple[int, bytes]:
    # -I でカレントディレクトリ、利用者の site、PYTHONPATH からの読み込みを避ける。
    tmp = str(job.area / "tmp")
    env = {**control.repo.env, "TMP": tmp, "TEMP": tmp, "TMPDIR": tmp}
    args = [sys.executable, "-I", "-B", "-m", "dele", "eval", "--receipt-stdin",
            "--candidate", str(job.candidate), "--target-dir", str(job.target), "--out", str(job.out),
            "--rebuilds", "3", "--timeout", str(control.eval_timeout_seconds)]
    result = command(
        args, cwd=control.evaluator.root, env=env, data=job.receipt.encode("ascii"),
        merge=True, timeout=RUN_SECONDS,
    )
    return result.returncode, result.stdout


def evaluate_candidate(
    writer: StateWriter, attempt: AttemptRecord, control: Control, prepared: PreparedCandidate,
) -> bool:
    run = writer.model.runs[attempt.run_id]
    step_id = new_id("step")
    intent: JsonObject = {"evaluator_commit": control.commit, "base_commit": control.base,
                          "tree": prepared.tree, "area": f"e/{step_id}",
                          "timeout_seconds": control.eval_timeout_seconds}
    if (resources := evaluation_resources()) is not None:
        intent["resources"] = resources
    with record_step(writer, attempt, StepKind.EVALUATE, intent, step_id=step_id) as step:
        with WriterLock(_directory(control.evaluator.common_dir / "dele-eval")):
            control.check(run)
            area, owner = create_area(writer.location.path, step_id)
            job = Evaluation(prepared.candidate.root, area, secrets.token_hex(32))
            prepared.verify()
            code, output = invoke(control, job)
            # 終了した評価は最後まで照合する。予算は Git に保存する前に再確認する。
            with watch(None):
                control.check(run)
            diagnostic = writer.artifacts.put_bytes(output, "evaluator.log")
            try:
                evidence = read_evidence(control, job, code, writer.artifacts)
            except (ValueError, ConfigError, OSError) as error:
                # 信用できない結果本文を判定には使わず、復旧の手がかりになる子の出力を残す。
                detail = str(error) if isinstance(error, ResultError) else type(error).__name__
                step.artifacts = (diagnostic,)
                step.status = StepState.ERROR
                step.summary = {"verdict": "error", "exit_code": code, "detail": detail}
            else:
                step.artifacts = (*evidence.artifacts, diagnostic)
                step.status = evidence.status
                step.summary = {**evidence.summary, "exit_code": code, "tree": prepared.tree, "owner": owner}
    return step.status == StepState.SUCCEEDED
