"""評価の全体の流れ（spec §2〜§4、§7）。

順序: G8 の前のスナップショット → 環境の記録 → クリーンビルドの計測 → G1〜G6 → 再ビルドの計測 → G7 → G8 → 容量などの指標。
1 つのゲートが落ちても、残りのゲートは評価する（どこが壊れたかを全部見せるため）。

結果の ``paths`` だけは絶対パスのまま書く（手元で場所を探すため）。それ以外の文字列は、
評価器・候補・target・out・ホームのパスを ``<candidate>`` などに置き換える。
"""

import dataclasses
import json
import os
import platform as platform_module
import secrets
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from dele import __version__
from dele.errors import ConfigError
from dele.evaluator.baseline import load_baseline
from dele.evaluator.environ import find_executable
from dele.evaluator.gates import GATE_FUNCTIONS, EvalContext, EvalRequest, Session, Tools, gate_result, known_failure
from dele.evaluator.metrics import (
    count_packages,
    dir_size,
    file_size,
    free_bytes,
    measure_clean_builds,
    measure_rebuilds,
    samples_json,
    target_breakdown,
)
from dele.evaluator.model import ALL_GATES, EvalResult, GateId, GateResult, GateStatus, JsonObject, JsonValue, Verdict
from dele.evaluator.parsing import cargo_test_binaries
from dele.evaluator.process import Redactor, capture
from dele.evaluator.workspace import (
    CandidateGit,
    GitError,
    Snapshot,
    compare,
    evaluator_state,
    locate_evaluator,
    take_snapshot,
    validate_candidate,
)
from dele.paths import check_drive_letter, is_within, normalize, overlaps, resolve_path_arg

RESULT_FILE = "result.json"
DEFAULT_TIMEOUT_SECONDS = 3600.0

# G1 でビルドした fav を使うゲート
_NEEDS_G1 = frozenset({GateId.G5, GateId.G6})
_BEFORE_REBUILD = (GateId.G1, GateId.G2, GateId.G3, GateId.G4, GateId.G5, GateId.G6)
_STATUS_ORDER = {Verdict.PASS: 0, Verdict.FAIL: 1, Verdict.ERROR: 3}


@dataclass(frozen=True)
class EvalOptions:
    """CLI から受け取る、未検証の指示。"""

    candidate: str
    target_dir: str
    out: str
    gates: tuple[GateId, ...] = ()
    clean_builds: int = 0
    rebuilds: int = 0
    timeout: float = DEFAULT_TIMEOUT_SECONDS


def default_eval_context() -> EvalContext:
    """実際の環境から評価の文脈を組み立てる（評価器のチェックアウトと同梱の基準を使う）。"""
    evaluator = locate_evaluator()
    env = dict(os.environ)
    return EvalContext(
        evaluator=evaluator,
        baseline=load_baseline(evaluator.root),
        tools=resolve_tools(env, platform=sys.platform),
        env=env,
        platform=sys.platform,
        cwd=Path.cwd(),
        home=Path.home,
    )


def resolve_tools(env: dict[str, str], *, platform: str) -> Tools:
    """ツールを PATH の絶対パスの項目から探し、絶対パスにする。見つからなければ名前のまま（起動したときに誤りになる）。"""

    def resolve(name: str) -> tuple[str, ...]:
        path = find_executable(name, env, platform=platform)
        return (name,) if path is None else (str(path),)

    return Tools(cargo=resolve("cargo"), rustc=resolve("rustc"), wasm_pack=resolve("wasm-pack"), git=resolve("git"))


def prepare(options: EvalOptions, context: EvalContext) -> EvalRequest:
    """指示を検証し、``--out`` と ``--target-dir`` を作る。誤りは :class:`ConfigError`。"""
    if options.clean_builds < 0 or options.rebuilds < 0:
        raise ConfigError("--clean-builds と --rebuilds は 0 以上にしてください")
    if not options.timeout > 0:
        raise ConfigError("--timeout は 0 より大きくしてください")
    candidate_path = _path_arg(options.candidate, what="--candidate", context=context)
    target = _path_arg(options.target_dir, what="--target-dir", context=context)
    out = _path_arg(options.out, what="--out", context=context)

    candidate = validate_candidate(candidate_path, context.evaluator)
    for what, path in (("--target-dir", target), ("--out", out)):
        for protected in context.evaluator.protected:
            if overlaps(path, protected):
                raise ConfigError(f"{what} が評価器のチェックアウトと重なっています（{what}: {path}、評価器の側: {protected}）")
        if overlaps(path, candidate.root):
            raise ConfigError(f"{what} が候補と重なっています（{what}: {path}、候補: {candidate.root}）")
    if overlaps(target, out):
        raise ConfigError(f"--target-dir と --out が重なっています（{target}、{out}）")
    # Windows では名前だけのコマンドをカレントディレクトリからも探すので、候補が書ける場所から起動させない
    cwd = normalize(context.cwd, what="カレントディレクトリ")
    for what, path in (("--candidate", candidate.root), ("--target-dir", target), ("--out", out)):
        if is_within(cwd, path):
            raise ConfigError(f"カレントディレクトリが {what} の中にあります。別の場所から実行してください（{cwd}）")
        for tool in _tool_paths(context.tools):
            if is_within(tool, path):
                raise ConfigError(f"ツールが {what} の中にあります: {tool}")
    if target.exists() and not target.is_dir():
        raise ConfigError(f"--target-dir がディレクトリではありません: {target}")
    if out.exists() and (not out.is_dir() or any(out.iterdir())):
        raise ConfigError(f"--out は存在しないか空のディレクトリにしてください: {out}")
    try:
        (out / "logs").mkdir(parents=True, exist_ok=True)
        target.mkdir(parents=True, exist_ok=True)
    except OSError as error:
        raise ConfigError(f"--out か --target-dir を作れません: {error.strerror or error}") from error

    requested = tuple(dict.fromkeys(options.gates)) if options.gates else ALL_GATES
    effective = set(requested)
    if effective & _NEEDS_G1:
        effective.add(GateId.G1)
    return EvalRequest(
        candidate=candidate,
        target_root=target,
        out_dir=out,
        requested=requested,
        gates=tuple(gate for gate in ALL_GATES if gate in effective),
        clean_builds=options.clean_builds,
        rebuilds=options.rebuilds,
        timeout=options.timeout,
    )


def _tool_paths(tools: Tools) -> list[Path]:
    """絶対パスで指定したツールの実行ファイル（名前だけのものは除く）。"""
    commands = [tools.cargo, tools.rustc, tools.wasm_pack, tools.git, *(() if tools.fav is None else (tools.fav,))]
    return [normalize(Path(command[0]), what="ツール") for command in commands if command and Path(command[0]).is_absolute()]


def _path_arg(raw: str, *, what: str, context: EvalContext) -> Path:
    path = resolve_path_arg(raw, base=context.cwd, home=context.home, what=what)
    check_drive_letter(path, what=what)
    return path


def evaluate(request: EvalRequest, context: EvalContext) -> EvalResult:
    """候補を評価する。``KeyboardInterrupt`` は実行中のプロセスツリーを止めてから送出する。"""
    started_at = _now()
    run_id = datetime.now().strftime("%Y%m%dT%H%M%S") + "-" + secrets.token_hex(2)
    session = Session(request, context)
    git_env = session.child_env
    candidate_git = CandidateGit(
        git=context.tools.git, candidate=request.candidate, common_dir=context.evaluator.common_dir, env=git_env
    )

    candidate_info: JsonObject = {"commit": None, "changes_before": None}
    try:
        candidate_info["commit"] = candidate_git.head()
    except GitError as error:
        candidate_info["error"] = str(error)

    # 前のスナップショットは、ほかの何よりも先に取る（ツールのバージョンの取得でも、候補の設定が効き得るため）
    before: Snapshot | None = None
    before_error: str | None = None
    if GateId.G8 in request.gates:
        try:
            before = take_snapshot(candidate_git)
            candidate_info["changes_before"] = len(before.entries)
        except (GitError, OSError) as error:
            before_error = str(error)

    evaluator_info = _evaluator_info(context, git_env)
    environment = _environment(session)
    target_bytes_start = dir_size(session.target_fav)
    metrics: JsonObject = {
        "clean_build_seconds": None,
        "clean_build_target_bytes": None,
        "rebuild_seconds": None,
        "test_seconds": None,
        "target_bytes": None,
        "target_breakdown": None,
        "wasm_target_bytes": None,
        "crates": None,
        "fav_exe_bytes": None,
        "test_binary_bytes": None,
        # target を使い回すと前の候補の生成物が積み重なる。target_bytes を比べてよいのは target_fresh のときだけ
        "target_bytes_start": target_bytes_start,
        "target_fresh": not target_bytes_start,
        "free_bytes_start": free_bytes(request.target_root),
        "free_bytes_end": None,
    }

    if request.clean_builds > 0:
        clean_seconds, clean_sizes = measure_clean_builds(session, request.clean_builds, run_id=run_id)
        metrics["clean_build_seconds"] = clean_seconds
        metrics["clean_build_target_bytes"] = clean_sizes

    results: dict[GateId, GateResult] = {}
    for gate in _BEFORE_REBUILD:
        if gate in request.gates:
            results[gate] = _run_gate(gate, session, results)
    if request.rebuilds > 0:
        g1 = results.get(GateId.G1)
        if g1 is not None and g1.status is GateStatus.PASS:
            metrics["rebuild_seconds"] = measure_rebuilds(session, request.rebuilds)
        else:
            metrics["rebuild_seconds"] = samples_json([], ["G1 が合格していないので測りません"])
    if GateId.G7 in request.gates:
        results[GateId.G7] = _run_gate(GateId.G7, session, results)
    if GateId.G8 in request.gates:
        results[GateId.G8] = _hygiene_gate(session, candidate_git, before, before_error)

    metrics["test_seconds"] = _test_seconds(results.get(GateId.G3))
    metrics["test_binary_bytes"] = _test_binary_bytes(session, results.get(GateId.G3))
    metrics["target_bytes"] = dir_size(session.target_fav)
    metrics["target_breakdown"] = target_breakdown(session.target_fav)
    metrics["wasm_target_bytes"] = dir_size(session.target_wasm)
    metrics["crates"] = count_packages(session.fav_dir / "Cargo.lock")
    metrics["fav_exe_bytes"] = file_size(session.fav_exe)
    metrics["free_bytes_end"] = free_bytes(request.target_root)

    redact = session.redact
    return EvalResult(
        dele_version=__version__,
        run_id=run_id,
        started_at=started_at,
        finished_at=_now(),
        requested_gates=request.requested,
        paths={
            "evaluator": str(context.evaluator.root),
            "candidate": str(request.candidate.root),
            "target": str(request.target_root),
            "out": str(request.out_dir),
        },
        evaluator=_redact_object(evaluator_info, redact),
        candidate=_redact_object(candidate_info, redact),
        environment=_redact_object(environment, redact),
        gates=tuple(_redact_gate(results[gate], redact) for gate in ALL_GATES if gate in results),
        metrics=_redact_object(metrics, redact),
    )


def _redact_json(value: JsonValue, redact: Redactor) -> JsonValue:
    if isinstance(value, str):
        return redact(value)
    if isinstance(value, list):
        return [_redact_json(item, redact) for item in value]
    if isinstance(value, dict):
        return _redact_object(value, redact)
    return value


def _redact_object(value: JsonObject, redact: Redactor) -> JsonObject:
    return {redact(key): _redact_json(item, redact) for key, item in value.items()}


def _redact_gate(gate: GateResult, redact: Redactor) -> GateResult:
    # ステップの argv と cwd は run_step で伏せてある。error（OS の文言）にもパスが入り得る
    steps = tuple(dataclasses.replace(step, error=None if step.error is None else redact(step.error)) for step in gate.steps)
    return dataclasses.replace(
        gate,
        reason=None if gate.reason is None else redact(gate.reason),
        steps=steps,
        details=_redact_object(gate.details, redact),
    )


def _run_gate(gate: GateId, session: Session, done: dict[GateId, GateResult]) -> GateResult:
    known = known_failure(gate, session.context.baseline)
    if known is not None:
        return known
    if gate in _NEEDS_G1:
        g1 = done.get(GateId.G1)
        if g1 is None or g1.status is not GateStatus.PASS:
            return gate_result(gate, GateStatus.SKIPPED, (), reason="G1 が合格していないので実行しません")
    try:
        return GATE_FUNCTIONS[gate](session)
    except Exception as error:  # 評価器の不具合でも、残りのゲートの評価と結果の記録は続ける
        return gate_result(gate, GateStatus.ERROR, (), reason=f"評価器の例外: {type(error).__name__}: {error}")


def _hygiene_gate(session: Session, git: CandidateGit, before: Snapshot | None, before_error: str | None) -> GateResult:
    gate = GateId.G8
    covered: list[JsonValue] = [other.value for other in session.request.gates if other is not GateId.G8]
    if before is None:
        return gate_result(gate, GateStatus.ERROR, (), reason=f"評価の前の作業ツリーを読めません: {before_error}", details={"covered": covered})
    try:
        after = take_snapshot(git)
    except (GitError, OSError) as error:
        return gate_result(gate, GateStatus.ERROR, (), reason=f"評価の後の作業ツリーを読めません: {error}", details={"covered": covered})
    baseline = session.context.baseline
    report = compare(before, after, generated=baseline.g8_generated, known_issues=baseline.g8_known_issues)
    changes: list[JsonValue] = [
        {"path": _printable(change.path), "kind": change.kind.value, "before": change.before, "after": change.after}
        for change in report.changes
    ]
    details: JsonObject = {
        "covered": covered,
        "changes": changes,
        "unexpected": len(report.unexpected),
        "dot_git_changed": report.dot_git_changed,
        "git_meta_changed": list(report.git_meta_changed),
    }
    if report.dot_git_changed:
        return gate_result(gate, GateStatus.FAIL, (), reason="候補の .git ファイルが評価中に書き換えられました", details=details)
    if report.git_meta_changed:
        names = "、".join(report.git_meta_changed[:5])
        return gate_result(gate, GateStatus.FAIL, (), reason=f"git のメタデータが評価中に書き換えられました: {names}", details=details)
    if report.unexpected:
        paths = "、".join(_printable(change.path) for change in report.unexpected[:5])
        return gate_result(
            gate, GateStatus.FAIL, (), reason=f"想定外の変更が {len(report.unexpected)} 件あります: {paths}", details=details
        )
    return gate_result(gate, GateStatus.PASS, (), details=details)


def _test_seconds(g3: GateResult | None) -> JsonValue:
    if g3 is None:
        return None
    run = next((step for step in g3.steps if step.name == "G3-test"), None)
    if run is None or run.error is not None or run.timed_out:
        return None
    return round(run.seconds, 1)


def _test_binary_bytes(session: Session, g3: GateResult | None) -> JsonValue:
    """G3 で実行したテストのバイナリの大きさの合計（``<target>/fav/debug/deps/`` の下にあるもの）。"""
    if g3 is None:
        return None
    run = next((step for step in g3.steps if step.name == "G3-test"), None)
    if run is None or run.error is not None:
        return None
    binaries = cargo_test_binaries(session.log(run))
    deps = session.target_fav / "debug" / "deps"
    sizes = [file_size(deps / name) for name in dict.fromkeys(binaries.files)]
    known = [size for size in sizes if size is not None]
    if not known:
        return None
    return {"total": sum(known), "files": len(known), "missing": len(sizes) - len(known)}


def _evaluator_info(context: EvalContext, env: dict[str, str]) -> JsonObject:
    baseline = context.baseline
    info: JsonObject = {
        "commit": None,
        "dirty": None,
        "baseline": baseline.name,
        "baseline_commit": baseline.commit,
        "baseline_test_names": len(baseline.test_names),
    }
    try:
        watched = ("loop", baseline.test_names_path.relative_to(context.evaluator.root).as_posix())
        commit, dirty = evaluator_state(context.evaluator, watched=watched, git=context.tools.git, env=env)
    except (GitError, ValueError) as error:
        info["error"] = str(error)
        return info
    info["commit"] = commit
    info["dirty"] = [_printable(path) for path in dirty]
    return info


def _environment(session: Session) -> JsonObject:
    context = session.context
    tools = context.tools
    env = session.child_env
    # 子プロセスに渡したもののうち、ビルドに効くもの。値にはトークンが入り得るので、名前だけを残す
    build_env_vars: list[JsonValue] = [name for name in sorted(env) if name.upper().startswith(("CARGO_", "RUST"))]
    return {
        "os": platform_module.platform(),
        "python": platform_module.python_version(),
        "cpu_count": os.cpu_count(),
        # 候補の rust-toolchain があれば効くので、候補の fav/ で実行する
        "rustc": capture([*tools.rustc, "-V"], cwd=session.fav_dir, env=env),
        "cargo": capture([*tools.cargo, "-V"], cwd=session.fav_dir, env=env),
        "wasm_pack": capture([*tools.wasm_pack, "--version"], cwd=session.candidate_root, env=env),
        "git": capture([*tools.git, "--version"], cwd=session.candidate_root, env=env),
        "tools": {
            "cargo": tools.cargo[0],
            "rustc": tools.rustc[0],
            "wasm_pack": tools.wasm_pack[0],
            "git": tools.git[0],
        },
        "build_env_vars": build_env_vars,
        # 子プロセスに渡さなかった環境変数（名前だけ）
        "removed_env_vars": list[JsonValue](session.removed_env),
    }


def write_result(result: EvalResult, out_dir: Path) -> Path:
    """``result.json`` を書く（UTF-8、改行は ``\\n``）。"""
    path = out_dir / RESULT_FILE
    path.write_text(json.dumps(result.to_json(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    return path


def exit_code_of(result: EvalResult) -> int:
    """判定から終了コードを決める（0 = pass、1 = fail、3 = error）。"""
    return _STATUS_ORDER[result.verdict]


def format_summary(result: EvalResult, result_path: Path) -> str:
    """人向けの要約（1 ゲート 1 行、判定、result.json の場所）。"""
    lines: list[str] = []
    for gate in result.gates:
        seconds = f"{gate.seconds:8.1f} 秒" if gate.steps else " " * 10
        note = _gate_note(gate)
        lines.append(f"{gate.id.value}  {gate.status.value:<13} {seconds}  {note}".rstrip())
    evaluated = [gate.id.value for gate in result.gates]
    scope = "G1〜G8 をすべて評価" if result.complete else f"評価したゲート: {', '.join(evaluated)}（complete ではありません）"
    if result.unverified:
        scope += f"。未検証: {', '.join(gate.value for gate in result.unverified)}（既知の失敗）"
    lines.append(f"判定: {result.verdict.value}（{scope}）")
    lines.append(f"結果: {result_path}")
    return "\n".join(lines)


def _gate_note(gate: GateResult) -> str:
    if gate.id is GateId.G3 and "listed" in gate.details:
        details = gate.details
        note = f"テスト名 {details['listed']} 件（不足 {details['missing']}、追加 {details['added']}）"
        return note if gate.reason is None else f"{gate.reason}。{note}"
    return gate.reason or ""


def _now() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def _printable(path: str) -> str:
    """``surrogateescape`` で保ったバイトを、JSON に書ける形（``\\xNN``）にする。"""
    return path.encode("utf-8", errors="surrogateescape").decode("utf-8", errors="backslashreplace")


def requested_from(values: Sequence[str] | None) -> tuple[GateId, ...]:
    """CLI の ``--gate`` の値を :class:`GateId` にする（argparse が選択肢を検査済み）。"""
    return tuple(GateId(value) for value in values or ())
