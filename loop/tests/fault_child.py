"""中断と再開をそれぞれ別の Python プロセスで実行する。引数は試験の親だけが与える。"""

import os
import sys
import threading
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from controller_support import ample_budget
from process_support import WAIT_FOR_KILL

from dele import cli
from dele.controller import evaluate
from dele.controller.task import Control
from dele.evaluator.workspace import evaluator_at
from dele.resources.process import command
from dele.state.location import StateLocation
from dele.worker import FakeWorker, WorkerCrash, WorkerRequest, WorkerResponse


def exit_on_disconnect() -> None:
    os.read(sys.stdin.fileno(), 1)
    os._exit(77)


class LiveCrashWorker(FakeWorker):
    def generate(self, request: WorkerRequest, *, timeout_seconds: float) -> WorkerResponse:
        try:
            return super().generate(request, timeout_seconds=timeout_seconds)
        except WorkerCrash:
            # open の worker と書き手の排他を保持したまま、監視下で子と孫を動かす。
            if sys.platform == "win32":
                threading.Thread(target=exit_on_disconnect, daemon=True).start()
            command([sys.executable, "-I", "-c", WAIT_FOR_KILL],
                    cwd=Path.cwd(), env=os.environ, timeout=45)
            raise AssertionError("書き手の強制終了前にコマンドが終了しました")


def main() -> int:
    state, repo, base, action = sys.argv[1:]
    args = ["run", "--scenario", "crash"] if action == "crash" else ["resume", action]

    def control(location: StateLocation) -> Control:
        return replace(Control.pin(location, evaluator_at(Path(repo)), base), new_budget=ample_budget)

    with (
        patch.object(cli, "default_control", control),
        patch.object(cli, "FakeWorker", LiveCrashWorker),
        patch.object(evaluate, "invoke", side_effect=AssertionError("中断した試行を評価しました")),
    ):
        return cli.main(["--state-dir", state, *args, "--json"])


if __name__ == "__main__":
    raise SystemExit(main())
