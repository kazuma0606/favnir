"""評価の表示専用。候補も書けるので、既存のファイルを読み込んだり判定に使ったりしない。"""

import json
import os
import secrets
from contextlib import suppress
from datetime import UTC, datetime
from pathlib import Path
from typing import TypedDict

from dele.evaluator.model import GateId, GateStatus


class _Gate(TypedDict):
    id: str
    status: str
    started_at: str | None
    finished_at: str | None


class GateProgress:
    def __init__(self, out: Path, run_id: str, gates: tuple[GateId, ...]) -> None:
        self.out = out
        self.run_id = run_id
        self.gates = {gate: _Gate(id=gate.value, status="pending", started_at=None, finished_at=None) for gate in gates}

    def start(self, gate: GateId) -> None:
        now = datetime.now(UTC).isoformat(timespec="milliseconds")
        self.gates[gate].update(status="running", started_at=now)
        self._write(gate.value, now)

    def finish(self, gate: GateId, status: GateStatus | None) -> None:
        now = datetime.now(UTC).isoformat(timespec="milliseconds")
        self.gates[gate].update(status=status.value if status else "interrupted", finished_at=now)
        self._write(None, now)

    def _write(self, current: str | None, now: str) -> None:
        # 途中の JSON を見せず、表示先のロックや破損でゲートを止めない。
        try:
            if self.out.is_symlink() or self.out.is_junction():
                return
            body = json.dumps({
                "schema": "dele.eval.progress/1", "eval_run_id": self.run_id, "updated_at": now,
                "current_gate": current, "gates": list(self.gates.values()),
            }, ensure_ascii=False, indent=2) + "\n"
            tmp = self.out / f".progress-{secrets.token_hex(12)}.tmp"
            stream = tmp.open("x", encoding="utf-8", newline="\n")
            try:
                with stream:
                    stream.write(body)
                os.replace(tmp, self.out / "progress.json")
            except BaseException:
                with suppress(OSError):
                    tmp.unlink(missing_ok=True)
                raise
        except OSError:
            return
