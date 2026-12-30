"""評価の終了コード、今回の対象と判定を突き合わせ、根拠を保存する。"""

import json
import re
import secrets
from dataclasses import dataclass
from pathlib import Path
from typing import cast

from dele import __version__
from dele.controller.task import Control, WATCHED_TESTS
from dele.evaluator.gates import required_steps
from dele.evaluator.model import (
    ALL_GATES, SCHEMA, GateId, GateResult, GateStatus, JsonObject, JsonValue, Verdict, is_complete, verdict_of,
)
from dele.evaluator.run import STOP_FILE
from dele.resources.isolation import ISOLATION
from dele.resources.readiness import MIN_GPU_MIB
from dele.state.artifacts import ArtifactStore
from dele.state.location import check_directory, check_file
from dele.state.model import ArtifactRef, StepState


class ResultError(ValueError):
    """この試行に使える結果を確認できない。"""


@dataclass(frozen=True, slots=True)
class Evaluation:
    candidate: Path
    area: Path
    receipt: str
    isolated: bool = False

    @property
    def target(self) -> Path:
        return self.area / "target"

    @property
    def out(self) -> Path:
        return self.area / "out"


@dataclass(frozen=True, slots=True)
class Evidence:
    status: StepState
    summary: JsonObject
    artifacts: tuple[ArtifactRef, ...]


def _object(value: JsonValue) -> JsonObject:
    if not isinstance(value, dict):
        raise ResultError("結果のオブジェクトが不正です")
    return value


def _array(value: JsonValue) -> list[JsonValue]:
    if not isinstance(value, list):
        raise ResultError("結果の配列が不正です")
    return value


def _unique(pairs: list[tuple[str, JsonValue]]) -> JsonObject:
    data = dict(pairs)
    if len(data) != len(pairs):
        raise ResultError("結果のキーが重複しています")
    return data


def _check_origin(report: JsonObject, control: Control, job: Evaluation) -> None:
    receipt = report.get("receipt")
    if not isinstance(receipt, str) or not receipt.isascii() or not secrets.compare_digest(receipt, job.receipt):
        raise ResultError("照合用の値が一致しません")
    paths = {"candidate": str(job.candidate), "evaluator": str(control.evaluator.root),
             "target": str(job.target), "out": str(job.out)}
    evaluator = _object(report.get("evaluator"))
    if (report.get("schema") != SCHEMA or report.get("dele_version") != __version__ or report.get("paths") != paths
            or evaluator.get("commit") != control.commit or evaluator.get("dirty") != []
            or evaluator.get("baseline_commit") != control.base
            or _object(report.get("candidate")).get("commit") != control.base):
        raise ResultError("評価の版・対象・評価器が一致しません")


def _check_pass(gates: list[GateResult]) -> None:
    # 合格のときは、テストの失敗や作業ツリーの変更を示す内訳と矛盾していないことも確認する。
    details = {gate.id: gate.details for gate in gates}
    g3 = details[GateId.G3]
    binaries = g3.get("binaries")
    if (type(binaries) is not int or binaries < 1 or type(g3.get("result_lines")) is not int
            or g3["result_lines"] != binaries or g3.get("failed_names") != [] or g3.get("unignored_bootstrap") != []
            or any(type(g3.get(k)) is not int or g3[k] != 0 for k in ("failed", "missing", "newly_ignored"))):
        raise ResultError("G3 の合格とテストの内訳が一致しません")
    g8 = details[GateId.G8]
    if (g8.get("covered") != [gate.value for gate in ALL_GATES if gate != GateId.G8]
            or type(g8.get("unexpected")) is not int or g8["unexpected"] != 0
            or g8.get("dot_git_changed") is not False or g8.get("git_meta_changed") != []):
        raise ResultError("G8 の合格と作業ツリー・Git の内訳が一致しません")


def _check_gates(report: JsonObject, exit_code: int) -> tuple[Verdict, list[GateResult], set[str]]:
    rows = _array(report.get("gates"))
    if (report.get("requested_gates") != list(ALL_GATES) or len(rows) != len(ALL_GATES)
            or report.get("unverified_gates") != ["G4"]):
        raise ResultError("必須ゲートまたは未検証の一覧が一致しません")
    gates: list[GateResult] = []
    logs: set[str] = set()
    for expected, raw in zip(ALL_GATES, rows, strict=True):
        row = _object(raw)
        value = row.get("status")
        if row.get("id") != expected or not isinstance(value, str) or value not in GateStatus:
            raise ResultError("ゲートの順番または状態が不正です")
        status = GateStatus(value)
        steps = _array(row.get("steps"))
        if ((status == GateStatus.KNOWN_FAILURE) != (expected == GateId.G4)
                or (expected in (GateId.G4, GateId.G8) and steps)
                or (status == GateStatus.PASS and expected != GateId.G8 and not steps)):
            raise ResultError("ゲートの実行有無が一致しません")
        names: list[str] = []
        for step in steps:
            item = _object(step)
            log, name = item.get("log"), item.get("name")
            if (not isinstance(log, str) or not isinstance(name, str) or log in logs
                    or not re.fullmatch(r"logs/[0-9]+-" + re.escape(name) + r"\.log", log)
                    or not re.fullmatch(expected.value + r"-[a-zA-Z0-9_.-]+", name)):
                raise ResultError("ゲートのログ名が不正です")
            if status == GateStatus.PASS:
                allowed = (0, 1) if name == "G5-check-compiler-default" else (0,)
                code = item.get("exit_code")
                if (type(code) is not int or code not in allowed or item.get("timed_out") is not False
                        or item.get("error") is not None):
                    raise ResultError("合格したゲートに失敗したコマンドがあります")
            names.append(name)
            logs.add(log)
        if status == GateStatus.PASS and tuple(names) != required_steps(expected):
            raise ResultError("合格したゲートのコマンドが揃っていません")
        reason = row.get("reason")
        gates.append(GateResult(expected, status, 0, reason if isinstance(reason, str) else None,
                                (), _object(row.get("details"))))
    verdict = verdict_of(gates)
    code = {Verdict.PASS: 0, Verdict.FAIL: 1, Verdict.ERROR: 3}[verdict]
    if report.get("verdict") != verdict or exit_code != code or report.get("complete") is not is_complete(gates):
        raise ResultError("ゲートの状態・終了コード・判定が一致しません")
    if verdict == Verdict.PASS:
        _check_pass(gates)
    return verdict, gates, logs


def _check_isolation(report: JsonObject, gates: list[GateResult], logs: set[str]) -> None:
    """分離済みの全呼び出しを順番まで照合する。ログ内の自己申告は使わない。"""
    env = _object(report.get("environment"))
    checks = _object(env.get("readiness"))
    proof = _object(env.get("isolation"))
    names = ["git", "cargo", "rustc", "cargo", "openssl", "wasm-pack", "wasm-opt", "wasm-bindgen"]
    free = checks.get("gpu_free_mib")
    if (checks.get("isolation") != ISOLATION or checks.get("io_uring") != "available"
            or checks.get("gpu") != "idle" or type(free) is not int or free < MIN_GPU_MIB
            or checks.get("offline") != "resolved"
            or checks.get("checked_tools") != names or proof.get("mode") != ISOLATION):
        raise ResultError("分離内の実行条件を確認できません")
    expected = [f"probe/{name}" for name in [*names, "rustc", "cargo", "wasm-pack", "git"]]
    entries: list[str] = []
    for gate, raw in zip(gates, _array(report.get("gates")), strict=True):
        if gate.id == GateId.G7 and gates[0].status == GateStatus.PASS:
            for i in range(1, 4):
                metric = f"logs/{len(entries) + 1:02d}-metric-rebuild-{i}.log"
                entries.append(metric)
                logs.add(metric)
        for item in _array(_object(raw).get("steps")):
            step = _object(item)
            name = f"logs/{len(entries) + 1:02d}-{step.get('name')}.log"
            if name != step.get("log"):
                raise ResultError("分離内で実行した順番とログが一致しません")
            entries.append(name)
    if proof.get("commands") != [*expected, *entries]:
        raise ResultError("分離済みのコマンドと評価の記録が一致しません")


def _summary(report: JsonObject, gates: list[GateResult], verdict: Verdict) -> JsonObject:
    metrics = _object(report.get("metrics"))
    g3 = next(g for g in gates if g.id == GateId.G3)
    failed = [name for name in _array(g3.details.get("failed_names", [])) if isinstance(name, str)]
    monitored = [name for name in WATCHED_TESTS if name in failed]
    # 壊れた一覧にも名前が出ることがある。判定を止めた箇所で記録した原因を使う。
    candidate_error = g3.status == GateStatus.ERROR and g3.details.get("stop_cause") == "unignored_bootstrap"
    summary: JsonObject = {
        "verdict": verdict.value, "unverified_gates": ["G4"],
        "gates": {g.id.value: g.status.value for g in gates},
        "candidate_error": candidate_error,
        "reasons": {g.id.value: g.reason[:300] for g in gates if g.reason and g.status in (GateStatus.FAIL, GateStatus.ERROR)},
        "failed_names": [name[:200] for name in failed[:20]], "watched_failures": list[JsonValue](monitored),
        "crates": metrics.get("crates"), "test_seconds": metrics.get("test_seconds"),
        "target_bytes": metrics.get("target_bytes"), "fav_exe_bytes": metrics.get("fav_exe_bytes"),
        "target_fresh": metrics.get("target_fresh"), "tests": g3.details.get("listed"),
        "passed": g3.details.get("passed"), "failed": g3.details.get("failed"), "ignored": g3.details.get("ignored"),
    }
    for name in ("clean_build_seconds", "rebuild_seconds"):
        samples = metrics.get(name)
        summary[name] = samples.get("median") if isinstance(samples, dict) else None
    return summary


def _save_logs(store: ArtifactStore, out: Path, required: set[str]) -> list[ArtifactRef]:
    logs = out / "logs"
    if not check_directory(logs):
        raise ResultError("ログのディレクトリがありません")
    refs: list[ArtifactRef] = []
    for path in sorted(logs.iterdir()):
        if not re.fullmatch(r"[0-9]+-[0-9A-Za-z_.-]+\.log", path.name) or check_file(path) is None:
            raise ResultError("ログが通常のファイルではありません")
        name = "logs/" + path.name
        refs.append(store.put_file(path, name))
        required.discard(name)
    if required:
        raise ResultError("ゲートのログが欠けています")
    return refs


def _resource_stop(job: Evaluation, store: ArtifactStore) -> Evidence | None:
    path = job.out / STOP_FILE
    info = check_file(path)
    if info is None:
        return None
    if info.st_size > 4096:
        raise ResultError("中断理由が大きすぎます")
    data = path.read_bytes()
    report = _object(cast(JsonValue, json.loads(data.decode("utf-8"), object_pairs_hook=_unique)))
    reason, detail, code = report.get("cause"), report.get("detail"), report.get("code")
    if (report.get("schema") != "dele.eval.stop/1" or report.get("receipt") != job.receipt
            or reason not in ("limit", "environment") or not isinstance(code, str)
            or not re.fullmatch("[a-z_]{1,32}", code) or not isinstance(detail, str)
            or not detail.isprintable() or len(detail) > 500):
        raise ResultError("評価器の中断理由を照合できません")
    summary: JsonObject = {"verdict": "error", "cause": reason, "resource": code, "detail": detail}
    if "completed_gates" in report:
        gates = _object(report["completed_gates"])
        watched = _array(report.get("watched_failures"))
        if (any(key not in ALL_GATES or not isinstance(value, str) or value not in GateStatus for key, value in gates.items())
                or any(name not in WATCHED_TESTS for name in watched)):
            raise ResultError("中断前のゲートの記録が不正です")
        summary.update(gates=gates, watched_failures=watched)
    return Evidence(StepState.ERROR, summary, (store.put_bytes(data, STOP_FILE),))


def check_result_sections(report: JsonObject, exit_code: int, *, isolated: bool) -> tuple[Verdict, JsonObject, set[str]]:
    """評価時と保存済みの記録の確認で、同じゲートと分離の照合を行う。"""
    verdict, gates, logs = _check_gates(report, exit_code)
    summary = _summary(report, gates, verdict)
    if isolated:
        _check_isolation(report, gates, logs)
        summary["isolation"] = ISOLATION
    return verdict, summary, logs


def read_evidence(control: Control, job: Evaluation, exit_code: int, store: ArtifactStore) -> Evidence:
    if not all(check_directory(path) for path in (job.area.parent, job.area, job.out)):
        raise ResultError("評価の出力先がありません")
    path = job.out / "result.json"
    info = check_file(path)
    if info is None and exit_code == 3:
        if stopped := _resource_stop(job, store):
            return stopped
    if not info or info.st_size > 8 * 1024**2:
        raise ResultError("結果が無いか大きすぎます")
    data = path.read_bytes()
    report = _object(cast(JsonValue, json.loads(data.decode("utf-8"), object_pairs_hook=_unique)))
    _check_origin(report, control, job)
    verdict, summary, logs = check_result_sections(report, exit_code, isolated=job.isolated)
    result = store.put_bytes(data, "result.json")
    refs = [result, *_save_logs(store, job.out, logs)]
    for name in ("test-names.txt", "ignored-test-names.txt", "g3-missing.txt", "g3-added.txt",
                 "g3-newly-ignored.txt", "fav-test-names.json", "g6-missing.txt"):
        source = job.out / name
        if check_file(source) is not None:
            refs.append(store.put_file(source, name))
        elif verdict == Verdict.PASS and name in ("test-names.txt", "ignored-test-names.txt", "fav-test-names.json"):
            raise ResultError("合格したテストの一覧が欠けています")
    summary["result"] = result.sha256
    status = {Verdict.PASS: StepState.SUCCEEDED, Verdict.FAIL: StepState.FAILED, Verdict.ERROR: StepState.ERROR}[verdict]
    return Evidence(status, summary, tuple(refs))
