"""評価の全体の流れ（spec §2〜§4、§7）。

順序: G8 の前のスナップショット → 環境の記録 → クリーンビルドの計測 → G1〜G6 → 再ビルドの計測 → G7 → G8 → 容量などの指標。
1 つのゲートが落ちても、残りのゲートは評価する（どこが壊れたかを全部見せるため）。
ゲートの中（G8 の比較を含む）の評価器の例外はそのゲートの ``error`` に、指標の計測の中の例外はその指標の ``null`` と
``metrics.errors`` にして、ほかの結果を失わない（v0.2.1 の spec 直すこと 11）。

結果の ``paths`` だけは絶対パスのまま書く（手元で場所を探すため）。それ以外の文字列は、
評価器・候補・target・out・ホームのパスを ``<candidate>`` などに置き換える。
"""

import contextlib
import dataclasses
import json
import math
import os
import platform as platform_module
import secrets
import sys
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from dele import __version__
from dele.errors import ConfigError
from dele.evaluator.baseline import WATCHED_TESTS, load_baseline
from dele.evaluator.environ import find_executable, restricted_env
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
from dele.evaluator.progress import GateProgress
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
from dele.paths import HomeGetter, check_drive_letter, is_within, normalize, overlaps, resolve_path_arg
from dele.resources.budget import ResourceStop
from dele.resources.isolation import ISOLATION
from dele.resources.windows import check_binaries

RESULT_FILE = "result.json"
STOP_FILE = "resource-stop.json"
_PARTIAL_SUFFIX = ".tmp"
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
    env = restricted_env(os.environ, (evaluator.root,))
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
    if not math.isfinite(options.timeout) or options.timeout <= 0:
        raise ConfigError("--timeout は 0 より大きい有限の数にしてください")
    candidate_path = path_arg(options.candidate, what="--candidate", cwd=context.cwd, home=context.home)
    target = path_arg(options.target_dir, what="--target-dir", cwd=context.cwd, home=context.home)
    out = path_arg(options.out, what="--out", cwd=context.cwd, home=context.home)

    candidate = validate_candidate(candidate_path, context.evaluator)
    for what, path in (("--target-dir", target), ("--out", out)):
        for protected in context.evaluator.protected:
            if overlaps(path, protected):
                raise ConfigError(f"{what} が評価器のチェックアウトと重なっています（{what}: {path}、評価器の側: {protected}）")
        if overlaps(path, candidate.root):
            raise ConfigError(f"{what} が候補と重なっています（{what}: {path}、候補: {candidate.root}）")
    if overlaps(target, out):
        raise ConfigError(f"--target-dir と --out が重なっています（{target}、{out}）")
    check_launch_location(
        context.cwd,
        tool_paths(_tool_commands(context.tools)),
        (("--candidate", candidate.root), ("--target-dir", target), ("--out", out)),
    )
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


def _tool_commands(tools: Tools) -> list[tuple[str, ...]]:
    return [tools.cargo, tools.rustc, tools.wasm_pack, tools.git, *(() if tools.fav is None else (tools.fav,))]


def tool_paths(commands: Iterable[Sequence[str]]) -> list[Path]:
    """絶対パスで指定したツールの実行ファイル（名前だけのものは除く）。事前検査と共有する。"""
    return [normalize(Path(command[0]), what="ツール") for command in commands if command and Path(command[0]).is_absolute()]


def check_launch_location(cwd: Path, tools: Sequence[Path], areas: Sequence[tuple[str, Path]]) -> None:
    """カレントディレクトリとツールが、候補などの場所（``areas`` の（引数の名前, パス））の中に無いことを確かめる。事前検査と共有する。

    Windows では名前だけのコマンドをカレントディレクトリからも探すので、候補が書ける場所から起動させない。
    """
    normalized = normalize(cwd, what="カレントディレクトリ")
    for what, path in areas:
        if is_within(normalized, path):
            raise ConfigError(f"カレントディレクトリが {what} の中にあります。別の場所から実行してください（{normalized}）")
        for tool in tools:
            if is_within(tool, path):
                raise ConfigError(f"ツールが {what} の中にあります: {tool}")


def path_arg(raw: str, *, what: str, cwd: Path, home: HomeGetter) -> Path:
    """利用者が指定したパスを、カレントディレクトリ基準の正規化した絶対パスにする。事前検査と共有する。"""
    path = resolve_path_arg(raw, base=cwd, home=home, what=what)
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

    # 前のスナップショットは、ほかの何よりも先に取る（ツールのバージョンの取得でも、候補の設定が効き得るため）
    before: Snapshot | None = None
    before_error: str | None = None
    if GateId.G8 in request.gates:
        try:
            before = take_snapshot(candidate_git)
            candidate_info["changes_before"] = len(before.entries)
        except ResourceStop:
            raise
        except Exception as error:  # G8 の比較の中の例外と同じく、G8 の error にしてほかのゲートは評価する
            before_error = str(error) if isinstance(error, (GitError, OSError)) else f"評価器の例外: {type(error).__name__}: {error}"

    try:
        candidate_info["commit"] = candidate_git.head()
    except GitError as error:
        candidate_info["error"] = str(error)

    evaluator_info = _evaluator_info(context, git_env)
    environment = _environment(session)
    metric_errors: list[JsonValue] = []
    errors_before = len(metric_errors)
    target_bytes_start = _guarded("target_bytes_start", lambda: dir_size(session.target_fav), metric_errors)
    # 開始時の容量を測れなかったときは、target が新しいかどうかも分からない（dir_size は target が無ければ None を返すので、誤りの有無で分ける）
    target_fresh: JsonValue = None if len(metric_errors) > errors_before else not target_bytes_start
    free_bytes_start = _guarded("free_bytes_start", lambda: free_bytes(request.target_root), metric_errors)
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
        "target_fresh": target_fresh,
        "free_bytes_start": free_bytes_start,
        "free_bytes_end": None,
        # 指標の計測の中の例外（「<指標の名前>: <型>: <文言>」）。指標は判定に影響させない
        "errors": metric_errors,
    }

    def measure(name: str, compute: Callable[[], JsonValue]) -> None:
        metrics[name] = _guarded(name, compute, metric_errors)

    if request.clean_builds > 0:
        clean = _guarded(
            "clean_build_seconds, clean_build_target_bytes",
            lambda: measure_clean_builds(session, request.clean_builds, run_id=run_id),
            metric_errors,
        )
        if clean is not None:
            metrics["clean_build_seconds"], metrics["clean_build_target_bytes"] = clean

    results: dict[GateId, GateResult] = {}
    progress = GateProgress(request.out_dir, run_id, request.gates)

    def run_gate(gate: GateId) -> None:
        progress.start(gate)
        try:
            if gate == GateId.G8:
                try:
                    results[gate] = _hygiene_gate(session, candidate_git, before, before_error)
                except ResourceStop:
                    raise
                except Exception as error:
                    results[gate] = gate_result(
                        gate, GateStatus.ERROR, (), reason=f"評価器の例外: {type(error).__name__}: {error}",
                        details={"covered": _covered(request)},
                    )
            else:
                results[gate] = _run_gate(gate, session, results)
        finally:
            result = results.get(gate)
            progress.finish(gate, result.status if result else None)

    try:
        for gate in _BEFORE_REBUILD:
            if gate in request.gates:
                run_gate(gate)
        if request.rebuilds > 0:
            g1 = results.get(GateId.G1)
            if g1 is not None and g1.status is GateStatus.PASS:
                measure("rebuild_seconds", lambda: measure_rebuilds(session, request.rebuilds))
            else:
                metrics["rebuild_seconds"] = samples_json([], ["G1 が合格していないので測りません"])
        if GateId.G7 in request.gates:
            run_gate(GateId.G7)
        if GateId.G8 in request.gates:
            run_gate(GateId.G8)
    except ResourceStop as error:
        # 中断は評価の不合格に数えない。既に判定したゲートと監視対象の再発は残す。
        raise EvaluationStop(error, results) from error

    g3 = results.get(GateId.G3)
    g1 = results.get(GateId.G1)
    measure("test_seconds", lambda: _test_seconds(g3))
    measure("test_binary_bytes", lambda: _test_binary_bytes(session, g3))
    measure("target_bytes", lambda: dir_size(session.target_fav))
    measure("target_breakdown", lambda: target_breakdown(session.target_fav))
    measure("wasm_target_bytes", lambda: dir_size(session.target_wasm))
    measure("crates", lambda: count_packages(session.fav_dir / "Cargo.lock"))
    # G1 が今回作ったものだけを測る（G1 を評価していないと、前の評価の fav の大きさになる。v0.2.1 の spec 決めること 1）
    measure("fav_exe_bytes", lambda: file_size(session.fav_exe) if g1 is not None and g1.status is GateStatus.PASS else None)
    measure("free_bytes_end", lambda: free_bytes(request.target_root))

    if context.sandbox is not None:
        environment["isolation"] = {"mode": ISOLATION, "commands": list[JsonValue](context.sandbox.commands)}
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
    if gate == GateId.G3 and (build := done.get(GateId.G1)) and build.status == GateStatus.ERROR and not build.steps:
        return gate_result(gate, GateStatus.ERROR, (), reason="G1 のビルド前に問題があり G3 の実行を中止しました")
    if session.context.platform == "win32" and gate in (GateId.G1, GateId.G3):
        try:
            check_binaries(session.fav_exe.parent, include_main=gate == GateId.G3)
        except OSError:
            return gate_result(gate, GateStatus.ERROR, (), reason="fav の実行ファイルを更新できるか確認できません")
    if gate in _NEEDS_G1:
        g1 = done.get(GateId.G1)
        if g1 is None or g1.status is not GateStatus.PASS:
            return gate_result(gate, GateStatus.SKIPPED, (), reason="G1 が合格していないので実行しません")
    try:
        return GATE_FUNCTIONS[gate](session)
    except ResourceStop:
        raise
    except Exception as error:  # 評価器の不具合でも、残りのゲートの評価と結果の記録は続ける
        return gate_result(gate, GateStatus.ERROR, (), reason=f"評価器の例外: {type(error).__name__}: {error}")


def _hygiene_gate(session: Session, git: CandidateGit, before: Snapshot | None, before_error: str | None) -> GateResult:
    gate = GateId.G8
    covered = _covered(session.request)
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


def _covered(request: EvalRequest) -> list[JsonValue]:
    """G8 が前後を比べた、ほかのゲート。"""
    return [other.value for other in request.gates if other is not GateId.G8]


def _test_seconds(g3: GateResult | None) -> JsonValue:
    if g3 is None:
        return None
    run = next((step for step in g3.steps if step.name == "G3-test"), None)
    if run is None or run.error is not None or run.timed_out:
        return None
    return round(run.seconds, 1)


def _guarded[T](name: str, compute: Callable[[], T], errors: list[JsonValue]) -> T | None:
    """指標を計測する。例外なら ``None`` を返し、``errors`` に残す（``KeyboardInterrupt`` は受け止めない）。"""
    try:
        return compute()
    except ResourceStop:
        raise
    except Exception as error:
        errors.append(f"{name}: {type(error).__name__}: {error}")
        return None


def _test_binary_bytes(session: Session, g3: GateResult | None) -> JsonValue:
    """G3 で実行したテストのバイナリの大きさ（``<target>/fav/debug/deps/`` の下にあるもの）。

    見出しから実行ファイルの名前が 1 つ以上取れれば、見つからないものがあっても件数を残す（見つかったのが 0 個なら ``total`` が ``None``）。
    """
    if g3 is None:
        return None
    run = next((step for step in g3.steps if step.name == "G3-test"), None)
    if run is None or run.error is not None:
        return None
    binaries = cargo_test_binaries(session.log(run))
    deps = session.target_fav / "debug" / "deps"
    sizes = [file_size(deps / name) for name in dict.fromkeys(binaries.files)]
    if not sizes:
        return None
    known = [size for size in sizes if size is not None]
    return {"total": sum(known) if known else None, "files": len(known), "missing": len(sizes) - len(known)}


def _evaluator_info(context: EvalContext, env: dict[str, str]) -> JsonObject:
    baseline = context.baseline
    info: JsonObject = {
        "commit": None,
        "dirty": None,
        "baseline": baseline.name,
        "baseline_commit": baseline.commit,
        "baseline_test_names": len(baseline.test_names),
        "baseline_ignored_test_names": len(baseline.ignored_test_names),
        "baseline_fav_test_names": sum(len(names) for names in baseline.fav_test_names.values()),
    }
    try:
        lists = (baseline.test_names_path, baseline.ignored_test_names_path, baseline.fav_test_names_path)
        watched = ("loop", *(path.relative_to(context.evaluator.root).as_posix() for path in lists))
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
        "rustc": capture([*tools.rustc, "-V"], cwd=session.fav_dir, env=env, sandbox=context.sandbox),
        "cargo": capture([*tools.cargo, "-V"], cwd=session.fav_dir, env=env, sandbox=context.sandbox),
        "wasm_pack": capture([*tools.wasm_pack, "--version"], cwd=session.candidate_root, env=env, sandbox=context.sandbox),
        "git": capture([*tools.git, "--version"], cwd=session.candidate_root, env=env, sandbox=context.sandbox),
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
    """``result.json`` を書く（UTF-8、改行は ``\\n``）。

    一時ファイルに書いてから置き換えるので、``result.json`` は完全なものがあるか、無いかのどちらか。
    途中で例外や ``KeyboardInterrupt`` が来たら一時ファイルを消して送出し直す（v0.2.1 の spec 決めること 2）。
    """
    return _write_document(out_dir, RESULT_FILE, result.to_json())


class EvaluationStop(ResourceStop):
    def __init__(self, error: ResourceStop, results: dict[GateId, GateResult]) -> None:
        super().__init__(error.code, str(error), limit=error.limit)
        self.completed: JsonObject = {gate.value: result.status.value for gate, result in results.items()}
        tests = results.get(GateId.G3)
        failed = tests.details.get("failed_names") if tests else None
        self.watched: list[JsonValue] = [name for name in WATCHED_TESTS if isinstance(failed, list) and name in failed]


def write_stop(error: ResourceStop, out_dir: Path, receipt: str) -> Path:
    """子の事前確認や監視で止まったときだけ、照合可能な中断理由を返す。"""
    data: JsonObject = {
        "schema": "dele.eval.stop/1", "receipt": receipt, "code": error.code,
        "cause": "limit" if error.limit else "environment", "detail": str(error),
    }
    if isinstance(error, EvaluationStop) and error.completed:
        data.update(completed_gates=error.completed, watched_failures=error.watched)
    return _write_document(out_dir, STOP_FILE, data)


def _write_document(out_dir: Path, name: str, data: JsonObject) -> Path:
    path = out_dir / name
    partial = out_dir / (name + _PARTIAL_SUFFIX)
    text = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    # 他の書き手のファイルや候補が用意したリンクは開かず、消さない。
    stream = partial.open("x", encoding="utf-8", newline="\n")
    try:
        with stream:
            stream.write(text)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(partial, path)
    except BaseException:
        # 置き換えの直後に中断されると一時ファイルは既に無い。後片付けの誤りで元の例外を隠さない
        with contextlib.suppress(OSError):
            partial.unlink(missing_ok=True)
        raise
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
