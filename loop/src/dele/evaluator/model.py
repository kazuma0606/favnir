"""評価の結果の型と、JSON への変換。

ゲートの状態と判定の規則（spec 決めること 4）:

- どれかのゲートが ``fail`` なら判定は ``fail``
- そうでなく、どれかが ``error`` か ``skipped`` なら ``error``（評価器が判断できない。ADR-003 §7）
- それ以外は ``pass``

``skipped`` は、前提のゲート（G5・G6 にとっての G1）が ``fail`` か ``error`` のときだけ起きる（G1 は既知の失敗にできない）ので、
判定は既に ``fail`` か ``error`` になっている。それでも ``skipped`` を ``pass`` に数えないのは、前提のゲートの扱いを将来変えたときに、
確かめていないゲートが ``pass`` に紛れないようにするため（v0.2.1 の spec 決めること 3）。
"""

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum

type JsonValue = None | bool | int | float | str | list[JsonValue] | dict[str, JsonValue]
type JsonObject = dict[str, JsonValue]

SCHEMA = "dele.eval/1"


class GateId(StrEnum):
    """必須ゲート（ADR-003 §4）。"""

    G1 = "G1"
    G2 = "G2"
    G3 = "G3"
    G4 = "G4"
    G5 = "G5"
    G6 = "G6"
    G7 = "G7"
    G8 = "G8"


ALL_GATES: tuple[GateId, ...] = tuple(GateId)


class GateStatus(StrEnum):
    """ゲートの状態。"""

    PASS = "pass"
    FAIL = "fail"
    ERROR = "error"
    SKIPPED = "skipped"
    KNOWN_FAILURE = "known_failure"


class Verdict(StrEnum):
    """評価全体の判定。"""

    PASS = "pass"
    FAIL = "fail"
    ERROR = "error"


@dataclass(frozen=True)
class StepResult:
    """1 つのコマンドの実行結果。``argv`` と ``cwd`` は表示用（絶対パスを置き換えたもの）。"""

    name: str
    argv: tuple[str, ...]
    cwd: str
    exit_code: int | None
    seconds: float
    timed_out: bool
    error: str | None
    log: str

    @property
    def ok(self) -> bool:
        """起動でき、時間内に終わり、終了コードが 0。"""
        return self.error is None and not self.timed_out and self.exit_code == 0

    def to_json(self) -> JsonObject:
        return {
            "name": self.name,
            "argv": list(self.argv),
            "cwd": self.cwd,
            "exit_code": self.exit_code,
            "seconds": round(self.seconds, 1),
            "timed_out": self.timed_out,
            "error": self.error,
            "log": self.log,
        }


@dataclass(frozen=True)
class GateResult:
    """1 つのゲートの結果。"""

    id: GateId
    status: GateStatus
    seconds: float
    reason: str | None
    steps: tuple[StepResult, ...]
    details: JsonObject

    def to_json(self) -> JsonObject:
        return {
            "id": self.id.value,
            "status": self.status.value,
            "seconds": round(self.seconds, 1),
            "reason": self.reason,
            "details": self.details,
            "steps": [step.to_json() for step in self.steps],
        }


def verdict_of(gates: Iterable[GateResult]) -> Verdict:
    """ゲートの状態から判定を決める。"""
    statuses = {gate.status for gate in gates}
    if GateStatus.FAIL in statuses:
        return Verdict.FAIL
    if GateStatus.ERROR in statuses or GateStatus.SKIPPED in statuses:
        return Verdict.ERROR
    return Verdict.PASS


def is_complete(gates: Sequence[GateResult]) -> bool:
    """G1〜G8 のすべてが ``pass``、``fail``、``known_failure`` のどれかになったか。"""
    decided = {GateStatus.PASS, GateStatus.FAIL, GateStatus.KNOWN_FAILURE}
    by_id = {gate.id: gate.status for gate in gates}
    return all(by_id.get(gate) in decided for gate in ALL_GATES)


@dataclass(frozen=True)
class EvalResult:
    """評価全体の結果。``to_json`` が ``result.json`` の中身になる（spec §7）。"""

    dele_version: str
    run_id: str
    started_at: str
    finished_at: str
    requested_gates: tuple[GateId, ...]
    paths: Mapping[str, str]
    evaluator: JsonObject
    candidate: JsonObject
    environment: JsonObject
    gates: tuple[GateResult, ...]
    metrics: JsonObject
    receipt: str | None = None

    @property
    def verdict(self) -> Verdict:
        return verdict_of(self.gates)

    @property
    def complete(self) -> bool:
        return is_complete(self.gates)

    @property
    def unverified(self) -> tuple[GateId, ...]:
        """既知の失敗として実行しなかったゲート。判定が ``pass`` でも、これらは確かめていない。"""
        return tuple(gate.id for gate in self.gates if gate.status is GateStatus.KNOWN_FAILURE)

    def to_json(self) -> JsonObject:
        return {
            "schema": SCHEMA,
            **({"receipt": self.receipt} if self.receipt is not None else {}),
            "dele_version": self.dele_version,
            "run_id": self.run_id,
            "started_at": self.started_at,
            "finished_at": self.finished_at,
            "verdict": self.verdict.value,
            "complete": self.complete,
            "unverified_gates": [gate.value for gate in self.unverified],
            "requested_gates": [gate.value for gate in self.requested_gates],
            "paths": dict(self.paths),
            "evaluator": self.evaluator,
            "candidate": self.candidate,
            "environment": self.environment,
            "gates": [gate.to_json() for gate in self.gates],
            "metrics": self.metrics,
        }
