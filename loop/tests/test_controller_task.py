"""タスクは基準、実行するコードは別の変更のないチェックアウトから取る。"""

from dataclasses import replace
from pathlib import Path

import pytest
from controller_support import experiment
from support import BASELINE_NAMES_PATH, GitHelper

from dele import __version__
from dele.controller.task import ROADMAP, TITLE, Control
from dele.errors import ConfigError
from dele.state.machine import RunRecord


def test_task_reads_only_target_section_at_base(tmp_path: Path, git_helper: GitHelper) -> None:
    control = experiment(tmp_path, git_helper).control
    assert control.request().files == (ROADMAP,)
    message = control.request().messages[-1].content
    assert control.base != control.commit and TITLE in message and "次の版" not in message
    with pytest.raises(ConfigError, match="完了条件"):
        replace(control, base=control.commit).request()


@pytest.mark.parametrize("relative", ["untracked", "a.txt"])
def test_dirty_checkout_stops_both_start_and_recheck(tmp_path: Path, git_helper: GitHelper, relative: str) -> None:
    env = experiment(tmp_path, git_helper)
    control = env.control
    run = RunRecord("run-1", control.base, ROADMAP, __version__, control.commit, "now")
    control.check(run)
    for changed in (replace(run, base_commit=control.commit), replace(run, dele_version="older"),
                    replace(run, evaluator_commit=control.base)):
        with pytest.raises(ConfigError, match="固定"):
            control.check(changed)
    (control.evaluator.root / relative).write_bytes(b"dirty")
    with pytest.raises(ConfigError, match="未コミット"):
        Control.pin(env.location, control.evaluator, control.base)
    with pytest.raises(ConfigError, match="未コミット"):
        control.check(run)



@pytest.mark.parametrize("hide", ["--assume-unchanged", "--skip-worktree"])
def test_hidden_change_to_evaluation_input_is_not_clean(
    tmp_path: Path, git_helper: GitHelper, hide: str,
) -> None:
    env = experiment(tmp_path, git_helper)
    c = env.control
    root = c.evaluator.root
    git_helper.run("update-index", hide, BASELINE_NAMES_PATH, cwd=root)
    index = (root / ".git" / "index").read_bytes()
    (root / BASELINE_NAMES_PATH).write_bytes(b"other::test\n")
    assert not git_helper.run("--no-optional-locks", "status", "--porcelain", cwd=root)
    with pytest.raises(ConfigError, match="未コミット"):
        Control.pin(env.location, c.evaluator, c.base)
    assert (root / ".git" / "index").read_bytes() == index
