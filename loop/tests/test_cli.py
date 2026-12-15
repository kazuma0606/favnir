"""``dele`` コマンドを確かめる。

多くは子プロセスで起動する。``eval`` の評価そのものは、偽のツールを渡すために同じプロセスで ``main`` を呼ぶ。

子プロセスは、日本語版 Windows の既定（cp932）を、どの OS でも再現する条件で起動する（v0.1.0 の spec §5）。

- ``-X utf8=0``: 親の環境に ``PYTHONUTF8=1`` があっても UTF-8 モードにしない
- ``PYTHONIOENCODING=cp932``: 標準入出力を cp932 にする
- ``-X warn_default_encoding -W error::EncodingWarning``: エンコーディングを省略した入出力をエラーにする
"""

import json
import platform
import shutil
import subprocess
import sys
from collections.abc import Mapping, Sequence
from typing import NoReturn
from importlib.metadata import entry_points, requires
from pathlib import Path

import pytest
from support import EvalSetup

import dele.cli
import dele.config
from dele.cli import main
from dele.config import find_repo_root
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
    assert text(result.stdout).strip() == "dele 0.2.0"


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
    assert fields["version"] == "0.2.0"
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
    default_state = Path(isolated_env["LOCALAPPDATA"]) / "dele"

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
    ],
)
def test_eval_usage_errors_exit_with_2(isolated_env: dict[str, str], tmp_path: Path, args: list[str]) -> None:
    result = run_dele(["eval", *args], env=isolated_env, cwd=tmp_path)

    assert result.returncode == 2
    assert "usage: dele eval " in text(result.stderr)
    assert not (tmp_path / "t").exists()
    assert not (tmp_path / "o").exists()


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
