"""偽の Worker の途中でこの試験の子だけを強制終了し、書き手の解放処理も通さない。"""

import os
import sys
from pathlib import Path

from worker_support import REQUEST

from dele.config import load_config
from dele.evaluator.workspace import evaluator_at
from dele.state.location import default_state_context, open_location
from dele.state.store import StateWriter
from dele.worker import FakeWorker, WorkerCrash, prepare_candidate


def main() -> None:
    context = default_state_context()
    location = open_location(load_config(state_dir=sys.argv[1], config_path=None), context)
    evaluator = evaluator_at(Path(sys.argv[2]))
    with StateWriter.open(location, context) as writer:
        try:
            with prepare_candidate(writer, "att-1", FakeWorker("crash"), REQUEST, timeout_seconds=1, evaluator=evaluator):
                raise AssertionError("中断しませんでした")
        except WorkerCrash:
            os._exit(42)


if __name__ == "__main__":
    main()
