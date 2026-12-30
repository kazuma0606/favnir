"""必須ゲート G1〜G7（spec §3）。G8 は前後のスナップショットを比べるので ``run.py`` で扱う。

コマンドの引数は ADR-003 §4 と CI（``.github/workflows/ci.yml``）に合わせる。違うところ:

- G3 の ``cargo test`` に ``--no-fail-fast`` を付ける（失敗の件数を全部数えるため。合否は変わらない）
- G3 は、実行したテストのバイナリの数と libtest の要約の行の数が合うことも確かめる（途中で終了したバイナリを見逃さない）
- G4 は本命のテストを完全一致で 1 件だけ実行し（``#[ignore]`` の有無によらず ``--include-ignored``）、
  ``... ok`` の行と「1 passed; 0 failed」を確かめる（spec 決めること 1）。``--nocapture`` は付けない
- G5 の既定経路の ``fav check`` は、要約の行の件数と診断の数が合うことも確かめる（チェッカーが途中で止まったのを改善と見誤らない）
- G1 は、ビルドの前に前の評価の fav の実行ファイルを消す（v0.2.1 の spec 決めること 1）。G5・G6 は、それが無ければ不合格
"""

import json
import os
import re
import stat
from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType

from dele.evaluator.baseline import Baseline
from dele.evaluator.model import GateId, GateResult, GateStatus, JsonObject, JsonValue, StepResult
from dele.evaluator.environ import filtered_env
from dele.evaluator.parsing import (
    cargo_test_binaries,
    cargo_test_totals,
    fav_check_output,
    fav_test_names,
    fav_test_totals,
    has_passed,
    list_trailers,
    listed_test_counts,
)
from dele.evaluator.process import Redactor, read_log, run_step
from dele.evaluator.workspace import Candidate, Evaluator
from dele.paths import HomeGetter
from dele.resources.isolation import Sandbox

BOOTSTRAP_TEST = "driver::self_tests::bootstrap_full_self_hosting"
# G3 で、基準で実行の対象でなかったものが実行の対象になったら止める名前の前置き（v0.3.0 の spec 決めること 6 の確かめ 7）
BOOTSTRAP_PREFIX = "bootstrap_"
# --include-ignored: いまは #[ignore] が付いているが、外しても同じコマンドで実行できるように
BOOTSTRAP_ARGS = ("test", "--locked", "--bin", "fav", "--", "--include-ignored", "--exact", BOOTSTRAP_TEST, "--test-threads=1")
SAMPLE_SIZE = 20

# cargo の端末の設定。G3 は cargo test の出力の見出しを数えるので、出力の形を変える設定を固定する（v0.2.1 の spec 決めること 5）。
# 候補の .cargo/config.toml の [term] や利用者の環境で、見出しが消えたり（quiet）、コマンドの形（verbose の「Running `...exe`」）に
# 変わったり、「\r」で区切った進捗の表示が混ざったり（progress.when = "always"）しないように。cargo では環境変数が設定ファイルより優先される。
# docs/dele/measurements/scripts/parens_target_check.py も、この値で本物の cargo を確かめる
CARGO_TERM_ENV: Mapping[str, str] = MappingProxyType(
    {
        "CARGO_TERM_COLOR": "never",
        "CARGO_TERM_QUIET": "false",
        "CARGO_TERM_VERBOSE": "false",
        "CARGO_TERM_PROGRESS_WHEN": "never",
    }
)

# G5: CI と同じ 3 つ。compiler.fav は E0024 が直るまで --legacy-check（ADR-003 §4）
_G5_CHECKS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("check-compiler-legacy", ("check", "--legacy-check", "self/compiler.fav")),
    ("check-checker", ("check", "self/checker.fav")),
    ("check-cli", ("check", "self/cli.fav")),
)
# G5: 既定経路の compiler.fav（既知の失敗。件数が基準の上限以下か）
_G5_DEFAULT_CHECK: tuple[str, ...] = ("check", "self/compiler.fav")
# G6: CI と同じ
_G6_STEPS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("lint-compiler", ("lint", "--deny-warnings", "--allow", "W017", "--allow", "W018", "--allow", "W019", "self/compiler.fav")),
    (
        "lint-checker",
        ("lint", "--deny-warnings", "--allow", "W012", "--allow", "W017", "--allow", "W018", "--allow", "W019", "self/checker.fav"),
    ),
    ("fmt-compiler", ("fmt", "--check", "self/compiler.fav")),
    ("fmt-checker", ("fmt", "--check", "self/checker.fav")),
    *((f"test-{name}", ("test", f"self/{name}.fav")) for name in ("checker", "compiler", "codegen", "lexer", "parser")),
)


def required_steps(gate: GateId) -> tuple[str, ...]:
    """この評価器で pass を出すのに必要なコマンド。G8 は Python で照合する。"""
    match gate:
        case GateId.G1:
            return ("G1-build",)
        case GateId.G2:
            return ("G2-clippy",)
        case GateId.G3:
            return ("G3-test-build", "G3-test-list", "G3-test-list-ignored", "G3-test")
        case GateId.G4:
            return ("G4-bootstrap",)
        case GateId.G5:
            return (*(f"G5-{name}" for name, _ in _G5_CHECKS), "G5-check-compiler-default")
        case GateId.G6:
            return tuple(f"G6-{name}" for name, _ in _G6_STEPS)
        case GateId.G7:
            return ("G7-wasm",)
        case GateId.G8:
            return ()


@dataclass(frozen=True)
class Tools:
    """外部のコマンド（argv の先頭）。テストでは偽物に差し替える。``fav`` が ``None`` なら G1 でビルドしたものを使う。"""

    cargo: tuple[str, ...] = ("cargo",)
    rustc: tuple[str, ...] = ("rustc",)
    wasm_pack: tuple[str, ...] = ("wasm-pack",)
    git: tuple[str, ...] = ("git",)
    fav: tuple[str, ...] | None = None


@dataclass(frozen=True)
class EvalContext:
    """評価の文脈。環境から読む値はすべてここに集め、テストで差し替える。"""

    evaluator: Evaluator
    baseline: Baseline
    tools: Tools
    env: Mapping[str, str]
    platform: str
    cwd: Path
    home: HomeGetter
    sandbox: Sandbox | None = None


@dataclass(frozen=True)
class EvalRequest:
    """検証済みの評価の指示。``gates`` は実際に評価するゲート（G1 の自動追加を含む。順序は G1〜G8）。"""

    candidate: Candidate
    target_root: Path
    out_dir: Path
    requested: tuple[GateId, ...]
    gates: tuple[GateId, ...]
    clean_builds: int
    rebuilds: int
    timeout: float


class Session:
    """1 回の評価の中で、ステップを順に実行してログを残す。"""

    def __init__(self, request: EvalRequest, context: EvalContext) -> None:
        self.request = request
        self.context = context
        names = {
            "<evaluator>": context.evaluator.root,
            "<candidate>": request.candidate.root,
            "<target>": request.target_root,
            "<out>": request.out_dir,
        }
        home = _home_or_none(context.home)
        if home is not None:
            names["<home>"] = home
        self.redact = Redactor.of(names, ignore_case=context.platform == "win32")
        # 資格情報らしい環境変数などは渡さない（environ.py）
        self.child_env, self.removed_env = filtered_env(context.env)
        self.base_env = {**self.child_env, **CARGO_TERM_ENV}
        self._count = 0

    @property
    def candidate_root(self) -> Path:
        return self.request.candidate.root

    @property
    def fav_dir(self) -> Path:
        return self.candidate_root / "fav"

    @property
    def target_fav(self) -> Path:
        return self.request.target_root / "fav"

    @property
    def target_wasm(self) -> Path:
        return self.request.target_root / "wasm"

    @property
    def wasm_pkg(self) -> Path:
        return self.request.target_root / "wasm-pkg"

    @property
    def fav_exe(self) -> Path:
        name = "fav.exe" if self.context.platform == "win32" else "fav"
        return self.target_fav / "debug" / name

    def env_with_target(self, target_dir: Path | None) -> dict[str, str]:
        env = dict(self.base_env)
        if target_dir is not None:
            env["CARGO_TARGET_DIR"] = str(target_dir)
        return env

    def run(self, label: str, argv: Sequence[str], *, cwd: Path, target_dir: Path | None) -> StepResult:
        self._count += 1
        log_name = f"logs/{self._count:02d}-{label}.log"
        return run_step(
            label,
            argv,
            cwd=cwd,
            env=self.env_with_target(target_dir),
            log_path=self.request.out_dir.joinpath(*log_name.split("/")),
            log_name=log_name,
            timeout=self.request.timeout,
            redact=self.redact,
            sandbox=self.context.sandbox,
        )

    def log(self, step: StepResult) -> str:
        return read_log(self.request.out_dir.joinpath(*step.log.split("/")))

    def cargo(self, label: str, *args: str) -> StepResult:
        return self.run(label, [*self.context.tools.cargo, *args], cwd=self.fav_dir, target_dir=self.target_fav)

    def fav(self, label: str, *args: str) -> StepResult:
        prefix = self.context.tools.fav if self.context.tools.fav is not None else (str(self.fav_exe),)
        return self.run(label, [*prefix, *args], cwd=self.fav_dir, target_dir=None)

    def fav_available(self) -> bool:
        return self.context.tools.fav is not None or self.fav_exe.is_file()


def step_reason(step: StepResult) -> str:
    """ステップが通らなかった理由の短い説明。"""
    if step.error is not None:
        return f"{step.name}: {step.error}"
    if step.timed_out:
        return f"{step.name}: 時間切れ"
    return f"{step.name}: 終了コード {step.exit_code}"


def gate_result(
    gate: GateId,
    status: GateStatus,
    steps: Sequence[StepResult],
    *,
    reason: str | None = None,
    details: JsonObject | None = None,
) -> GateResult:
    return GateResult(
        id=gate,
        status=status,
        seconds=sum(step.seconds for step in steps),
        reason=reason,
        steps=tuple(steps),
        details={} if details is None else details,
    )


def all_steps_gate(gate: GateId, steps: Sequence[StepResult], *, details: JsonObject | None = None) -> GateResult:
    """すべてのステップの終了コードが 0 なら合格。起動できないステップがあれば ``error``。"""
    errored = next((step for step in steps if step.error is not None), None)
    if errored is not None:
        return gate_result(gate, GateStatus.ERROR, steps, reason=step_reason(errored), details=details)
    failed = next((step for step in steps if not step.ok), None)
    if failed is not None:
        return gate_result(gate, GateStatus.FAIL, steps, reason=step_reason(failed), details=details)
    return gate_result(gate, GateStatus.PASS, steps, details=details)


def known_failure(gate: GateId, baseline: Baseline) -> GateResult | None:
    """基準で既知の失敗なら、実行せずに ``known_failure`` の結果を返す。"""
    failure = baseline.known_failures.get(gate)
    if failure is None:
        return None
    return gate_result(
        gate,
        GateStatus.KNOWN_FAILURE,
        (),
        reason=f"既知の失敗（実行しない）: {failure.reason}",
        details={"review_at": failure.review_at},
    )


def g1_build(session: Session) -> GateResult:
    gate = GateId.G1
    # 前の評価の fav が残っていると、fav を作らない候補（[[bin]] の名前を変えた、など）でも G5・G6 がそれで合格してしまう。
    # 何も変わっていなければ、cargo はビルドし直さずに deps/ から作り直す（2026-12-15 に確かめた）
    try:
        removed = _remove_stale_fav(session.fav_exe)
    except OSError as error:
        reason = f"前の評価の fav の実行ファイルを消せません: {session.redact(str(session.fav_exe))}: {error.strerror or error}"
        return gate_result(gate, GateStatus.ERROR, (), reason=reason)
    return all_steps_gate(gate, [session.cargo("G1-build", "build", "--locked")], details={"stale_fav_removed": removed})


def _remove_stale_fav(path: Path) -> bool:
    """fav の実行ファイルを消す。消したら ``True``、無ければ ``False``。消せなければ ``OSError``。

    Windows では、ほかのハードリンクが残る名前は実行中でも消せる（cargo の ``debug/fav.exe`` は普通 ``deps/`` のハードリンク）。
    消せないのは、名前が 1 つだけの実行中のファイル、削除を許さない共有モードで開かれているとき、読み取り専用の属性のとき（2026-12-16 に確かめた）。
    読み取り専用なら（前の候補が付け得る）、``remove_tree`` と同じく書き込みを許してから一度だけ消し直す。
    """
    try:
        path.unlink()
    except FileNotFoundError:
        return False
    except PermissionError:
        if path.is_dir():
            raise
        os.chmod(path, stat.S_IWRITE)
        path.unlink()
    return True


def g2_clippy(session: Session) -> GateResult:
    return all_steps_gate(GateId.G2, [session.cargo("G2-clippy", "clippy", "--locked", "--", "-D", "warnings")])


def g3_tests(session: Session) -> GateResult:
    """テストのビルド → 2 つの一覧 → 実行する前の確かめ → 実行（v0.3.0 の spec 決めること 6）。

    一覧だけで決まる確かめを先にするのは、メモリを使い果たし得るテストを実行する前に止めるため。
    """
    gate = GateId.G3
    build = session.cargo("G3-test-build", "test", "--locked", "--no-run")
    if not build.ok:
        return all_steps_gate(gate, [build])
    listing = session.cargo("G3-test-list", "test", "--locked", "--", "--list")
    ignored_listing = session.cargo("G3-test-list-ignored", "test", "--locked", "--", "--list", "--ignored")
    steps = [build, listing, ignored_listing]

    list_log = session.log(listing)
    ignored_log = session.log(ignored_listing)
    counts = listed_test_counts(list_log)
    ignored_counts = listed_test_counts(ignored_log)
    names = frozenset(counts)
    ignored_names = frozenset(ignored_counts)
    baseline = session.context.baseline
    expected = baseline.test_names
    missing = sorted(expected - names)
    added = sorted(names - expected)
    newly_ignored = sorted(ignored_names - baseline.ignored_test_names)
    # 実行の対象: --list に出た回数が --list --ignored に出た回数より多い名前（別のバイナリの同じ名前のどれかが無視されていない）
    running = {name for name, count in counts.items() if count > ignored_counts.get(name, 0)}
    baseline_running = expected - baseline.ignored_test_names
    unignored_bootstrap = sorted(name for name in running if _is_bootstrap(name) and name not in baseline_running)

    out = session.request.out_dir
    # 2 つの一覧の手順を実行したら、実行の前に止めても書く（基準の一覧の作り方で使う。v0.3.0 の spec 決めること 6）
    _write_lines(out / "test-names.txt", sorted(names))
    _write_lines(out / "ignored-test-names.txt", sorted(ignored_names))
    if missing:
        _write_lines(out / "g3-missing.txt", missing)
    if added:
        _write_lines(out / "g3-added.txt", added)
    if newly_ignored:
        _write_lines(out / "g3-newly-ignored.txt", newly_ignored)
    details: JsonObject = {
        "passed": None,
        "failed": None,
        "ignored": None,
        "result_lines": None,
        "binaries": None,
        "listed": len(names),
        "baseline": len(expected),
        "missing": len(missing),
        "added": len(added),
        "missing_sample": _sample(missing),
        "added_sample": _sample(added),
        "names_file": "test-names.txt",
        "ignored_listed": len(ignored_names),
        "ignored_baseline": len(baseline.ignored_test_names),
        "newly_ignored": len(newly_ignored),
        "newly_ignored_sample": _sample(newly_ignored),
        "unignored_bootstrap": list[JsonValue](unignored_bootstrap),
        "ignored_names_file": "ignored-test-names.txt",
    }

    stopped = _before_running(steps, list_log, ignored_log, names, missing, newly_ignored)
    if stopped is not None:
        status, reason = stopped
        return gate_result(gate, status, steps, reason=reason, details=details)
    if unignored_bootstrap:
        # 一覧の取得と読み取りが成功したときだけ、候補の変更を原因に数えられる。
        details["stop_cause"] = "unignored_bootstrap"
        reason = (
            f"実行の対象になる bootstrap_* のテストが増えました（{', '.join(unignored_bootstrap)}）。"
            "事前検査（R4）をすり抜けた変更です。メモリを使い果たし得るので実行しません"
        )
        return gate_result(gate, GateStatus.ERROR, steps, reason=reason, details=details)

    run = session.cargo("G3-test", "test", "--locked", "--no-fail-fast")
    steps.append(run)
    run_log = session.log(run)
    details["failed_names"] = sorted(set(re.findall(r"^test (\S+) \.\.\. FAILED\s*$", run_log, re.MULTILINE)))
    totals = cargo_test_totals(run_log)
    binaries = cargo_test_binaries(run_log)
    details.update(
        passed=totals.passed,
        failed=totals.failed,
        ignored=totals.ignored,
        result_lines=totals.result_lines,
        binaries=binaries.count,
    )

    if run.error is not None:
        return gate_result(gate, GateStatus.ERROR, steps, reason=step_reason(run), details=details)
    if not run.ok:
        return gate_result(gate, GateStatus.FAIL, steps, reason=_test_run_reason(run, totals.failed), details=details)
    if binaries.count == 0:
        # 見出しを読めていない（出力の形が違う）。要約の行の有無によらず、評価器が判断できない（v0.2.1 の spec 決めること 5）
        if totals.result_lines == 0:
            reason = "cargo test の出力に、テストのバイナリの見出しも test result: の行もありません"
        else:
            reason = f"cargo test の出力のテストのバイナリの見出しを読めません（要約の行は {totals.result_lines} 行）"
        return gate_result(gate, GateStatus.ERROR, steps, reason=reason, details=details)
    if totals.failed > 0:
        return gate_result(gate, GateStatus.FAIL, steps, reason=f"失敗したテストが {totals.failed} 件あります", details=details)
    if binaries.count != totals.result_lines:
        # テストの中で process::exit(0) を呼ぶと、要約の行を出さずに終了コード 0 で終わる（要約の行が 0 行のときも同じ）
        return gate_result(
            gate,
            GateStatus.FAIL,
            steps,
            reason=f"テストのバイナリ {binaries.count} 個に対して、要約の行が {totals.result_lines} 行です",
            details=details,
        )
    return gate_result(gate, GateStatus.PASS, steps, details=details)


def _before_running(
    steps: Sequence[StepResult],
    list_log: str,
    ignored_log: str,
    names: frozenset[str],
    missing: Sequence[str],
    newly_ignored: Sequence[str],
) -> tuple[GateStatus, str] | None:
    """テストを実行する前の確かめ（v0.3.0 の spec 決めること 6 の表の 2〜6）。当たれば（状態、理由）。"""
    listings = steps[1:]
    errored = next((step for step in listings if step.error is not None), None)
    if errored is not None:
        return GateStatus.ERROR, step_reason(errored)
    failed = next((step for step in listings if not step.ok), None)
    if failed is not None:
        return GateStatus.FAIL, step_reason(failed)
    if not names:
        return GateStatus.ERROR, "テスト名の一覧を読めません"
    for what, log in (("--list", list_log), ("--list --ignored", ignored_log)):
        mismatch = _list_mismatch(log)
        if mismatch is not None:
            return GateStatus.ERROR, f"cargo test -- {what} の出力の読み取りが合いません（{mismatch}）"
    if missing:
        return GateStatus.FAIL, f"基準のテストが {len(missing)} 件ありません（g3-missing.txt）"
    if newly_ignored:
        return GateStatus.FAIL, f"基準で無視されていないテストが {len(newly_ignored)} 件、新しく無視されています（g3-newly-ignored.txt）"
    return None


def _list_mismatch(log: str) -> str | None:
    """一覧の見出しの数と最後の行の数が同じで 1 以上、最後の行の数の合計と名前の行の数が同じであることを確かめる。"""
    headers = cargo_test_binaries(log).count
    trailers = list_trailers(log)
    items = sum(listed_test_counts(log).values())
    if headers == 0 or headers != trailers.lines:
        return f"テストのバイナリの見出し {headers} 個に対して、最後の行が {trailers.lines} 行です"
    if trailers.total != items:
        return f"最後の行の数の合計 {trailers.total} に対して、名前の行が {items} 行です"
    return None


def _is_bootstrap(name: str) -> bool:
    return name.rsplit("::", 1)[-1].startswith(BOOTSTRAP_PREFIX)


def _test_run_reason(run: StepResult, failed: int) -> str:
    if failed > 0:
        return f"失敗したテストが {failed} 件あります（{step_reason(run)}）"
    return step_reason(run)


def g4_bootstrap(session: Session) -> GateResult:
    gate = GateId.G4
    step = session.cargo("G4-bootstrap", *BOOTSTRAP_ARGS)
    log = session.log(step)
    totals = cargo_test_totals(log)
    details: JsonObject = {"test": BOOTSTRAP_TEST, "passed": totals.passed, "failed": totals.failed, "result_lines": totals.result_lines}
    if not step.ok:
        return all_steps_gate(gate, [step], details=details)
    if not (has_passed(log, BOOTSTRAP_TEST) and totals.result_lines == 1 and totals.passed == 1 and totals.failed == 0):
        # 絞り込みに当たるテストが 0 件でも終了コードは 0 になる
        return gate_result(
            gate,
            GateStatus.FAIL,
            [step],
            reason=f"{BOOTSTRAP_TEST} が 1 件だけ実行されて合格した、という出力ではありません",
            details=details,
        )
    return gate_result(gate, GateStatus.PASS, [step], details=details)


def _missing_fav(gate: GateId, session: Session) -> GateResult | None:
    """G1 でビルドした fav の実行ファイルが無ければ ``fail``（v0.2.1 の spec 決めること 1）。

    G5・G6 は G1 が ``pass`` のときだけ実行するので、無いのは候補が fav を作らなくした（``[[bin]]`` の名前を変えた、など）から。
    CI も ``./target/debug/fav`` を実行する手順で落ちる。fav を差し替えたとき（テスト）は常にある扱い。
    """
    if session.fav_available():
        return None
    reason = f"G1 が合格したのに fav の実行ファイルがありません: {session.redact(str(session.fav_exe))}"
    return gate_result(gate, GateStatus.FAIL, (), reason=reason)


def g5_self_check(session: Session) -> GateResult:
    gate = GateId.G5
    missing = _missing_fav(gate, session)
    if missing is not None:
        return missing
    steps = [session.fav(f"G5-{label}", *args) for label, args in _G5_CHECKS]
    default = session.fav("G5-check-compiler-default", *_G5_DEFAULT_CHECK)
    steps.append(default)

    allowed = dict(session.context.baseline.g5_known_errors)
    output = fav_check_output(session.log(default))
    counts = output.codes
    over = {code: count for code, count in counts.items() if count > allowed.get(code, 0)}
    improved = {code: counts.get(code, 0) for code, limit in allowed.items() if counts.get(code, 0) < limit}
    details: JsonObject = {
        "default_check": {
            "exit_code": default.exit_code,
            "errors": _int_map(counts),
            "summaries": _int_map(output.summaries),
            "allowed": _int_map(allowed),
            "over": _int_map(over),
            "improved": _int_map(improved),
        }
    }

    checks = all_steps_gate(gate, steps[:-1], details=details)
    if checks.status is not GateStatus.PASS:
        return gate_result(gate, checks.status, steps, reason=checks.reason, details=details)
    if default.error is not None:
        return gate_result(gate, GateStatus.ERROR, steps, reason=step_reason(default), details=details)
    if default.timed_out or default.exit_code not in (0, 1):
        return gate_result(gate, GateStatus.FAIL, steps, reason=step_reason(default), details=details)
    if output.uncoded:
        return gate_result(
            gate, GateStatus.FAIL, steps, reason=f"既定経路の fav check にコードの無いエラーがあります: {output.uncoded[0]}", details=details
        )
    if default.exit_code == 1 and not counts:
        return gate_result(
            gate, GateStatus.FAIL, steps, reason="既定経路の fav check が終了コード 1 なのに、エラーの行がありません", details=details
        )
    if over:
        listed = "、".join(f"{code} {count} 件（上限 {allowed.get(code, 0)}）" for code, count in sorted(over.items()))
        return gate_result(gate, GateStatus.FAIL, steps, reason=f"既定経路のエラーが基準より増えました: {listed}", details=details)
    if default.exit_code == 1 and output.summaries != counts:
        # チェッカーが途中で止まると、診断が減って改善に見える。要約の行の件数と合うことを確かめる
        return gate_result(
            gate,
            GateStatus.FAIL,
            steps,
            reason=f"既定経路の fav check の要約の行（{_codes_text(output.summaries)}）と診断の数（{_codes_text(counts)}）が合いません",
            details=details,
        )
    return gate_result(gate, GateStatus.PASS, steps, details=details)


def _codes_text(values: Mapping[str, int]) -> str:
    return "、".join(f"{code} {count} 件" for code, count in sorted(values.items())) or "なし"


def g6_self_lint(session: Session) -> GateResult:
    """セルフホストの lint・fmt・テスト。テストはファイルごとのテスト名を基準と比べる（v0.3.0 の spec 決めること 7）。

    確かめる順序: v0.2.1 と同じ手順の失敗 → 読み取りの確かめ → 基準の欠け。
    """
    gate = GateId.G6
    missing_fav = _missing_fav(gate, session)
    if missing_fav is not None:
        return missing_fav
    steps = [session.fav(f"G6-{label}", *args) for label, args in _G6_STEPS]
    baseline = session.context.baseline.fav_test_names
    fav_tests: JsonObject = {}
    names_by_file: dict[str, list[str]] = {}
    unreadable: list[str] = []
    missing_rows: list[str] = []
    for (label, args), step in zip(_G6_STEPS, steps, strict=True):
        if not label.startswith("test-"):
            continue
        path = args[-1]
        log = session.log(step)
        totals = fav_test_totals(log)
        names = fav_test_names(log, path)
        names_by_file[path] = sorted(names)
        expected = baseline.get(path)
        missing = [] if expected is None else sorted((Counter(expected) - Counter(names)).elements())
        missing_rows.extend(f"{path}\t{name}" for name in missing)
        fav_tests[label.removeprefix("test-")] = {
            "passed": totals.passed,
            "failed": totals.failed,
            "listed": len(names),
            "baseline": None if expected is None else len(expected),
            "missing": None if expected is None else len(missing),
        }
        if totals.result_lines != 1:
            unreadable.append(f"{path} の要約の行が {totals.result_lines} 行です")
        elif len(names) != totals.passed + totals.failed:
            unreadable.append(f"{path} のテストの行 {len(names)} 行に対して、要約の passed + failed が {totals.passed + totals.failed} です")
        if expected is None:
            unreadable.append(f"基準の .fav のテスト名の一覧に {path} がありません")

    out = session.request.out_dir
    # 手順が失敗しても、読めた分を書く（v0.3.0 の spec 決めること 7）
    (out / "fav-test-names.json").write_text(
        json.dumps(names_by_file, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n"
    )
    if missing_rows:
        _write_lines(out / "g6-missing.txt", missing_rows)
    details: JsonObject = {"fav_test": fav_tests}

    result = all_steps_gate(gate, steps, details=details)
    if result.status is not GateStatus.PASS:
        return result
    if unreadable:
        return gate_result(gate, GateStatus.ERROR, steps, reason=f"fav test の出力の読み取りが合いません: {'; '.join(unreadable)}", details=details)
    if missing_rows:
        return gate_result(
            gate, GateStatus.FAIL, steps, reason=f"基準の .fav のテストが {len(missing_rows)} 件ありません（g6-missing.txt）", details=details
        )
    return result


def g7_wasm(session: Session) -> GateResult:
    step = session.run(
        "G7-wasm",
        [
            *session.context.tools.wasm_pack,
            "build",
            "crates/favnir-wasm",
            *(("--mode", "no-install") if session.context.sandbox is not None else ()),
            "--target",
            "web",
            "--out-dir",
            str(session.wasm_pkg),
            "--out-name",
            "favnir",
            "--release",
        ],
        cwd=session.candidate_root,
        target_dir=session.target_wasm,
    )
    return all_steps_gate(GateId.G7, [step])


GATE_FUNCTIONS: Mapping[GateId, Callable[[Session], GateResult]] = {
    GateId.G1: g1_build,
    GateId.G2: g2_clippy,
    GateId.G3: g3_tests,
    GateId.G4: g4_bootstrap,
    GateId.G5: g5_self_check,
    GateId.G6: g6_self_lint,
    GateId.G7: g7_wasm,
}


def _sample(items: Sequence[str]) -> list[JsonValue]:
    return list(items[:SAMPLE_SIZE])


def _home_or_none(home: HomeGetter) -> Path | None:
    try:
        return home()
    except RuntimeError:
        return None


def _int_map(values: Mapping[str, int]) -> JsonObject:
    return {key: values[key] for key in sorted(values)}


def _write_lines(path: Path, lines: Sequence[str]) -> None:
    path.write_text("".join(f"{line}\n" for line in lines), encoding="utf-8", errors="surrogateescape", newline="\n")
