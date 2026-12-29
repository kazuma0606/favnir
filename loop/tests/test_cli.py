"""``dele`` コマンドを確かめる。

多くは子プロセスで起動する。``eval`` の評価そのものは、偽のツールを渡すために同じプロセスで ``main`` を呼ぶ。

子プロセスは、日本語版 Windows の既定（cp932）を、どの OS でも再現する条件で起動する（v0.1.0 の spec §5）。

- ``-X utf8=0``: 親の環境に ``PYTHONUTF8=1`` があっても UTF-8 モードにしない
- ``PYTHONIOENCODING=cp932``: 標準入出力を cp932 にする
- ``-X warn_default_encoding -W error::EncodingWarning``: エンコーディングを省略した入出力をエラーにする
"""

import io
import json
import os
import platform
import shutil
import subprocess
import sys
from collections.abc import Mapping, Sequence
from typing import NoReturn
from importlib.metadata import entry_points, requires
from pathlib import Path

import pytest
from support import EvalSetup, PathArg, Replace, baseline_toml, replace_result_with

import dele.cli
import dele.config
import dele.evaluator.run
from dele.cli import main
from dele.config import find_repo_root
from dele.evaluator.gates import EvalContext, EvalRequest
from dele.evaluator.model import EvalResult
from dele.paths import find_git_dirs

SMILE = "\U0001f642"  # cp932 で表せない文字
CP932_FLAGS = ("-X", "utf8=0", "-X", "warn_default_encoding", "-W", "error::EncodingWarning")
# コンソールスクリプトには -X を渡せないので、同じ意味の環境変数で指定する
CP932_ENV = {
    "PYTHONUTF8": "0",
    "PYTHONIOENCODING": "cp932",
    "PYTHONWARNDEFAULTENCODING": "1",
    "PYTHONWARNINGS": "error::EncodingWarning",
}


def run(command: Sequence[str], *, env: Mapping[str, str], cwd: Path) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(
        list(command),
        env=dict(env),
        cwd=cwd,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        check=False,
        timeout=120,
    )


def run_python_cp932(
    args: Sequence[str], *, env: Mapping[str, str], cwd: Path
) -> subprocess.CompletedProcess[bytes]:
    return run([sys.executable, *CP932_FLAGS, *args], env={**env, "PYTHONIOENCODING": "cp932"}, cwd=cwd)


def run_dele(args: Sequence[str], *, env: Mapping[str, str], cwd: Path) -> subprocess.CompletedProcess[bytes]:
    return run_python_cp932(["-m", "dele", *args], env=env, cwd=cwd)


def text(data: bytes) -> str:
    """子プロセスの出力を UTF-8 として読む（UTF-8 でなければ例外で落ちる）。"""
    return data.decode("utf-8")


def repo_root() -> Path:
    root = find_repo_root(Path(dele.config.__file__).resolve().parent)
    assert root is not None
    return root


# --- 対照実験: 条件が本当に効いていることを確かめる ---


def test_control_cp932_flags_make_print_fail(isolated_env: dict[str, str], tmp_path: Path) -> None:
    result = run_python_cp932(["-c", f"print({SMILE!r})"], env=isolated_env, cwd=tmp_path)

    assert result.returncode != 0
    assert b"UnicodeEncodeError" in result.stderr


def test_control_cp932_env_vars_make_print_fail(isolated_env: dict[str, str], tmp_path: Path) -> None:
    result = run([sys.executable, "-c", f"print({SMILE!r})"], env={**isolated_env, **CP932_ENV}, cwd=tmp_path)

    assert result.returncode != 0
    assert b"UnicodeEncodeError" in result.stderr


def test_control_encoding_warning_is_an_error(isolated_env: dict[str, str], tmp_path: Path) -> None:
    (tmp_path / "file.txt").write_text("x", encoding="utf-8")

    result = run_python_cp932(["-c", "open('file.txt').close()"], env=isolated_env, cwd=tmp_path)

    assert result.returncode != 0
    assert b"EncodingWarning" in result.stderr


# --- ヘルプとバージョン ---


def test_help(isolated_env: dict[str, str], tmp_path: Path) -> None:
    result = run_dele(["--help"], env=isolated_env, cwd=tmp_path)

    assert result.returncode == 0
    assert text(result.stdout).startswith("usage: dele ")
    assert "config" in text(result.stdout)


def test_version(isolated_env: dict[str, str], tmp_path: Path) -> None:
    result = run_dele(["--version"], env=isolated_env, cwd=tmp_path)

    assert result.returncode == 0
    assert text(result.stdout).strip() == "dele 0.8.0"


def test_no_command_prints_help_without_reading_config(isolated_env: dict[str, str], tmp_path: Path) -> None:
    result = run_dele(["--config", "missing.toml"], env=isolated_env, cwd=tmp_path)

    assert result.returncode == 0
    assert text(result.stdout).startswith("usage: dele ")


def test_config_without_subcommand_prints_help(isolated_env: dict[str, str], tmp_path: Path) -> None:
    result = run_dele(["--config", "missing.toml", "config"], env=isolated_env, cwd=tmp_path)

    assert result.returncode == 0
    assert text(result.stdout).startswith("usage: dele config ")


def test_usage_error_exits_with_2(isolated_env: dict[str, str], tmp_path: Path) -> None:
    result = run_dele(["--no-such-option"], env=isolated_env, cwd=tmp_path)

    assert result.returncode == 2
    assert "usage: dele " in text(result.stderr)


def test_usage_error_with_non_ascii_is_utf8(isolated_env: dict[str, str], tmp_path: Path) -> None:
    # argparse の使い方の誤りも、切り替えた後の標準エラーを通る（parse_args より前に切り替えている）
    result = run_dele([SMILE], env=isolated_env, cwd=tmp_path)

    assert result.returncode == 2
    stderr = text(result.stderr)
    assert SMILE in stderr
    assert "\\U0001f642" not in stderr


# --- パッケージ ---


def test_console_script_is_registered() -> None:
    scripts = entry_points(group="console_scripts", name="dele")

    assert [script.value for script in scripts] == ["dele.cli:main"]


def test_console_script_runs_under_cp932(isolated_env: dict[str, str], tmp_path: Path) -> None:
    executable = shutil.which("dele", path=str(Path(sys.executable).parent))
    assert executable is not None
    state = tmp_path / f"状態{SMILE}"

    result = run(
        [executable, "--state-dir", str(state), "config", "show"],
        env={**isolated_env, **CP932_ENV},
        cwd=tmp_path,
    )

    assert result.returncode == 0, text(result.stderr)
    assert f"state_dir: {state.resolve()}" in text(result.stdout).splitlines()


def test_no_runtime_dependencies() -> None:
    assert requires("dele") in (None, [])


# --- config show ---


def test_config_show_json(isolated_env: dict[str, str], tmp_path: Path) -> None:
    state = tmp_path / f"状態{SMILE}"

    result = run_dele(["--state-dir", str(state), "config", "show", "--json"], env=isolated_env, cwd=tmp_path)

    assert result.returncode == 0, text(result.stderr)
    fields = json.loads(text(result.stdout))
    assert set(fields) == {"version", "python", "state_dir", "state_dir_source", "config_file", "repo_root", "git_dirs"}
    assert fields["version"] == "0.8.0"
    assert fields["python"] == platform.python_version()
    assert Path(fields["state_dir"]) == state.resolve()
    assert fields["state_dir_source"] == "cli"
    assert fields["config_file"] is None
    assert Path(fields["repo_root"]) == repo_root()
    assert [Path(path) for path in fields["git_dirs"]] == list(find_git_dirs(repo_root()))


def test_config_show_text_prints_utf8_under_cp932(isolated_env: dict[str, str], tmp_path: Path) -> None:
    state = tmp_path / f"状態{SMILE}"

    result = run_dele(["--state-dir", str(state), "config", "show"], env=isolated_env, cwd=tmp_path)

    assert result.returncode == 0, text(result.stderr)
    lines = text(result.stdout).splitlines()
    assert f"state_dir: {state.resolve()}" in lines
    assert "state_dir_source: cli" in lines
    assert "config_file: (なし)" in lines
    assert f"git_dirs: {'; '.join(str(path) for path in find_git_dirs(repo_root()))}" in lines


def test_relative_state_dir_uses_process_cwd(isolated_env: dict[str, str], tmp_path: Path) -> None:
    result = run_dele(["--state-dir", "state", "config", "show", "--json"], env=isolated_env, cwd=tmp_path)

    assert result.returncode == 0, text(result.stderr)
    assert Path(json.loads(text(result.stdout))["state_dir"]) == (tmp_path / "state").resolve()


def test_config_show_does_not_create_state_dir(isolated_env: dict[str, str], tmp_path: Path) -> None:
    default_state = Path(isolated_env["LOCALAPPDATA" if sys.platform == "win32" else "XDG_STATE_HOME"]) / "dele"

    result = run_dele(["config", "show"], env=isolated_env, cwd=tmp_path)

    assert result.returncode == 0, text(result.stderr)
    assert f"state_dir: {default_state.resolve()}" in text(result.stdout).splitlines()
    assert not default_state.exists()
    assert not default_state.parent.exists()


def test_state_dir_inside_repo_exits_with_2_and_utf8_stderr(isolated_env: dict[str, str], tmp_path: Path) -> None:
    # 標準エラーは cp932 でも backslashreplace で落ちないので、文字そのものが出ることを確かめる
    state = repo_root() / f"state-{SMILE}"

    result = run_dele(["--state-dir", str(state), "config", "show"], env=isolated_env, cwd=tmp_path)

    assert result.returncode == 2
    stderr = text(result.stderr)
    assert stderr.startswith("dele: エラー: ")
    assert SMILE in stderr
    assert "\\U0001f642" not in stderr
    assert result.stdout == b""
    assert not state.exists()


@pytest.mark.parametrize("option", ["--state-dir", "--config"])
def test_empty_path_option_exits_with_2(isolated_env: dict[str, str], tmp_path: Path, option: str) -> None:
    result = run_dele([option, "", "config", "show"], env=isolated_env, cwd=tmp_path)

    assert result.returncode == 2
    assert text(result.stderr).startswith("dele: エラー: ")


# --- eval（spec §2） ---


def test_eval_help(isolated_env: dict[str, str], tmp_path: Path) -> None:
    result = run_dele(["eval", "--help"], env=isolated_env, cwd=tmp_path)

    assert result.returncode == 0
    stdout = text(result.stdout)
    assert stdout.startswith("usage: dele eval ")
    for option in ("--candidate", "--target-dir", "--out", "--gate", "--clean-builds", "--rebuilds", "--timeout", "--json"):
        assert option in stdout


@pytest.mark.parametrize(
    "args",
    [
        [],
        ["--candidate", "c", "--target-dir", "t"],
        ["--candidate", "c", "--out", "o"],
        ["--target-dir", "t", "--out", "o"],
        ["--candidate", "c", "--target-dir", "t", "--out", "o", "--gate", "G9"],
        ["--candidate", "c", "--target-dir", "t", "--out", "o", "--clean-builds", "-1"],
        ["--candidate", "c", "--target-dir", "t", "--out", "o", "--rebuilds", "x"],
        ["--candidate", "c", "--target-dir", "t", "--out", "o", "--timeout", "0"],
        ["--candidate", "c", "--target-dir", "t", "--out", "o", "--timeout", "1e309"],
    ],
)
def test_eval_usage_errors_exit_with_2(isolated_env: dict[str, str], tmp_path: Path, args: list[str]) -> None:
    result = run_dele(["eval", *args], env=isolated_env, cwd=tmp_path)

    assert result.returncode == 2
    assert "usage: dele eval " in text(result.stderr)
    assert not (tmp_path / "t").exists()
    assert not (tmp_path / "o").exists()


@pytest.mark.parametrize("seconds", ["0", "-1", "nan", "inf", "1e309"])
def test_run_rejects_invalid_eval_timeout(seconds: str) -> None:
    with pytest.raises(SystemExit) as error:
        main(["run", "--eval-timeout", seconds])
    assert error.value.code == 2


def test_resume_does_not_accept_eval_timeout() -> None:
    with pytest.raises(SystemExit) as error:
        main(["resume", "run-id", "--eval-timeout", "90"])
    assert error.value.code == 2


def test_eval_candidate_that_is_not_a_worktree_exits_with_2(isolated_env: dict[str, str], tmp_path: Path) -> None:
    # 子プロセスの dele は本物のチェックアウトから読み込まれる。候補がそのリポジトリの worktree でなければ拒否する
    candidate = tmp_path / "candidate"
    candidate.mkdir()
    args = ["eval", "--candidate", str(candidate), "--target-dir", str(tmp_path / "t"), "--out", str(tmp_path / "o")]

    result = run_dele(args, env=isolated_env, cwd=tmp_path)

    assert result.returncode == 2
    assert text(result.stderr).startswith("dele: エラー: ")
    assert result.stdout == b""
    assert not (tmp_path / "t").exists()
    assert not (tmp_path / "o").exists()


def eval_args(setup: EvalSetup, *extra: str) -> list[str]:
    return ["eval", "--candidate", str(setup.candidate), "--target-dir", str(setup.target), "--out", str(setup.out), *extra]


def test_eval_pass_exits_with_0_and_prints_a_summary(eval_setup: EvalSetup, capsys: pytest.CaptureFixture[str]) -> None:
    code = main(eval_args(eval_setup), eval_context=eval_setup.context())

    assert code == 0
    lines = capsys.readouterr().out.splitlines()
    assert [line.split()[:2] for line in lines[:8]] == [[f"G{n}", "pass"] for n in range(1, 9)]
    assert lines[-2] == "判定: pass（G1〜G8 をすべて評価）"
    assert lines[-1] == f"結果: {eval_setup.out / 'result.json'}"


def test_eval_json_prints_the_result_file(eval_setup: EvalSetup, capsys: pytest.CaptureFixture[str]) -> None:
    code = main(eval_args(eval_setup, "--gate", "G2", "--json"), eval_context=eval_setup.context())

    assert code == 0
    printed = json.loads(capsys.readouterr().out)
    written = json.loads((eval_setup.out / "result.json").read_text(encoding="utf-8"))
    assert printed == written
    assert printed["schema"] == "dele.eval/1"
    assert printed["verdict"] == "pass"
    assert printed["complete"] is False
    assert [gate["id"] for gate in printed["gates"]] == ["G2"]


def test_eval_fail_exits_with_1(eval_setup: EvalSetup, capsys: pytest.CaptureFixture[str]) -> None:
    eval_setup.scenario.set("cargo:clippy", exit=101, output="error: lint\n")

    code = main(eval_args(eval_setup, "--gate", "G2"), eval_context=eval_setup.context())

    assert code == 1
    lines = capsys.readouterr().out.splitlines()
    assert lines[0].split()[:2] == ["G2", "fail"]
    assert lines[-2] == "判定: fail（評価したゲート: G2（complete ではありません））"


def test_eval_error_exits_with_3(eval_setup: EvalSetup, capsys: pytest.CaptureFixture[str]) -> None:
    eval_setup.scenario.set("cargo:test_run", output="something else\n")

    code = main(eval_args(eval_setup, "--gate", "G3"), eval_context=eval_setup.context())

    assert code == 3
    assert capsys.readouterr().out.splitlines()[0].split()[:2] == ["G3", "error"]


def test_eval_stops_with_2_when_a_known_failure_is_due_for_review(
    eval_setup: EvalSetup, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    # 実際の eval は default_eval_context の中で基準を読む。見直しの時期（この版）に達した既知の失敗があれば、評価しない
    due = baseline_toml(known_failures={"G4": "メモリが足りない"}, review_at=dele.__version__)
    monkeypatch.setattr(dele.cli, "default_eval_context", lambda: eval_setup.context(baseline_text=due))

    code = main(eval_args(eval_setup))

    assert code == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.startswith(f"dele: エラー: 既知の失敗 G4 の見直しの時期（dele {dele.__version__}）です。")
    assert "メモリが足りない" in captured.err
    assert eval_setup.scenario.calls() == []
    assert not eval_setup.out.exists()


def test_eval_gate_g5_also_evaluates_g1(eval_setup: EvalSetup, capsys: pytest.CaptureFixture[str]) -> None:
    code = main(eval_args(eval_setup, "--gate", "G5", "--json"), eval_context=eval_setup.context())

    assert code == 0
    printed = json.loads(capsys.readouterr().out)
    assert printed["requested_gates"] == ["G5"]
    assert [gate["id"] for gate in printed["gates"]] == ["G1", "G5"]


def test_eval_non_empty_out_exits_with_2(eval_setup: EvalSetup, capsys: pytest.CaptureFixture[str]) -> None:
    eval_setup.out.mkdir()
    (eval_setup.out / "old.txt").write_text("x", encoding="utf-8", newline="\n")

    code = main(eval_args(eval_setup), eval_context=eval_setup.context())

    assert code == 2
    captured = capsys.readouterr()
    assert captured.err.startswith("dele: エラー: --out は存在しないか空のディレクトリにしてください")
    assert captured.out == ""
    assert eval_setup.scenario.calls() == []


def test_eval_target_dir_that_is_a_file_exits_with_2(eval_setup: EvalSetup, capsys: pytest.CaptureFixture[str]) -> None:
    eval_setup.target.write_text("x", encoding="utf-8", newline="\n")

    code = main(eval_args(eval_setup), eval_context=eval_setup.context())

    assert code == 2
    assert capsys.readouterr().err.startswith("dele: エラー: --target-dir がディレクトリではありません")
    assert not eval_setup.out.exists()


@pytest.mark.parametrize("option", ["--target-dir", "--out"])
def test_eval_path_inside_the_candidate_exits_with_2(
    eval_setup: EvalSetup, capsys: pytest.CaptureFixture[str], option: str
) -> None:
    inside = eval_setup.candidate / "fav" / "target"
    args = eval_args(eval_setup)
    args[args.index(option) + 1] = str(inside)

    code = main(args, eval_context=eval_setup.context())

    assert code == 2
    assert f"{option} が候補と重なっています" in capsys.readouterr().err
    assert not inside.exists()


def test_eval_candidate_that_is_the_evaluator_exits_with_2(eval_setup: EvalSetup, capsys: pytest.CaptureFixture[str]) -> None:
    args = eval_args(eval_setup)
    args[args.index("--candidate") + 1] = str(eval_setup.repo)

    code = main(args, eval_context=eval_setup.context())

    assert code == 2
    assert "評価器のチェックアウトと重なっています" in capsys.readouterr().err
    assert not eval_setup.out.exists()


@pytest.mark.parametrize("where", ["prepare", "evaluate"])
def test_eval_keyboard_interrupt_exits_with_130_and_writes_no_result(
    eval_setup: EvalSetup, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch, where: str
) -> None:
    def interrupted(*_args: object, **_kwargs: object) -> NoReturn:
        raise KeyboardInterrupt

    monkeypatch.setattr(dele.cli, where, interrupted)

    code = main(eval_args(eval_setup), eval_context=eval_setup.context())

    assert code == 130
    captured = capsys.readouterr()
    assert captured.err.startswith("dele: 中断しました")
    assert captured.out == ""
    assert not (eval_setup.out / "result.json").exists()


# --- v0.2.1: 想定外の例外と Ctrl+C（spec 決めること 2） ---


def out_files(setup: EvalSetup) -> list[str]:
    return sorted(child.name for child in setup.out.iterdir() if child.is_file())


def test_eval_unexpected_exception_exits_with_3_and_writes_no_result(
    eval_setup: EvalSetup, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken(*_args: object, **_kwargs: object) -> NoReturn:
        raise RuntimeError("壊れた")

    monkeypatch.setattr(dele.evaluator.run, "_environment", broken)  # 評価の中の、ゲートの外の処理

    code = main(eval_args(eval_setup, "--gate", "G2"), eval_context=eval_setup.context())

    assert code == 3
    err = capsys.readouterr().err
    assert err.startswith("dele: エラー: 評価器の想定外の例外です（判定できません）: RuntimeError: 壊れた")
    assert "Traceback" in err
    assert not (eval_setup.out / "result.json").exists()


def test_eval_result_that_cannot_be_written_exits_with_3(
    eval_setup: EvalSetup, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail(_original: Replace, _src: PathArg, _dst: PathArg) -> None:
        raise OSError("書けない")

    replace_result_with(monkeypatch, fail)

    code = main(eval_args(eval_setup, "--gate", "G2"), eval_context=eval_setup.context())

    assert code == 3
    assert "OSError: 書けない" in capsys.readouterr().err
    assert out_files(eval_setup) == ["progress.json"]


def test_eval_interrupt_while_writing_the_result_leaves_only_progress(
    eval_setup: EvalSetup, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    def interrupt(_original: Replace, _src: PathArg, _dst: PathArg) -> None:
        raise KeyboardInterrupt

    replace_result_with(monkeypatch, interrupt)

    code = main(eval_args(eval_setup, "--gate", "G2"), eval_context=eval_setup.context())

    assert code == 130
    assert capsys.readouterr().err == "dele: 中断しました（実行中のプロセスは止めました。結果は書いていません）\n"
    assert out_files(eval_setup) == ["progress.json"]


def test_eval_interrupt_right_after_writing_says_the_result_is_written(
    eval_setup: EvalSetup, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    def replace_then_interrupt(original: Replace, src: PathArg, dst: PathArg) -> None:
        original(src, dst)
        raise KeyboardInterrupt

    replace_result_with(monkeypatch, replace_then_interrupt)

    code = main(eval_args(eval_setup, "--gate", "G2"), eval_context=eval_setup.context())

    assert code == 130
    result_path = eval_setup.out / "result.json"
    assert capsys.readouterr().err == f"dele: 中断しました（結果は {result_path} に書き終えています）\n"
    assert out_files(eval_setup) == ["progress.json", "result.json"]


@pytest.mark.parametrize(
    "planted",
    ['{"run_id": "planted"}', "{", "[]", "[" * 100_000 + "]" * 100_000],
    ids=["other-run-id", "broken-json", "not-an-object", "deeply-nested"],
)
def test_eval_interrupt_does_not_trust_a_result_file_it_did_not_write(
    eval_setup: EvalSetup, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch, planted: str
) -> None:
    # 候補のコードが評価中に --out に result.json を作り、書き換える前に Ctrl+C が来た
    original_evaluate = dele.cli.evaluate

    def evaluate_and_plant(request: EvalRequest, context: EvalContext) -> EvalResult:
        result = original_evaluate(request, context)
        (eval_setup.out / "result.json").write_text(planted, encoding="utf-8")
        return result

    def interrupt(_original: Replace, _src: PathArg, _dst: PathArg) -> None:
        raise KeyboardInterrupt

    monkeypatch.setattr(dele.cli, "evaluate", evaluate_and_plant)
    replace_result_with(monkeypatch, interrupt)

    code = main(eval_args(eval_setup, "--gate", "G2"), eval_context=eval_setup.context())

    assert code == 130
    assert capsys.readouterr().err == "dele: 中断しました（実行中のプロセスは止めました。結果は書いていません）\n"


def test_eval_interrupt_does_not_read_a_result_file_over_the_size_limit(
    eval_setup: EvalSetup, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    def replace_then_interrupt(original: Replace, src: PathArg, dst: PathArg) -> None:
        original(src, dst)
        raise KeyboardInterrupt

    monkeypatch.setattr(dele.cli, "_RESULT_SIZE_LIMIT", 10)  # この評価が書いた result.json でも、上限を超えれば確かめない
    replace_result_with(monkeypatch, replace_then_interrupt)

    code = main(eval_args(eval_setup, "--gate", "G2"), eval_context=eval_setup.context())

    assert code == 130
    assert capsys.readouterr().err == "dele: 中断しました（実行中のプロセスは止めました。結果は書いていません）\n"


def test_eval_interrupt_while_printing_the_summary(
    eval_setup: EvalSetup, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    def interrupted(*_args: object, **_kwargs: object) -> NoReturn:
        raise KeyboardInterrupt

    monkeypatch.setattr(dele.cli, "format_summary", interrupted)

    code = main(eval_args(eval_setup, "--gate", "G2"), eval_context=eval_setup.context())

    assert code == 130
    assert "書き終えています" in capsys.readouterr().err
    assert json.loads((eval_setup.out / "result.json").read_text(encoding="utf-8"))["verdict"] == "pass"


@pytest.mark.parametrize("extra", [(), ("--json",)])
def test_eval_closed_stdout_keeps_the_verdict_exit_code(
    eval_setup: EvalSetup, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch, extra: tuple[str, ...]
) -> None:
    # 読み口を閉じたパイプ（`dele eval | head` の head が先に終わった、など）
    read_end, write_end = os.pipe()
    os.close(read_end)
    stdout = io.TextIOWrapper(io.BufferedWriter(io.FileIO(write_end, "w")), encoding="utf-8")
    monkeypatch.setattr(sys, "stdout", stdout)
    try:
        code = main(eval_args(eval_setup, "--gate", "G2", *extra), eval_context=eval_setup.context())

        assert code == 0
        assert capsys.readouterr().err.startswith("dele: 要約を表示できません（結果は ")
        # 終了の時の flush にあたる。標準出力を捨て先に向け直したので、残りのデータでも失敗しない
        stdout.write("more\n")
        stdout.flush()
    finally:
        try:
            stdout.close()
        except OSError:
            pass
    assert (eval_setup.out / "result.json").is_file()


def closed_pipe_stream(*, line_buffering: bool = False) -> io.TextIOWrapper:
    """読み口を閉じた本物のパイプに書くテキストのストリーム。"""
    read_end, write_end = os.pipe()
    os.close(read_end)
    return io.TextIOWrapper(io.BufferedWriter(io.FileIO(write_end, "w")), encoding="utf-8", line_buffering=line_buffering)


def close_quietly(stream: io.TextIOWrapper) -> None:
    try:
        stream.close()
    except OSError:
        pass


def test_eval_closed_stdout_and_stderr_pipes_keep_the_verdict_exit_code(
    eval_setup: EvalSetup, monkeypatch: pytest.MonkeyPatch
) -> None:
    # `dele eval ... 2>&1 | head -1` の head が先に終わった形（標準出力と標準エラーの両方が、読み口を閉じたパイプ）
    stdout = closed_pipe_stream()
    stderr = closed_pipe_stream(line_buffering=True)  # sys.stderr と同じく行単位でためる
    monkeypatch.setattr(sys, "stdout", stdout)
    monkeypatch.setattr(sys, "stderr", stderr)
    try:
        code = main(eval_args(eval_setup, "--gate", "G2"), eval_context=eval_setup.context())

        assert code == 0
        # 終了の時の flush にあたる。どちらも捨て先に向け直したので、残りのデータでも失敗しない
        for stream in (stdout, stderr):
            stream.write("more\n")
            stream.flush()
    finally:
        close_quietly(stdout)
        close_quietly(stderr)
    assert (eval_setup.out / "result.json").is_file()


def test_eval_closed_stderr_pipe_keeps_exit_code_2_in_a_real_process(isolated_env: dict[str, str], tmp_path: Path) -> None:
    # 本物のプロセスで、終了の時の stderr の flush まで通す（直す前は、抑えた失敗がそこで再び起きて終了コードが 120 になった）
    not_a_worktree = tmp_path / "not-a-worktree"
    not_a_worktree.mkdir()
    read_end, write_end = os.pipe()
    os.close(read_end)
    try:
        completed = subprocess.run(
            [sys.executable, "-m", "dele", "eval", "--candidate", str(not_a_worktree), "--target-dir", str(tmp_path / "t"), "--out", str(tmp_path / "o")],
            env=isolated_env,
            cwd=tmp_path,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=write_end,
            check=False,
            timeout=120,
        )
    finally:
        os.close(write_end)

    assert completed.returncode == 2


class _BrokenStream(io.StringIO):
    def write(self, s: str) -> int:
        raise OSError("閉じている")


def test_eval_closed_stderr_keeps_the_exit_codes(eval_setup: EvalSetup, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "stderr", _BrokenStream())
    eval_setup.out.mkdir()
    (eval_setup.out / "old.txt").write_text("x", encoding="utf-8", newline="\n")

    assert main(eval_args(eval_setup), eval_context=eval_setup.context()) == 2  # 設定の誤り

    def broken(*_args: object, **_kwargs: object) -> NoReturn:
        raise RuntimeError("壊れた")

    monkeypatch.setattr(dele.evaluator.run, "_environment", broken)
    other = eval_args(eval_setup, "--gate", "G2")
    other[other.index("--out") + 1] = str(eval_setup.root / "out-2")

    assert main(other, eval_context=eval_setup.context()) == 3  # 想定外の例外（トレースバックも書けない）


class _InterruptedStream(io.StringIO):
    def write(self, s: str) -> int:
        raise KeyboardInterrupt  # 中断の知らせを書いている最中の、2 度目の Ctrl+C


@pytest.mark.parametrize("stderr", [None, _InterruptedStream()], ids=["missing", "second-ctrl-c"])
def test_eval_stderr_problems_keep_the_exit_codes(
    eval_setup: EvalSetup, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch, stderr: io.StringIO | None
) -> None:
    def interrupted(*_args: object, **_kwargs: object) -> NoReturn:
        raise KeyboardInterrupt

    monkeypatch.setattr(dele.cli, "evaluate", interrupted)
    monkeypatch.setattr(sys, "stderr", stderr)

    assert main(eval_args(eval_setup, "--gate", "G2"), eval_context=eval_setup.context()) == 130
    assert capsys.readouterr().out == ""  # 標準エラーが無くても、標準出力には書かない


@pytest.mark.parametrize("value", ["", "a" * 63, "x" * 64, "a" * 65])
def test_eval_rejects_invalid_receipt(
    eval_setup: EvalSetup, monkeypatch: pytest.MonkeyPatch, value: str,
) -> None:
    monkeypatch.setattr(sys, "stdin", io.StringIO(value))
    assert main(eval_args(eval_setup, "--receipt-stdin"), eval_context=eval_setup.context()) == 2
    assert not (eval_setup.out / "result.json").exists()


def test_eval_returns_receipt_in_result_only(
    eval_setup: EvalSetup, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    value = "1f" * 32
    monkeypatch.setattr(sys, "stdin", io.StringIO(value))
    assert main(eval_args(eval_setup, "--gate", "G2", "--receipt-stdin"), eval_context=eval_setup.context()) == 0
    assert json.loads((eval_setup.out / "result.json").read_bytes())["receipt"] == value
    assert value not in capsys.readouterr().out
    assert all(value.encode() not in log.read_bytes() for log in (eval_setup.out / "logs").iterdir())


@pytest.mark.parametrize("internal", [True, False])
def test_real_preflight_records_a_stop_only_for_the_requesting_controller(
    eval_setup: EvalSetup, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], internal: bool,
) -> None:
    # 既定の入口を通す。試験用のチェックアウトの所在と、そこから起動したことだけを代替する。
    context = eval_setup.context()
    monkeypatch.setattr(dele.cli, "default_eval_context", lambda: context)

    def check_source(evaluator: object) -> None:
        assert evaluator == context.evaluator

    monkeypatch.setattr(dele.cli, "check_loop_source", check_source)
    (eval_setup.candidate.parent / "fav.toml").write_bytes(b"")
    value = "2a" * 32
    monkeypatch.setattr(sys, "stdin", io.StringIO(value))
    args = eval_args(eval_setup, "--gate", "G3", *(["--receipt-stdin"] if internal else []))
    assert main(args) == 3
    streams = capsys.readouterr()
    assert not streams.out and "fav.toml" in streams.err and value not in streams.err
    assert not eval_setup.scenario.calls()
    assert not (eval_setup.out / "result.json").exists()
    assert not (eval_setup.out / "progress.json").exists()
    stop = eval_setup.out / "resource-stop.json"
    if internal:
        record = json.loads(stop.read_bytes())
        assert record["receipt"] == value and record["schema"] == "dele.eval.stop/1"
        assert record["code"] == "settings" and record["cause"] == "environment"
        assert "fav.toml" in record["detail"] and str(eval_setup.root) not in record["detail"]
    else:
        assert not stop.exists()
