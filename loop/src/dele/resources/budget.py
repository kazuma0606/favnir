"""制御側が測る実行全体の予算。候補の出力からは取り込まない。"""

import shutil
import sys
import time
from collections.abc import Callable
from pathlib import Path

from dele.evaluator.model import JsonObject
from dele.resources import MEMORY_POLL_MS

START_BYTES = 30 * 10**9
ABORT_BYTES = 15 * 10**9
MEMORY_BYTES = 12 * 2**30
RUN_SECONDS = 6 * 3600
MAX_FAILURES = 2
POLL_SECONDS = 0.25


class ResourceStop(Exception):
    """不合格に数えない停止。detail には制御側の公開できる値だけを入れる。"""

    def __init__(self, code: str, detail: str, *, limit: bool = False) -> None:
        super().__init__(detail)
        self.code = code
        self.limit = limit


def _free(path: Path) -> int:
    return shutil.disk_usage(path).free


def policy() -> JsonObject:
    return {
        "start_bytes": START_BYTES, "abort_bytes": ABORT_BYTES, "memory_bytes": MEMORY_BYTES,
        "memory_method": "job_commit" if sys.platform == "win32" else "rss_sum",
        "poll_seconds": POLL_SECONDS, "memory_poll_ms": MEMORY_POLL_MS,
        "run_seconds": RUN_SECONDS, "max_attempts": MAX_FAILURES + 1,
    }


class Budget:
    def __init__(
        self, state: Path, git: Path, *,
        available: Callable[[Path], int] = _free, clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._volumes = {"state": state, "git": git}
        self._available = available
        self._clock = clock
        self._started = clock()
        self._minimum: dict[str, int] = {}
        self._sample: dict[str, int | None] = {}
        self.peak_bytes = 0

    @property
    def remaining(self) -> float:
        return max(0.0, RUN_SECONDS - (self._clock() - self._started))

    def observe(self) -> None:
        """確定済みの判定を変えずに、片付けの前にも空きを測れるようにする。"""
        for name, path in self._volumes.items():
            try:
                size = self._available(path)
            except OSError:
                self._sample[name] = None
            else:
                self._sample[name] = size
                self._minimum[name] = min(size, self._minimum.get(name, size))

    def check(self, *, start: bool = False) -> None:
        minimum = START_BYTES if start else ABORT_BYTES
        self.observe()
        for name, size in self._sample.items():
            if size is None:
                raise ResourceStop("disk_read", f"{name} の空き容量を確認できません")
        if self.remaining <= 0:
            raise ResourceStop("time", f"実行が上限の {RUN_SECONDS} 秒に達しました", limit=True)
        for name, size in self._sample.items():
            if size is not None and size < minimum:
                raise ResourceStop("disk", f"{name} の空き {size} バイトが {minimum} バイトを下回りました", limit=True)

    def snapshot(self) -> JsonObject:
        return {
            **policy(), "remaining_seconds": round(self.remaining, 3),
            "free_bytes": {**self._sample}, "minimum_bytes": {**self._minimum},
            "peak_memory_bytes": self.peak_bytes,
        }
