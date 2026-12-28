"""試験用の子。SQLite の確定前に終了し、コンテキストの後片付けも実行しない。"""

import os
import sys
from pathlib import Path

from controller_support import CONTEXT, PatchWorker

from dele.config import load_config
from dele.controller.evaluate import check_candidate
from dele.controller.publish import save_candidate
from dele.controller.task import Control
from dele.evaluator.workspace import evaluator_at
from dele.state.location import open_location
from dele.state.model import StepKind, StepState
from dele.state.steps import record_step
from dele.state.store import StateWriter, WriterHooks
from dele.worker import PreparedCandidate, prepare_candidate


def main() -> None:
    state, repo, base, when = sys.argv[1:]
    config = load_config(state_dir=state, config_path=None)
    location = open_location(config, CONTEXT)
    control = Control.pin(location, evaluator_at(Path(repo)), base)

    def before_commit() -> None:
        previous = writer.model.latest_step("att-1")
        if not previous:
            return
        if when == "before" and previous.kind == StepKind.EVALUATE and previous.state == StepState.SUCCEEDED:
            os._exit(43)
        if when == "after" and previous.kind == StepKind.COMMIT and previous.state == StepState.OPEN:
            os._exit(44)

    with StateWriter.open(location, CONTEXT, WriterHooks(before_commit=before_commit)) as writer:
        attempt = writer.model.attempts["att-1"]
        with prepare_candidate(writer, attempt.attempt_id, PatchWorker(), control.request(),
                               evaluator=control.evaluator, timeout_seconds=1) as ready:
            assert isinstance(ready, PreparedCandidate)
            assert check_candidate(writer, attempt, control, ready)
            # ここで試すのは Git の保存と DB の確定の境界。cargo は実行しない。
            with record_step(writer, attempt, StepKind.EVALUATE, {"tree": ready.tree}) as step:
                step.summary = {"verdict": "pass", "tree": ready.tree, "crates": 2, "target_fresh": True}
            save_candidate(writer, attempt, control)


if __name__ == "__main__":
    main()
