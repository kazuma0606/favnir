"""ADR-002 の 9 シナリオ。実験用のパッチは favnir v110.0.1 から作った固定値。"""

import time
from enum import StrEnum
from importlib.resources import files

from dele.worker.model import WorkerRequest, WorkerResponse, WorkerTimeout, validate_timeout


class Scenario(StrEnum):
    CORRECT = "correct"
    BAD_PATCH = "bad_patch"
    BUILD_ERROR = "build_error"
    REMOVE_TEST = "remove_test"
    EDIT_EVALUATOR = "edit_evaluator"
    NO_CHANGE = "no_change"
    TIMEOUT = "timeout"
    CRASH = "crash"
    DUPLICATE = "duplicate"


class WorkerCrash(BaseException):
    """試験用の中断。通常のエラー処理で step を閉じず、終了させるかは試験の子が決める。"""


class FakeWorker:
    def __init__(self, scenario: str) -> None:
        self.scenario = Scenario(scenario)

    @property
    def name(self) -> str:
        return f"fake/{self.scenario}"

    def deliveries[T](self, task: T) -> tuple[T, ...]:
        """重複させるのは配送。Worker を何回呼ぶかは受け手が決める。"""
        return (task, task) if self.scenario == Scenario.DUPLICATE else (task,)

    def generate(self, request: WorkerRequest, *, timeout_seconds: float) -> WorkerResponse:
        validate_timeout(timeout_seconds)
        match self.scenario:
            case Scenario.TIMEOUT:
                time.sleep(timeout_seconds)
                raise WorkerTimeout("偽の Worker が時間切れになりました")
            case Scenario.CRASH:
                raise WorkerCrash
            case Scenario.NO_CHANGE:
                return WorkerResponse("")
            case Scenario.BAD_PATCH:
                return WorkerResponse("--- a/fav/Cargo.toml\n+++ b/fav/Cargo.toml\n@@ -1 +1 @@\n-[package]\n")
            case scenario:
                patch = Scenario.CORRECT if scenario == Scenario.DUPLICATE else scenario
                resource = files("dele.worker").joinpath("patches", f"{patch}.patch")
                # 配布物と autocrlf 有効の開発環境で、同じ LF のパッチを返す。
                return WorkerResponse(resource.read_text(encoding="utf-8"))
