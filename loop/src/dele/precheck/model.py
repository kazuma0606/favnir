"""事前検査の結果の型と、規則の表（v0.3.0 の spec 決めること 2、v0.3.1 の spec 決めること 1・6）。

判定の規則: 却下（``reject``）が 1 件でもあれば ``reject``。無ければ ``pass``（印（``note``）があっても）。
印は、マージの時に人が見る（または将来の AI の監査役が見る）ための記録で、判定には影響しない。
"""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from enum import StrEnum
from types import MappingProxyType

SCHEMA = "dele.precheck/2"


class PrecheckError(Exception):
    """判定できない（git の失敗、作業ツリーを読めない、基準の木を扱えない）。CLI は終了コード 3 で止める。"""


class Decision(StrEnum):
    """1 つの規則に当たったときの扱い。"""

    REJECT = "reject"
    NOTE = "note"


class Verdict(StrEnum):
    """事前検査の判定。"""

    PASS = "pass"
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
        "R1": Rule(Decision.REJECT, "cargo の設定ファイルの、build.jobs の範囲の中の値の変更でない変更"),
        "R2": Rule(Decision.REJECT, "基準の Cargo.lock に crates.io のパッケージとして無い名前の依存を crates.io から使い始める"),
        "R3": Rule(Decision.REJECT, "リポジトリの外のコードや取得元（git・registry・patch・replace・外を指すパス）"),
        "R4": Rule(Decision.REJECT, "bootstrap_* のテストが実行の対象として増える"),
        "R5": Rule(Decision.REJECT, ".gitattributes・.gitmodules の変更"),
        "R6": Rule(Decision.REJECT, "候補の側で読み取れない、または cargo の書く形でない Cargo.lock"),
        "R7": Rule(Decision.REJECT, "テストや G2 を無力にし得る、または使う Cargo.lock を変え得る Cargo の変更（クレートと workspace の形を含む）"),
        "R8": Rule(Decision.REJECT, "検査のツールの設定ファイル（clippy.toml・.clippy.toml・fav.toml・.favfmt）の変更"),
        "N1": Rule(Decision.NOTE, "cargo の設定ファイルの build.jobs だけの変更"),
        "N2": Rule(Decision.NOTE, "features・optional の変更"),
        "N3": Rule(Decision.NOTE, "依存の互換の区分・基準の Cargo.lock にある crates.io の依存・リポジトリの中の取得元・Cargo.lock の新しいパッケージ名・Cargo.lock の削除"),
        "N4": Rule(Decision.NOTE, "ビルドスクリプトの追加・変更"),
        "N5": Rule(Decision.NOTE, "Cargo のターゲット・workspace のメンバーの変更"),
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
    if any(item.decision is Decision.REJECT for item in findings):
        return Verdict.REJECT
    return Verdict.PASS


def sort_findings(findings: Iterable[Finding]) -> list[Finding]:
    """却下 → 印の順、その中は ID とパスと内容の順（v0.3.1 の決めること 6）。"""
    order = {Decision.REJECT: 0, Decision.NOTE: 1}
    return sorted(findings, key=lambda item: (order[item.decision], item.rule, item.path, item.detail))
