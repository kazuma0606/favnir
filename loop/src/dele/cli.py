"""コマンドの入口（``dele``）。

終了コード:

- 0 = 成功（``eval`` では判定が ``pass``、``precheck`` では ``pass``）
- 1 = ``eval`` の判定が ``fail``、``precheck`` の判定が ``reject``（却下）、``state verify`` で食い違い
- 2 = 使い方の誤り（argparse の既定の出力）、または設定・引数の誤り（``dele: エラー: <理由>``）
- 3 = ``eval`` の判定が ``error``（評価器が判断できない）、``precheck`` が判定できない（git の失敗、作業ツリーを読めないなど）、
  または想定外の例外（result.json は書かない）
- 130 = ``Ctrl+C`` で中断した

``eval`` は、(A) 評価して result.json を書き終えるまでと、(B) 書き終えた後の表示を分けて扱う（v0.2.1 の spec 決めること 2）。
(B) で表示に失敗しても、判定どおりの終了コードで終わる。
"""

import argparse
import json
import math
import os
import platform
import re
import sqlite3
import sys
import traceback
from collections.abc import Sequence
from dataclasses import dataclass, replace
from pathlib import Path
from typing import TextIO, cast

from dele import __version__
from dele.config import Config, ConfigError, load_config
from dele.controller.run import resume, run_once
from dele.controller.task import default_control
from dele.evaluator.environ import restricted_env
from dele.evaluator.gates import EvalContext
from dele.evaluator.model import ALL_GATES, EvalResult, GateId
from dele.evaluator.workspace import GitError, check_loop_source
from dele.evaluator.run import (
    DEFAULT_TIMEOUT_SECONDS,
    RESULT_FILE,
    EvalOptions,
    default_eval_context,
    evaluate,
    exit_code_of,
    format_summary,
    prepare,
    requested_from,
    resolve_tools,
    write_result,
    write_stop,
)
from dele.precheck.model import PrecheckError
from dele.precheck.run import (
    PrecheckContext,
    PrecheckOptions,
    PrecheckResult,
    default_precheck_context,
    format_precheck_summary,
    prepare_precheck,
    run_precheck,
)
from dele.precheck.run import exit_code_of as precheck_exit_code_of
from dele.state.artifacts import ArtifactMissing
from dele.state.init import InitResult
from dele.state.location import default_state_context, open_location
from dele.state.lock import StateBusy
from dele.state.machine import StateCorrupt
from dele.state.model import printable
from dele.state.run import format_init, format_verify, state_artifact, state_events, state_init, state_show, state_verify
from dele.state.store import StateWriter, VerifyReport, WriterBroken
from dele.textio import ensure_utf8_stdio
from dele.resources.budget import ResourceStop
from dele.resources.isolation import LinuxTools, Sandbox, isolation_error
from dele.resources.process import UnconfirmedProcess, monitor
from dele.resources.readiness import inspect_environment
from dele.worker import FakeWorker, Scenario, WorkerCrash
from dele.worker.ollama import DEFAULT_WORKER_SECONDS, OllamaWorker

_NONE_TEXT = "(なし)"
# 中断のときに読み直す result.json の大きさの上限（評価器が書くものは数百 KB。候補が置いた巨大なファイルを読まない）
_RESULT_SIZE_LIMIT = 64 * 1024 * 1024
EXIT_INTERRUPTED = 130
EXIT_ERROR = 3


@dataclass(frozen=True)
class _Parsers:
    root: argparse.ArgumentParser
    config: argparse.ArgumentParser
    state: argparse.ArgumentParser


def _non_negative_int(text: str) -> int:
    try:
        value = int(text)
    except ValueError as error:
        raise argparse.ArgumentTypeError(f"整数ではありません: {text!r}") from error
    if value < 0:
        raise argparse.ArgumentTypeError(f"0 以上にしてください: {text!r}")
    return value


def _sequence(text: str) -> int:
    value = _non_negative_int(text)
    if value >= 2**63:
        raise argparse.ArgumentTypeError("seq は符号付き 64 ビットの範囲で指定してください")
    return value


def _positive_float(text: str) -> float:
    try:
        value = float(text)
    except ValueError as error:
        raise argparse.ArgumentTypeError(f"数ではありません: {text!r}") from error
    if not math.isfinite(value) or value <= 0:
        raise argparse.ArgumentTypeError(f"0 より大きい有限の数にしてください: {text!r}")
    return value


def _build_parsers() -> _Parsers:
    # Python 3.14 では、既定の prog が起動方法（python -m dele など）を反映し、ヘルプに色が付く。
    # 出力を起動方法によらず決定的にするため、prog と color を明示する
    root = argparse.ArgumentParser(
        prog="dele",
        description="DELE: FAVNIR を改善対象にした自律ループ基盤",
        color=False,
    )
    root.add_argument("--version", action="version", version=f"dele {__version__}")
    root.add_argument(
        "--state-dir",
        metavar="PATH",
        help="ループの実行時の状態を置く場所（環境変数 DELE_STATE_DIR と設定ファイルより優先）",
    )
    root.add_argument("--config", metavar="PATH", help="設定ファイル（TOML）")
    commands = root.add_subparsers(dest="command", metavar="COMMAND", title="コマンド")

    config = commands.add_parser("config", help="設定を扱う", description="設定を扱う", color=False)
    config_commands = config.add_subparsers(dest="config_command", metavar="SUBCOMMAND", title="サブコマンド")
    show = config_commands.add_parser(
        "show",
        help="有効な設定と、それぞれの値の出どころを表示する",
        description="有効な設定と、それぞれの値の出どころを表示する。状態の置き場は作らない",
        color=False,
    )
    show.add_argument("--json", action="store_true", help="JSON で出力する")

    evaluate_parser = commands.add_parser(
        "eval",
        help="候補の作業ツリーを必須ゲート G1〜G8 で評価する",
        description=(
            "候補の作業ツリーを必須ゲート G1〜G8 で評価し、<out>/result.json に結果を書く。"
            "候補は評価器と同じリポジトリの git worktree に限る。--state-dir と --config は使わない"
        ),
        color=False,
    )
    evaluate_parser.add_argument("--receipt-stdin", action="store_true", help=argparse.SUPPRESS)
    evaluate_parser.add_argument("--isolate", action="store_true", help=argparse.SUPPRESS)
    evaluate_parser.add_argument("--candidate", required=True, metavar="PATH", help="評価する作業ツリー（git worktree add で作ったもの）")
    evaluate_parser.add_argument("--target-dir", required=True, metavar="PATH", help="ビルド生成物の置き場（候補の外。使い回す）")
    evaluate_parser.add_argument("--out", required=True, metavar="PATH", help="結果とログの置き場（存在しないか空のディレクトリ）")
    evaluate_parser.add_argument(
        "--gate",
        action="append",
        choices=[gate.value for gate in ALL_GATES],
        metavar="ID",
        help="評価するゲート（G1〜G8、繰り返し可）。省略時はすべて。G5・G6 を選ぶと G1 も評価する",
    )
    evaluate_parser.add_argument("--clean-builds", type=_non_negative_int, default=0, metavar="N", help="クリーンビルドの計測の回数（既定 0）")
    evaluate_parser.add_argument("--rebuilds", type=_non_negative_int, default=0, metavar="N", help="再ビルドの計測の回数（既定 0）")
    evaluate_parser.add_argument(
        "--timeout",
        type=_positive_float,
        default=DEFAULT_TIMEOUT_SECONDS,
        metavar="SECONDS",
        help=f"1 ステップの時間の上限（秒、既定 {DEFAULT_TIMEOUT_SECONDS:g}）",
    )
    evaluate_parser.add_argument("--json", action="store_true", help="要約の代わりに result.json と同じ内容を出力する")

    precheck_parser = commands.add_parser(
        "precheck",
        help="候補の作業ツリーを基準のコミットと比べ、評価してよいかを規則の表で決める",
        description=(
            "候補の作業ツリーのファイルを基準のコミットの木と比べ、規則の表で通過（0）・却下（1）を決める。印は通過に影響せず、結果に記録するだけ。"
            "候補のコードは実行しない。結果は標準出力にだけ書く。baseline.toml、--state-dir、--config は使わない"
        ),
        color=False,
    )
    precheck_parser.add_argument("--candidate", required=True, metavar="PATH", help="検査する作業ツリー（git worktree add で作ったもの）")
    precheck_parser.add_argument("--base", required=True, metavar="REV", help="基準のコミット（候補を作ったコミット）")
    precheck_parser.add_argument("--json", action="store_true", help="要約の代わりに結果の JSON（dele.precheck/2）を出力する")
    state = commands.add_parser("state", help="状態の置き場を作成・表示・検証する", color=False)
    state_commands = state.add_subparsers(dest="state_command", title="サブコマンド")
    state_commands.add_parser("init", help="状態の置き場を初期化する（既存の記録は保持）", color=False)
    state_show_parser = state_commands.add_parser("show", help="記録した状態の要約を表示する", color=False)
    state_show_parser.add_argument("--json", action="store_true", help="JSON（dele.state.show/1）で表示する")
    state_commands.add_parser("verify", help="イベントを再生し、表と成果物の整合性を確かめる", color=False)
    events = state_commands.add_parser("events", help="確定したイベントを seq の順に表示する", color=False)
    events.add_argument("--json", action="store_true", help="JSON（dele.state.events/1）で表示する")
    events.add_argument("--after", type=_sequence, default=0, metavar="SEQ", help="指定した seq より後だけを表示する")
    artifact = state_commands.add_parser("artifact", help="確定した成果物を検証してそのまま出力する", color=False)
    artifact.add_argument("sha256", metavar="SHA256", help="イベントの artifacts にある SHA-256（小文字 64 桁）")
    run = commands.add_parser("run", help="v110.1.0 のタスクを最大 3 試行まで進める", color=False)
    run.add_argument("--worker", choices=("fake", "ollama"), default="fake", help="Worker の種類（既定 fake）")
    run.add_argument("--worker-timeout", type=_positive_float, metavar="SECONDS",
                     help=f"Worker 1 回の時間上限（秒、既定 fake 1、ollama {DEFAULT_WORKER_SECONDS:g}）")
    run.add_argument("--scenario", choices=[item.value for item in Scenario], action="append",
                     help="試行順に最大 3 回指定。以降は最後の指定を使う（既定 correct）")
    run.add_argument(
        "--eval-timeout", type=_positive_float, default=DEFAULT_TIMEOUT_SECONDS, metavar="SECONDS",
        help=f"評価器の外部コマンドごとの時間上限（秒、既定 {DEFAULT_TIMEOUT_SECONDS:g}）",
    )
    run.add_argument("--json", action="store_true", help="実行と報告の場所を JSON で表示する")
    recover = commands.add_parser("resume", help="中断した実行の保存を照合し、後片付けと報告を続ける", color=False)
    recover.add_argument("run_id", metavar="RUN_ID")
    recover.add_argument("--json", action="store_true", help="実行と報告の場所を JSON で表示する")
    return _Parsers(root=root, config=config, state=state)


def build_parser() -> argparse.ArgumentParser:
    """``dele`` の引数の解析器を返す。"""
    return _build_parsers().root


def main(
    argv: Sequence[str] | None = None,
    *,
    eval_context: EvalContext | None = None,
    precheck_context: PrecheckContext | None = None,
) -> int:
    """``dele`` の本体。終了コードを返す。

    ``eval_context`` と ``precheck_context`` はテスト用（偽のツールなどを渡す）。``None`` なら実際の環境から組み立てる。
    """
    ensure_utf8_stdio()
    parsers = _build_parsers()
    args = parsers.root.parse_args(argv)

    command: str | None = args.command
    if command is None:
        parsers.root.print_help()
        return 0
    if command == "config":
        config_command: str | None = args.config_command
        if config_command is None:
            parsers.config.print_help()
            return 0
        if config_command == "show":
            state_dir: str | None = args.state_dir
            config_path: str | None = args.config
            as_json: bool = args.json
            return _config_show(state_dir=state_dir, config_path=config_path, as_json=as_json)
    if command in {"run", "resume"}:
        return _loop(state_dir=args.state_dir, config_path=args.config, as_json=args.json,
                     run_id=getattr(args, "run_id", None), scenario=getattr(args, "scenario", None),
                     worker_kind=getattr(args, "worker", None), worker_timeout=getattr(args, "worker_timeout", None),
                     eval_timeout=getattr(args, "eval_timeout", DEFAULT_TIMEOUT_SECONDS))
    if command == "state":
        if args.state_command is None:
            parsers.state.print_help()
            return 0
        return _state(args.state_command, state_dir=args.state_dir, config_path=args.config,
                      as_json=getattr(args, "json", False), after=getattr(args, "after", 0), digest=getattr(args, "sha256", ""))
    if command == "eval":
        gates: list[str] | None = args.gate
        options = EvalOptions(
            candidate=args.candidate,
            target_dir=args.target_dir,
            out=args.out,
            gates=requested_from(gates),
            clean_builds=args.clean_builds,
            rebuilds=args.rebuilds,
            timeout=args.timeout,
        )
        eval_json: bool = args.json
        return _eval(options, as_json=eval_json, context=eval_context, receipt_stdin=args.receipt_stdin, isolate=args.isolate)
    if command == "precheck":
        precheck_options = PrecheckOptions(candidate=args.candidate, base=args.base)
        precheck_json: bool = args.json
        return _precheck(precheck_options, as_json=precheck_json, context=precheck_context)
    # argparse が選択肢を検査するので、ここには来ない
    parsers.root.print_help(file=sys.stderr)
    return 2


def _loop(
    *, state_dir: str | None, config_path: str | None, as_json: bool,
    run_id: str | None, scenario: list[str] | None, eval_timeout: float,
    worker_kind: str | None, worker_timeout: float | None,
) -> int:
    try:
        if worker_kind == "ollama" and scenario:
            raise ConfigError("--scenario は偽の Worker 専用です")
        config = load_config(state_dir=state_dir, config_path=config_path)
        context = default_state_context()
        location = open_location(config, context)
        with StateWriter.open(location, context) as writer, monitor(location.path):
            control = default_control(location)
            if run_id is None:
                control = replace(control, eval_timeout_seconds=eval_timeout)
                if worker_kind == "ollama":
                    worker = OllamaWorker(control.repo.env, control.evaluator.root)
                    result = run_once(writer, control, worker, timeout_seconds=worker_timeout)
                else:
                    workers = tuple(FakeWorker(name) for name in (scenario or [Scenario.CORRECT]))
                    result = run_once(writer, control, workers[0], followups=workers[1:], timeout_seconds=worker_timeout)
            else:
                result = resume(writer, control, run_id)
    except UnconfirmedProcess as error:
        _warn(f"dele: {error}")
        return EXIT_ERROR
    except (KeyboardInterrupt, WorkerCrash):
        _warn("dele: 中断しました。dele state show で実行を確認し、子孫の停止を確認してから dele resume を使ってください")
        return EXIT_INTERRUPTED
    except ConfigError as error:
        _warn(f"dele: エラー: {printable(str(error))}")
        return 2
    except Exception as error:
        _warn(f"dele: 実行を停止しました（{type(error).__name__}）: {printable(str(error))}。dele state show で確認してください")
        return EXIT_ERROR
    try:
        if as_json:
            print(json.dumps(result.to_json(), ensure_ascii=False, indent=2))
        else:
            print(f"{result.run_id}  {result.state.value}")
            if result.attempt:
                print(f"{result.attempt.state.value}  {printable(result.attempt.detail)}")
            if result.stop_reason:
                print(f"停止  {result.stop_reason.value}  {printable(result.detail)}（不合格 {result.failed} 回）")
            if result.commit:
                print(f"候補  {result.commit}  {result.ref}")
            if result.report:
                print(f"報告  {result.report}")
        sys.stdout.flush()
    except (OSError, UnicodeError) as error:
        _discard(sys.stdout)
        _warn(f"dele: 実行結果を表示できません: {printable(str(error))}")
    return result.exit_code


def _state(
    command: str, *, state_dir: str | None, config_path: str | None, as_json: bool, after: int, digest: str,
) -> int:
    result: InitResult | VerifyReport | str
    try:
        config = load_config(state_dir=state_dir, config_path=config_path)
        context = default_state_context()
        if command == "init":
            result = state_init(config, context)
        elif command == "verify":
            result = state_verify(config, context)
        elif command == "artifact":
            state_artifact(config, context, digest, sys.stdout.buffer)
            return 0
        elif command == "events":
            result = state_events(config, context, after=after, as_json=as_json)
        else:
            result = state_show(config, context, as_json=as_json)
    except ConfigError as error:
        _warn(f"dele: エラー: {printable(str(error))}")
        return 2
    except KeyboardInterrupt:
        _warn("dele: 中断しました")
        return EXIT_INTERRUPTED
    except StateCorrupt as error:
        _warn(f"dele: エラー: {printable(str(error))}。dele state verify で確かめてください。新しい dele で書かれた記録かもしれません")
        return EXIT_ERROR
    except (ArtifactMissing, StateBusy, WriterBroken, OSError, sqlite3.Error) as error:
        if command == "artifact" and isinstance(error, BrokenPipeError):
            _discard(sys.stdout)
        _warn(f"dele: エラー: {printable(str(error))}")
        return EXIT_ERROR
    except Exception as error:
        _warn(f"dele: 状態ストアの想定外の例外です: {type(error).__name__}: {printable(str(error))}")
        return EXIT_ERROR

    # init と verify は処理が済んだ時点の判定を保つ。読み取りコマンドは表示までが仕事。
    code = 1 if isinstance(result, VerifyReport) and not result.ok else 0
    try:
        if isinstance(result, InitResult):
            text = format_init(result)
        elif isinstance(result, VerifyReport):
            text = format_verify(result)
        else:
            text = result
        print(text)
        sys.stdout.flush()
    except KeyboardInterrupt:
        _warn("dele: 中断しました")
        return EXIT_INTERRUPTED
    except Exception as error:
        _discard(sys.stdout)
        _warn(f"dele: 状態を表示できません: {printable(str(error))}")
        if command in {"show", "events"}:
            return EXIT_ERROR
    return code


def _config_show(*, state_dir: str | None, config_path: str | None, as_json: bool) -> int:
    try:
        config = load_config(state_dir=state_dir, config_path=config_path)
    except ConfigError as error:
        print(f"dele: エラー: {error}", file=sys.stderr)
        return 2
    fields = _config_fields(config)
    if as_json:
        print(json.dumps(fields, ensure_ascii=False, indent=2))
    else:
        for key, value in fields.items():
            if isinstance(value, list):
                text = "; ".join(value) if value else _NONE_TEXT
            else:
                text = _NONE_TEXT if value is None else value
            print(f"{key}: {text}")
    return 0


def _config_fields(config: Config) -> dict[str, str | list[str] | None]:
    return {
        "version": __version__,
        "python": platform.python_version(),
        "state_dir": str(config.state_dir),
        "state_dir_source": config.state_dir_source.value,
        "config_file": None if config.config_file is None else str(config.config_file),
        "repo_root": None if config.repo_root is None else str(config.repo_root),
        "git_dirs": [str(path) for path in config.git_dirs],
    }


def _eval(
    options: EvalOptions, *, as_json: bool, context: EvalContext | None, receipt_stdin: bool, isolate: bool,
) -> int:
    # (A) 評価して result.json を書き終えるまで
    out_dir: Path | None = None
    result: EvalResult | None = None
    receipt: str | None = None
    try:
        if isolate and (not receipt_stdin or context is not None or options.gates or options.clean_builds or options.rebuilds != 3):
            raise ConfigError("分離評価は制御側の固定した引数で起動してください")
        if receipt_stdin:
            # コマンド行やビルドの環境変数には残さず、判定の後で結果に加える。
            receipt = sys.stdin.read(65)
            if receipt is None or not re.fullmatch(r"[0-9a-f]{64}", receipt):
                raise ConfigError("照合用の値が不正です")
        resolved = default_eval_context() if context is None else context
        if receipt_stdin and context is None:
            check_loop_source(resolved.evaluator)
        if receipt_stdin and not options.gates and set(resolved.baseline.known_failures) != {GateId.G4}:
            raise ConfigError("制御ループの評価には G4 の未検証の指定が必要です")
        request = prepare(options, resolved)
        # Ctrl+C のとき、result.json を書き終えたかを out_dir の中のファイルの run_id で確かめる（_written_by）
        out_dir = request.out_dir
        if context is None:
            env = restricted_env(resolved.env, (resolved.evaluator.root, request.candidate.root,
                                                request.out_dir, request.target_root))
            resolved = replace(resolved, env=env, tools=resolve_tools(env, platform=resolved.platform))
            if isolate:
                area = request.target_root.parent
                if request.out_dir != area / "out" or request.target_root != area / "target":
                    raise isolation_error("分離用の置き場が一致しません")
                protected = (*resolved.evaluator.protected, request.candidate.root, area)
                tools = LinuxTools.discover(env, resolved.evaluator.root, protected)
                box = Sandbox.create(tools, request.candidate.root, request.target_root, area / "tmp")
                resolved = replace(resolved, sandbox=box)
            checks = inspect_environment(request, resolved)
            result = evaluate(request, resolved)
            result.environment["readiness"] = checks
        else:
            result = evaluate(request, resolved)
        if receipt is not None:
            result = replace(result, receipt=receipt)
        path = write_result(result, request.out_dir)
    except ConfigError as error:
        _warn(f"dele: エラー: {error}")
        return 2
    except (ResourceStop, UnconfirmedProcess) as error:
        if isinstance(error, ResourceStop) and out_dir and receipt:
            try:
                write_stop(error, out_dir, receipt)
            except OSError:
                _warn("dele: 評価の中断理由を保存できませんでした")
        _warn(f"dele: 環境を確認できないため評価を止めました（{error}）")
        return EXIT_ERROR
    except KeyboardInterrupt:
        _warn_interrupted(out_dir, result)
        return EXIT_INTERRUPTED
    except Exception as error:
        _warn(f"dele: エラー: 評価器の想定外の例外です（判定できません）: {type(error).__name__}: {error}", with_traceback=True)
        return EXIT_ERROR

    # (B) 書き終えた後の表示。失敗しても判定は変えない
    try:
        text = json.dumps(result.to_json(), ensure_ascii=False, indent=2) if as_json else format_summary(result, path)
        print(text)
        # パイプにつながった標準出力はためてから書く。ここで flush しないと、失敗が終了の時まで遅れて終了コードが 120 になる
        sys.stdout.flush()
    except KeyboardInterrupt:
        _warn(f"dele: 中断しました（結果は {path} に書き終えています）")
        return EXIT_INTERRUPTED
    except Exception as error:
        _discard(sys.stdout)
        _warn(f"dele: 要約を表示できません（結果は {path} に書き終えています）: {type(error).__name__}: {error}")
    return exit_code_of(result)


def _precheck(options: PrecheckOptions, *, as_json: bool, context: PrecheckContext | None) -> int:
    # (A) 判定するまで
    result: PrecheckResult
    try:
        resolved = default_precheck_context() if context is None else context
        request = prepare_precheck(options, resolved)
        result = run_precheck(request, resolved)
    except ConfigError as error:
        _warn(f"dele: エラー: {error}")
        return 2
    except KeyboardInterrupt:
        _warn("dele: 中断しました")
        return EXIT_INTERRUPTED
    except (PrecheckError, GitError, OSError, UnconfirmedProcess, ResourceStop) as error:
        _warn(f"dele: エラー: 判定できません: {error}")
        return EXIT_ERROR
    except Exception as error:
        _warn(f"dele: エラー: 事前検査の想定外の例外です（判定できません）: {type(error).__name__}: {error}", with_traceback=True)
        return EXIT_ERROR

    # (B) 判定した後の表示。失敗しても判定は変えない（eval の (B) と同じ）
    try:
        text = json.dumps(result.to_json(), ensure_ascii=False, indent=2) if as_json else format_precheck_summary(result)
        print(text)
        sys.stdout.flush()
    except KeyboardInterrupt:
        _warn(f"dele: 中断しました（判定は {result.verdict.value} です）")
        return EXIT_INTERRUPTED
    except Exception as error:
        _discard(sys.stdout)
        _warn(f"dele: 結果を表示できません（判定は {result.verdict.value} です）: {type(error).__name__}: {error}")
    return precheck_exit_code_of(result)


def _warn_interrupted(out_dir: Path | None, result: EvalResult | None) -> None:
    if out_dir is not None and result is not None and _written_by(out_dir / RESULT_FILE, result):
        _warn(f"dele: 中断しました（結果は {out_dir / RESULT_FILE} に書き終えています）")
    else:
        _warn("dele: 中断しました（実行中のプロセスは止めました。結果は書いていません）")


def _written_by(path: Path, result: EvalResult) -> bool:
    """``path`` が ``result`` を書いたものか（``run_id`` で確かめる。候補のコードが評価中に同じ名前のファイルを作り得るため）。

    確かめられなければ（無い、大きすぎる、読めない、JSON でない、深すぎる入れ子、読む間の 2 度目の ``Ctrl+C`` など）``False``。
    """
    try:
        with path.open("rb") as file:
            data = file.read(_RESULT_SIZE_LIMIT + 1)  # 読む量の上限（stat で見てから読むと、その間に大きくなるものを読み切ってしまう）
        if len(data) > _RESULT_SIZE_LIMIT:
            return False
        document: object = json.loads(data.decode("utf-8"))
        return isinstance(document, dict) and cast(dict[str, object], document).get("run_id") == result.run_id
    except (Exception, KeyboardInterrupt):
        return False


def _warn(message: str, *, with_traceback: bool = False) -> None:
    """標準エラーに書く。書けなくても（標準エラーが閉じている・無い、2 度目の Ctrl+C など）終了コードを変えないよう、誤りは抑える。"""
    stream = sys.stderr
    if stream is None:  # pythonw などで標準エラーが無い。print(file=None) は標準出力に書いてしまう
        return
    try:
        print(message, file=stream)
        if with_traceback:
            traceback.print_exc(file=stream)
        stream.flush()
    except KeyboardInterrupt:
        pass
    except Exception:
        # 標準出力と同じく、書けなかったデータが終了の時の flush で再び失敗して終了コードが 120 にならないように
        _discard(stream)


def _discard(stream: TextIO | None) -> None:
    """``stream`` のファイル記述子を ``os.devnull`` に向け直す（Python の文書の SIGPIPE の注記と同じ方法）。

    書けなかったデータがバッファに残ると、終了の時の flush で再び失敗して終了コードが 120 になるため。
    ファイル記述子の無いもの（テストで差し替えたものなど）は何もしない。
    """
    if stream is None:
        return
    try:
        target = stream.fileno()
        devnull = os.open(os.devnull, os.O_WRONLY)
        try:
            os.dup2(devnull, target)
        finally:
            os.close(devnull)
    except (OSError, ValueError, AttributeError):
        pass
