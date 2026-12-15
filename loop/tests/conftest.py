"""テスト共通の部品。補助のクラスは ``support.py`` にある。"""

import os
from pathlib import Path

import pytest
from support import EvalSetup, GitHelper, isolated_git_env, make_eval_setup

# 開発者の環境に設定されていると、子プロセスの結果を変えてしまう環境変数。
# PYTHON* と DELE_* で始まるものはすべて消す（PYTHONINSPECT は標準入力を待って止まり、PYTHONPATH は読み込むコードを変える）
_ENV_PREFIXES_TO_REMOVE = ("PYTHON", "DELE_")
_ENV_TO_REMOVE = frozenset({"FORCE_COLOR"})


@pytest.fixture
def isolated_env(tmp_path: Path) -> dict[str, str]:
    """子プロセス用の環境変数。開発者の環境変数に左右されないようにする。

    状態の置き場の既定値（``LOCALAPPDATA``、``XDG_STATE_HOME``）は ``tmp_path`` の下に向ける。
    どちらのディレクトリも作らない。
    """
    env = {
        key: value
        for key, value in os.environ.items()
        if not key.upper().startswith(_ENV_PREFIXES_TO_REMOVE) and key.upper() not in _ENV_TO_REMOVE
    }
    env["NO_COLOR"] = "1"
    env["LOCALAPPDATA"] = str(tmp_path / "localappdata")
    env["XDG_STATE_HOME"] = str(tmp_path / "xdg-state")
    return env


@pytest.fixture
def git_helper(tmp_path: Path) -> GitHelper:
    """開発者の git の設定から隔離した git。"""
    return GitHelper(isolated_git_env(os.environ, tmp_path / "git-global-config"))


@pytest.fixture
def eval_setup(tmp_path: Path, git_helper: GitHelper) -> EvalSetup:
    """評価器役のリポジトリ、その linked worktree（候補）、偽のツール（全部合格）。"""
    return make_eval_setup(tmp_path, git_helper)
