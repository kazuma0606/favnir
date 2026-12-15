"""判定の規則（spec 決めること 4、v0.2.1 の spec 決めること 3）。"""

import pytest

from dele.evaluator.model import GateId, GateResult, GateStatus, Verdict, verdict_of


def gates(*statuses: GateStatus) -> list[GateResult]:
    return [
        GateResult(id=GateId(f"G{number}"), status=status, seconds=0.0, reason=None, steps=(), details={})
        for number, status in enumerate(statuses, start=1)
    ]


@pytest.mark.parametrize(
    ("statuses", "verdict"),
    [
        # 確かめていないゲート（skipped）を pass に紛れさせない
        ((GateStatus.PASS, GateStatus.SKIPPED), Verdict.ERROR),
        ((GateStatus.FAIL, GateStatus.SKIPPED), Verdict.FAIL),
        ((GateStatus.ERROR, GateStatus.SKIPPED), Verdict.ERROR),
        # 既知の失敗は pass のまま（unverified_gates に入る）
        ((GateStatus.PASS, GateStatus.KNOWN_FAILURE), Verdict.PASS),
        ((GateStatus.ERROR, GateStatus.FAIL), Verdict.FAIL),
    ],
)
def test_verdict(statuses: tuple[GateStatus, ...], verdict: Verdict) -> None:
    assert verdict_of(gates(*statuses)) is verdict
