"""タスクと評価器の出所を固定する。候補が持つロードマップや設定は読まない。"""

import math
import re
import tempfile
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from dele import __version__
from dele.errors import ConfigError
from dele.evaluator.baseline import WATCHED_TESTS as WATCHED_TESTS, load_baseline
from dele.evaluator.model import GateId
from dele.evaluator.run import DEFAULT_TIMEOUT_SECONDS
from dele.evaluator.workspace import Evaluator, check_loop_source, evaluator_at, evaluator_state, locate_evaluator, run_git
from dele.precheck.tree import RepoGit
from dele.resources.budget import Budget
from dele.state.location import StateLocation
from dele.state.machine import RunRecord
from dele.worker.dependencies import LOCK, MANIFEST, DependencyTask
from dele.worker.model import Message, WorkerRequest
from dele.worker.worktree import control_repo

ROADMAP = "versions/roadmap/roadmap-v110.1-v111.0.md"
TASK_KEY = "favnir/v110.1.0"
TITLE = "v110.1.0 — 参照 0 件の依存の削除"
TASK_PATH = "versions/v110-v115/v110.1.0/tasks.md"
BASE_CRATES = 645


@dataclass(frozen=True, slots=True)
class Control:
    evaluator: Evaluator
    repo: RepoGit
    base: str
    commit: str
    eval_timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS
    new_budget: Callable[[Path, Path], Budget] = Budget

    def __post_init__(self) -> None:
        if not math.isfinite(self.eval_timeout_seconds) or self.eval_timeout_seconds <= 0:
            raise ConfigError("評価の時間上限は 0 より大きい有限の秒数にしてください")

    @classmethod
    def pin(cls, location: StateLocation, evaluator: Evaluator, base: str) -> "Control":
        repo = control_repo(evaluator, location)
        if not re.fullmatch("[0-9a-f]{40}", base) or repo.resolve_commit(base) != base:
            raise ConfigError("基準のコミットが一致しません")
        commit = _clean_commit(evaluator, repo)
        return cls(evaluator, repo, base, commit)

    def check(self, run: RunRecord) -> None:
        if (run.dele_version != __version__ or run.roadmap != ROADMAP or run.base_commit != self.base
                or run.evaluator_commit != self.commit or self.commit != _clean_commit(self.evaluator, self.repo)):
            raise ConfigError("実行の版・ロードマップ・基準・評価器の固定を確認できません")

    def dependencies(self) -> DependencyTask:
        return DependencyTask.from_base(
            self.repo.blob(f"{self.base}:{MANIFEST}"), self.repo.blob(f"{self.base}:{LOCK}"), BASE_CRATES,
        )

    def task_text(self) -> str:
        text = self.repo.blob(f"{self.base}:{ROADMAP}").decode("utf-8")
        _, marker, tail = text.partition(f"\n## {TITLE}\n")
        section = tail.split("\n## ", 1)[0].strip()
        if not marker or f"パッケージ数が {BASE_CRATES} より減る" not in section:
            raise ConfigError("基準に v110.1.0 のタスクまたは完了条件がありません")
        return f"{TITLE}\n\n{section}"

    def request(self) -> WorkerRequest:
        return WorkerRequest(
            role="実装", model_id="fake", files=(ROADMAP,), num_ctx=32768, max_tokens=8192, temperature=0.0, seed=1,
            messages=(Message("system", "変更を unified diff で返す。ロードマップと各版の手順書は変更しない。"),
                      Message("user", self.task_text())),
        )


def _clean_commit(evaluator: Evaluator, repo: RepoGit) -> str:
    if evaluator_at(evaluator.root) != evaluator:
        raise ConfigError("評価器の登録が変わりました")
    commit, dirty = evaluator_state(evaluator, watched=(".",), git=repo.git, env=repo.env)
    if dirty or not re.fullmatch("[0-9a-f]{40}", commit):
        raise ConfigError("評価器のチェックアウトに未コミットの変更があるか、HEAD を確認できません")
    # 通常の status は assume-unchanged や skip-worktree の付いた変更を隠す。
    # 評価器と基準データは、HEAD から作った空の stat 情報を持つ index でも照合する。
    # Windows のチェックアウトではテキストの CRLF を LF として比較する。
    with tempfile.TemporaryDirectory(prefix="dele-evaluator-") as temp:
        env = {**repo.env, "GIT_INDEX_FILE": str(Path(temp) / "index")}
        git = (*repo.git, "-c", "core.autocrlf=input", "-c", "core.ignoreStat=false")
        run_git([*git, "read-tree", commit], cwd=evaluator.root, env=env)
        actual, changed = evaluator_state(
            evaluator, watched=("loop", "docs/dele/measurements/data"), git=git, env=env,
        )
        if actual != commit or changed:
            raise ConfigError("評価器または基準データに未コミットの変更があります")
    return commit


def default_control(location: StateLocation) -> Control:
    evaluator = locate_evaluator()
    check_loop_source(evaluator)
    baseline = load_baseline(evaluator.root)
    if set(baseline.known_failures) != {GateId.G4} or not set(WATCHED_TESTS) <= baseline.test_names:
        raise ConfigError("G4 の未検証または監視するテスト名が ADR-006 と一致しません")
    return Control.pin(location, evaluator, baseline.commit)
