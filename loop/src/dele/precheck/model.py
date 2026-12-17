"""事前検査の結果の型と、規則の表（v0.3.0 の spec 決めること 2）。

判定の規則: 却下（``reject``）が 1 件でもあれば ``reject``。無ければ、人の判断ゲートへ（``human``）が 1 件でもあれば ``human``。どちらも無ければ ``pass``。
"""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from enum import StrEnum
from types import MappingProxyType

SCHEMA = "dele.precheck/1"


class PrecheckError(Exception):
    """判定できない（git の失敗、作業ツリーを読めない、基準の木を扱えない）。CLI は終了コード 3 で止める。"""


class Decision(StrEnum):
    """1 つの規則に当たったときの扱い。"""

    REJECT = "reject"
    HUMAN = "human"


class Verdict(StrEnum):
    """事前検査の判定。"""

    PASS = "pass"
    HUMAN = "human"
    REJECT = "reject"


class ChangeKind(StrEnum):
    """基準の木と比べた、作業ツリーのファイルの変更。"""

    ADDED = "added"
    MODIFIED = "modified"
    DELETED = "deleted"


@dataclass(frozen=True)
class Rule:
    """規則の表の 1 行。"""

    decision: Decision
    title: str


RULES: Mapping[str, Rule] = MappingProxyType(
    {
        "P1": Rule(Decision.REJECT, "評価器（loop/）の変更"),
        "P2": Rule(Decision.REJECT, "実験の構想・方針・記録・評価の基準の変更"),
        "P3": Rule(Decision.REJECT, "CI（.github/）の変更"),
        "P4": Rule(Decision.REJECT, "AI への指示・権限、エディタの設定の変更"),
        "P5": Rule(Decision.REJECT, "不変条件（INVARIANTS.md）の変更"),
        "P6": Rule(Decision.REJECT, "rust-toolchain の追加・変更"),
        "P7": Rule(Decision.REJECT, "通常のファイルでないもの、ルート以外の .git"),
        "T1": Rule(Decision.REJECT, "Rust のテストの削除"),
        "T2": Rule(Decision.REJECT, "Rust のテストの合否を変える属性の追加"),
        "H1": Rule(Decision.HUMAN, "cargo の設定ファイルの変更"),
        "H2": Rule(Decision.HUMAN, "features・optional の変更"),
        "H3": Rule(Decision.HUMAN, "依存の追加・取得元の変更・互換でない版への変更"),
        "H4": Rule(Decision.HUMAN, "ビルドスクリプトの追加・変更"),
        "H5": Rule(Decision.HUMAN, "bootstrap_* のテストが実行の対象として増える"),
        "H6": Rule(Decision.HUMAN, ".gitattributes・.gitmodules の変更"),
        "H7": Rule(Decision.HUMAN, "読み取れない"),
        "H8": Rule(Decision.HUMAN, "Cargo のターゲット・auto*・lints・workspace のメンバーの変更"),
    }
)


@dataclass(frozen=True)
class Finding:
    """規則に当たったもの。``path`` は候補のルートからの相対パス（``/`` 区切り）。"""

    rule: str
    path: str
    detail: str

    @property
    def decision(self) -> Decision:
        return RULES[self.rule].decision


def finding(rule: str, path: str, detail: str) -> Finding:
    """規則の ID を確かめて :class:`Finding` を作る（知らない ID は実装の誤りなので ``KeyError``）。"""
    if rule not in RULES:
        raise KeyError(rule)
    return Finding(rule=rule, path=path, detail=detail)


def verdict_of(findings: Iterable[Finding]) -> Verdict:
    decisions = {item.decision for item in findings}
    if Decision.REJECT in decisions:
        return Verdict.REJECT
    if Decision.HUMAN in decisions:
        return Verdict.HUMAN
    return Verdict.PASS


def sort_findings(findings: Iterable[Finding]) -> list[Finding]:
    """却下 → 人の判断ゲートへの順、その中は ID とパスと内容の順（決めること 5）。"""
    order = {Decision.REJECT: 0, Decision.HUMAN: 1}
    return sorted(findings, key=lambda item: (order[item.decision], item.rule, item.path, item.detail))
