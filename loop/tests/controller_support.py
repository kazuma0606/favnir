"""制御ループの試験用の基準、別の評価器のコミット、初期化済みストア。"""

from collections.abc import Mapping
from dataclasses import dataclass, replace
from pathlib import Path

from support import REPO_FILES, EvalSetup, FakeScenario, GitHelper, baseline_toml, cargo_test_result
from worker_support import PATCH

from dele import __version__
from dele.config import load_config
from dele.controller.result import Evaluation
from dele.controller.task import ROADMAP, TASK_KEY, TITLE, Control
from dele.evaluator.run import evaluate, exit_code_of, prepare, write_result
from dele.evaluator.workspace import evaluator_at
from dele.resources.budget import START_BYTES, Budget
from dele.state.init import init_store
from dele.state.location import StateLocation, default_state_context
from dele.state.machine import AttemptRecord, make_event
from dele.state.model import EventKind as K, Ids
from dele.state.store import StateWriter
from dele.worker import WorkerRequest, WorkerResponse

CONTEXT = default_state_context()


@dataclass(frozen=True)
class Experiment:
    control: Control
    location: StateLocation


def ample_budget(state: Path, git_dir: Path) -> Budget:
    return Budget(state, git_dir, available=lambda _: START_BYTES)


def experiment(tmp_path: Path, git: GitHelper, *, files: Mapping[str, str] | None = None) -> Experiment:
    root = git.init_repo(tmp_path / "repo", {
        **REPO_FILES,
        ROADMAP: f"# ロードマップ\n\n## {TITLE}\n\nパッケージ数が 645 より減る\n\n## 次の版\n",
        "a.txt": "before\n",
        "fav/Cargo.toml": '[package]\nname = "fav"\nversion = "1.0.0"\nedition = "2024"\n',
        **(files or {}),
    })
    base = git.run("rev-parse", "HEAD", cwd=root).strip()
    (root / ROADMAP).write_bytes(b"not the source of the task\n")
    git.run("commit", "-qam", "evaluator", cwd=root)
    config = load_config(state_dir=str(tmp_path / "state"), config_path=None)
    location = init_store(config, CONTEXT).location
    control = Control.pin(location, evaluator_at(root), base)

    return Experiment(replace(control, new_budget=ample_budget), location)


class PatchWorker:
    name = "test"

    def __init__(self, patch: bytes = PATCH):
        self.patch = patch

    def generate(self, request: WorkerRequest, *, timeout_seconds: float) -> WorkerResponse:
        return WorkerResponse(self.patch.decode())


def start(writer: StateWriter, control: Control) -> AttemptRecord:
    model = writer.model
    writer.append(make_event(model, K.RUN_STARTED, Ids("run-1"), {
        "base_commit": control.base, "evaluator_commit": control.commit, "roadmap": ROADMAP, "dele_version": __version__,
    }))
    task = Ids("run-1", "task-1")
    writer.append(make_event(model, K.TASK_ADDED, task, {"key": TASK_KEY, "title": TITLE}))
    writer.append(make_event(model, K.TASK_STARTED, task, {}))
    writer.append(make_event(model, K.ATTEMPT_STARTED, Ids("run-1", "task-1", "att-1"), {"number": 1}))
    return model.attempts["att-1"]


def simulate(
    control: Control, job: Evaluation, *, failing: str | None = None, build_error: bool = False,
) -> tuple[int, bytes]:
    tools = FakeScenario.all_pass(job.area / "fake.json", job.candidate)
    if build_error:
        tools.set("cargo:build", exit=101, stderr="error: DELE build_error\n")
    if failing is not None:
        output = f"test {failing} ... FAILED\n" + cargo_test_result(2, failed=1)
        tools.set("cargo:test_run", output=output, exit=101)
    setup = EvalSetup(job.area, control.evaluator.root, job.candidate, job.target, job.out, tools, dict(control.repo.env))
    baseline = baseline_toml(known_failures={"G4": "skip"}).replace("0123456789abcdef0123456789abcdef01234567", control.base)
    context = setup.context(baseline_text=baseline)
    result = evaluate(prepare(setup.options(), context), context)
    write_result(replace(result, receipt=job.receipt), job.out)
    return exit_code_of(result), b"evaluation"
