"""テストの補助（pytest の ``pythonpath`` で import できる。テストとしては集めない）。

- :class:`GitHelper`: 開発者の git の設定から隔離した git で、一時的なリポジトリと linked worktree を作る
- :class:`FakeScenario`: 偽の cargo、fav、wasm-pack（``tests/fakes/fake_tool.py``）の振る舞いを決める
- :func:`replace_result_with`: result.json を書く最後の ``os.replace`` を差し替える
"""

import json
import os
import subprocess
import sys
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pytest

from dele.evaluator.baseline import load_baseline
from dele.evaluator.gates import EvalContext, Tools
from dele.evaluator.run import RESULT_FILE, EvalOptions
from dele.evaluator.workspace import evaluator_at

FAKE_TOOL = Path(__file__).resolve().parent / "fakes" / "fake_tool.py"

# git の作者と、開発者の設定（フック、fsmonitor など）に左右されないための環境変数
_GIT_IDENTITY = {
    "GIT_AUTHOR_NAME": "dele-test",
    "GIT_AUTHOR_EMAIL": "dele-test@example.invalid",
    "GIT_COMMITTER_NAME": "dele-test",
    "GIT_COMMITTER_EMAIL": "dele-test@example.invalid",
    "GIT_CONFIG_NOSYSTEM": "1",
}
_GIT_VARS_TO_REMOVE = ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR", "GIT_CEILING_DIRECTORIES")


def isolated_git_env(base: Mapping[str, str], global_config: Path) -> dict[str, str]:
    """``base`` に、隔離した git の設定を足した環境変数を返す。``global_config`` は空のファイルにする。"""
    global_config.parent.mkdir(parents=True, exist_ok=True)
    global_config.write_text("", encoding="utf-8")
    env = {key: value for key, value in base.items() if key.upper() not in _GIT_VARS_TO_REMOVE}
    env.update(_GIT_IDENTITY)
    env["GIT_CONFIG_GLOBAL"] = str(global_config)
    return env


@dataclass
class GitHelper:
    """隔離した git の実行。"""

    env: dict[str, str]

    def run(self, *args: str, cwd: Path) -> str:
        completed = subprocess.run(
            ["git", *args],
            cwd=cwd,
            env=self.env,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            check=False,
            timeout=120,
        )
        if completed.returncode != 0:
            raise AssertionError(f"git {' '.join(args)} が失敗: {completed.stderr.decode('utf-8', errors='replace')}")
        return completed.stdout.decode("utf-8")

    def init_repo(self, path: Path, files: Mapping[str, str]) -> Path:
        """``files``（/ 区切りの相対パス → 中身）を置いてコミットしたリポジトリを作る。"""
        path.mkdir(parents=True, exist_ok=True)
        self.run("init", "--quiet", "--initial-branch=main", cwd=path)
        for relative, content in files.items():
            file = path.joinpath(*relative.split("/"))
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_bytes(content.encode("utf-8"))
        self.run("add", "--all", cwd=path)
        self.run("commit", "--quiet", "-m", "initial", cwd=path)
        return path.resolve()

    def add_worktree(self, repo: Path, path: Path) -> Path:
        """``repo`` の HEAD から linked worktree を作る。"""
        self.run("worktree", "add", "--quiet", "--detach", str(path), "HEAD", cwd=repo)
        return path.resolve()


# 評価器のチェックアウトの役をする一時的なリポジトリに置くファイル
BASELINE_NAMES = ("tests::alpha", "tests::beta", "tests::gamma")
BASELINE_NAMES_PATH = "docs/dele/measurements/data/names.txt"
# 基準の無視されたテスト名（BASELINE_NAMES のうち、無視されているもの）
BASELINE_IGNORED = ("tests::gamma",)
BASELINE_IGNORED_PATH = "docs/dele/measurements/data/ignored.txt"
# 基準の .fav のテスト名（G6 の 5 つのファイル）
BASELINE_FAV_NAMES: Mapping[str, tuple[str, ...]] = {
    f"self/{name}.fav": (f"{name} one", f"{name} two") for name in ("checker", "compiler", "codegen", "lexer", "parser")
}
BASELINE_FAV_PATH = "docs/dele/measurements/data/fav.json"
REPO_FILES: Mapping[str, str] = {
    BASELINE_NAMES_PATH: "".join(f"{name}\n" for name in BASELINE_NAMES),
    BASELINE_IGNORED_PATH: "".join(f"{name}\n" for name in BASELINE_IGNORED),
    BASELINE_FAV_PATH: json.dumps({key: list(value) for key, value in BASELINE_FAV_NAMES.items()}, ensure_ascii=False),
    "fav/Cargo.lock": '[[package]]\nname = "a"\n\n[[package]]\nname = "b"\n',
    "fav/src/lint.rs": "// lint\n",
    "fav/tmp/gen.csv": "a,b\n",
    "crates/favnir-wasm/Cargo.lock": "# wasm lock\n",
    "README.md": "test repo\n",
}


type PathArg = str | os.PathLike[str]
type Replace = Callable[[PathArg, PathArg], None]


def replace_result_with(monkeypatch: pytest.MonkeyPatch, action: Callable[[Replace, PathArg, PathArg], None]) -> None:
    """``os.replace`` を、置き換え先が result.json のときだけ ``action(本来の os.replace, src, dst)`` に回す関数に差し替える。"""
    original: Replace = os.replace

    def replace(src: PathArg, dst: PathArg) -> None:
        if Path(dst).name == RESULT_FILE:
            action(original, src, dst)
        else:
            original(src, dst)

    monkeypatch.setattr(os, "replace", replace)


def baseline_toml(*, known_failures: Mapping[str, str] | None = None, review_at: str = "0.7.0", e0024: int = 2) -> str:
    """一時的なリポジトリ用の ``baseline.toml`` の中身。既知の失敗（ゲート → 理由）の見直しの時期はどれも ``review_at``。"""
    lines = [
        "[baseline]",
        'name = "test"',
        'commit = "0123456789abcdef0123456789abcdef01234567"',
        f'test_names = "{BASELINE_NAMES_PATH}"',
        f'ignored_test_names = "{BASELINE_IGNORED_PATH}"',
        f'fav_test_names = "{BASELINE_FAV_PATH}"',
        "",
        "[known_failures]",
        *(
            line
            for gate, reason in (known_failures or {}).items()
            for line in (f"[known_failures.{gate}]", f'reason = "{reason}"', f'review_at = "{review_at}"')
        ),
        "",
        "[g5.known_errors]",
        f"E0024 = {e0024}",
        "",
        "[g8]",
        'generated = ["fav/tmp/**"]',
        'known_issues = ["crates/favnir-wasm/Cargo.lock"]',
        "",
    ]
    return "\n".join(lines)


def cargo_test_result(passed: int, failed: int = 0, ignored: int = 0) -> str:
    status = "ok" if failed == 0 else "FAILED"
    return (
        f"test result: {status}. {passed} passed; {failed} failed; {ignored} ignored; "
        "0 measured; 0 filtered out; finished in 0.01s\n"
    )


def cargo_test_run(passed: int, failed: int = 0, ignored: int = 0, *, binary: str = "fav-test.exe") -> str:
    """``cargo test`` の出力（テストのバイナリ 1 個の見出しと要約の行）。"""
    return f"     Running unittests src\\main.rs (target\\debug\\deps\\{binary})\n" + cargo_test_result(passed, failed, ignored)


def fav_check_errors(count: int, code: str = "E0024") -> str:
    """既定経路の ``fav check`` の出力（診断の見出し ``count`` 個と要約の行）。"""
    return "self/compiler.fav: no errors found\n" + f"error[{code}]: x\n" * count + f"error: {count} type state mismatch(es) ({code})\n"


def list_output(names: tuple[str, ...] | list[str], *, binary: str = "fav-test.exe") -> str:
    """``cargo test -- --list`` の出力（テストのバイナリ 1 個の見出し、名前の行、最後の行）。"""
    trailer = "1 test" if len(names) == 1 else f"{len(names)} tests"
    return (
        f"     Running unittests src\\main.rs (target\\debug\\deps\\{binary})\n"
        + "".join(f"{name}: test\n" for name in names)
        + f"\n{trailer}, 0 benchmarks\n"
    )


def fav_test_output(path: str, names: tuple[str, ...] | list[str], *, failed: tuple[str, ...] = ()) -> str:
    """``fav test <path>`` の出力（各テストの行と要約の行）。``failed`` の名前は FAIL の行にする。"""
    lines = [f"{'FAIL' if name in failed else 'PASS'}  {name} ({path})  (1ms)\n" for name in names]
    failures = sum(1 for name in names if name in failed)
    status = "ok" if failures == 0 else "FAILED"
    return "".join(lines) + f"\ntest result: {status}. {len(names) - failures} passed; {failures} failed; 0 filtered; finished in 1ms\n"


@dataclass
class FakeScenario:
    """偽のツールの振る舞い。``set`` で変えてから ``tools()`` を渡す（``tools()`` が書き出す）。"""

    path: Path
    candidate: Path
    exe_name: str = "fav.exe" if sys.platform == "win32" else "fav"
    behaviors: dict[str, dict[str, Any]] = field(default_factory=dict[str, dict[str, Any]])
    probe_env: list[str] = field(default_factory=list[str])

    @classmethod
    def all_pass(cls, path: Path, candidate: Path) -> "FakeScenario":
        """全ゲートが合格する振る舞い。G5 の既定経路は E0024 が 2 件（:func:`baseline_toml` の上限と同じ）。"""
        scenario = cls(path=path, candidate=candidate)
        scenario.set("cargo:version", output="cargo 0.0.0-fake\n")
        scenario.set("cargo:test_run", output=cargo_test_run(3, ignored=1))
        scenario.set("cargo:test_list", output=list_output(BASELINE_NAMES))
        scenario.set("cargo:test_list_ignored", output=list_output(BASELINE_IGNORED))
        scenario.set("cargo:bootstrap", output="test driver::self_tests::bootstrap_full_self_hosting ... ok\n" + cargo_test_result(1))
        scenario.set("fav:check-compiler-default", exit=1, output=fav_check_errors(2))
        for fav_path, names in BASELINE_FAV_NAMES.items():
            scenario.set(f"fav:test-{Path(fav_path).stem}", output=fav_test_output(fav_path, names))
        scenario.set("wasm-pack:version", output="wasm-pack 0.0.0-fake\n")
        return scenario

    def set(self, key: str, **behavior: Any) -> None:
        self.behaviors[key] = dict(behavior)

    def save(self) -> None:
        data = {"candidate": str(self.candidate), "exe_name": self.exe_name, "behaviors": self.behaviors, "probe_env": self.probe_env}
        self.path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")

    def tools(self, *, git: tuple[str, ...] = ("git",)) -> Tools:
        self.save()

        def fake(tool: str) -> tuple[str, ...]:
            return (sys.executable, str(FAKE_TOOL), str(self.path), tool)

        return Tools(cargo=fake("cargo"), rustc=fake("rustc"), wasm_pack=fake("wasm-pack"), git=git, fav=fake("fav"))

    def calls(self) -> list[dict[str, Any]]:
        log = self.path.parent / "calls.jsonl"
        if not log.exists():
            return []
        return [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]


@dataclass
class EvalSetup:
    """評価のテストの準備一式。

    - ``repo``: 評価器のチェックアウトの役をする一時的なリポジトリ（基準のテスト名の一覧を含む）
    - ``candidate``: ``repo`` の linked worktree
    - ``target``、``out``: ``--target-dir`` と ``--out``（どちらもまだ無い）
    - ``scenario``: 偽のツールの振る舞い（全部合格で始まる）
    """

    root: Path
    repo: Path
    candidate: Path
    target: Path
    out: Path
    scenario: FakeScenario
    env: dict[str, str]

    def context(self, *, baseline_text: str | None = None, tools: Tools | None = None, cwd: Path | None = None) -> EvalContext:
        evaluator = evaluator_at(self.repo)
        return EvalContext(
            evaluator=evaluator,
            baseline=load_baseline(evaluator.root, toml_text=baseline_toml() if baseline_text is None else baseline_text),
            tools=self.scenario.tools() if tools is None else tools,
            env=self.env,
            platform=sys.platform,
            cwd=self.root if cwd is None else cwd,
            home=lambda: self.root / "home",
        )

    def options(self, **overrides: Any) -> EvalOptions:
        values: dict[str, Any] = {"candidate": str(self.candidate), "target_dir": str(self.target), "out": str(self.out)}
        values.update(overrides)
        return EvalOptions(**values)


def make_eval_setup(root: Path, git: GitHelper) -> EvalSetup:
    repo = git.init_repo(root / "repo", REPO_FILES)
    candidate = git.add_worktree(repo, root / "wt")
    scenario_dir = root / "scenario"
    scenario_dir.mkdir()
    return EvalSetup(
        root=root.resolve(),
        repo=repo,
        candidate=candidate,
        target=(root / "target").resolve(),
        out=(root / "out").resolve(),
        scenario=FakeScenario.all_pass(scenario_dir / "scenario.json", candidate),
        env=dict(git.env),
    )


def make_dir_link(link: Path, target: Path) -> None:
    """ディレクトリへのリンクを作る。Windows ではジャンクション（管理者権限も開発者モードも要らない）、その他はシンボリックリンク。"""
    if sys.platform == "win32":
        subprocess.run(
            ["cmd", "/c", "mklink", "/J", str(link), str(target)],
            check=True,
            capture_output=True,
            stdin=subprocess.DEVNULL,
        )
    else:
        link.symlink_to(target, target_is_directory=True)


def overwrite(path: Path, data: bytes) -> None:
    """既存のファイルの中身を置き換える。

    Git for Windows は worktree の ``.git`` ファイルを隠しファイルにする。Windows では隠しファイルを
    ``"wb"``（作り直し）で開くと拒否されるので、既存のファイルとして開いて書き換える。
    """
    with path.open("r+b") as file:
        file.write(data)
        file.truncate()
