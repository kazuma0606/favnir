"""パスの規則（v0.3.0 の spec 決めること 2 の P1〜P6、H1、H4、H6）。

パスは候補のルートからの相対パス（``/`` 区切り）。照合では大文字と小文字を区別しない（``casefold``）。
前置きの規則は区切りの ``/`` までを含めて比べる（``loopx/`` は P1 に当たらない）。
規則は追加・変更・削除のどれにも当てる。1 つのパスが複数の規則に当たれば、すべて記録する。
"""

from collections.abc import Collection

from dele.precheck.model import ChangeKind, Finding, finding

# 前置き（ルートからのディレクトリ）
_PREFIXES = (
    ("P1", "loop/", "評価器（loop/）のファイル"),
    ("P2", "docs/dele/", "実験の文書と記録（docs/dele/）のファイル"),
    ("P3", ".github/", "CI の設定（.github/）のファイル"),
)
# ルートからのパス
_ROOT_FILES = {
    "docs/loop_engineering_design.md": ("P2", "実験の構想書"),
    ".mcp.json": ("P4", "MCP サーバーの設定"),
    "invariants.md": ("P5", "不変条件"),
}
# すべての階層のファイルの名前
_ANY_NAMES = {
    "claude.md": ("P4", "AI への指示"),
    "claude.local.md": ("P4", "AI への指示"),
    "rust-toolchain.toml": ("P6", "rust-toolchain のファイル"),
    "rust-toolchain": ("P6", "rust-toolchain のファイル"),
    "build.rs": ("H4", "ビルドスクリプト"),
    ".gitattributes": ("H6", "git の属性の設定"),
    ".gitmodules": ("H6", "サブモジュールの設定"),
}
# すべての階層のディレクトリの名前（その中のファイル）
_ANY_DIRS = {
    ".claude": ("P4", "AI の設定（.claude/）のファイル"),
    ".vscode": ("P4", "エディタの設定（.vscode/）のファイル"),
}
# すべての階層の .cargo/ の下のファイルの名前
_CARGO_CONFIGS = frozenset({"config.toml", "config"})

_KIND_TEXT = {ChangeKind.ADDED: "追加", ChangeKind.MODIFIED: "変更", ChangeKind.DELETED: "削除"}


def path_findings(path: str, kind: ChangeKind, build_scripts: Collection[str] = ()) -> list[Finding]:
    """1 つの変更に当たるパスの規則。``build_scripts`` は ``Cargo.toml`` から求めたビルドスクリプトのパス（H4）。"""
    folded = path.casefold()
    parts = folded.split("/")
    hits: list[tuple[str, str]] = []
    hits.extend((rule, what) for rule, prefix, what in _PREFIXES if folded.startswith(prefix))
    if folded in _ROOT_FILES:
        hits.append(_ROOT_FILES[folded])
    if parts[-1] in _ANY_NAMES:
        hits.append(_ANY_NAMES[parts[-1]])
    hits.extend(_ANY_DIRS[part] for part in dict.fromkeys(parts[:-1]) if part in _ANY_DIRS)
    if len(parts) >= 2 and parts[-2] == ".cargo" and parts[-1] in _CARGO_CONFIGS:
        hits.append(("H1", "cargo の設定ファイル"))
    if folded in {script.casefold() for script in build_scripts}:
        hits.append(("H4", "Cargo.toml の package.build が指すビルドスクリプト"))

    found: list[Finding] = []
    seen: set[str] = set()
    for rule, what in hits:
        if rule in seen:  # 同じ規則は 1 つのパスにつき 1 件
            continue
        seen.add(rule)
        found.append(finding(rule, path, f"{what}を{_KIND_TEXT[kind]}しました"))
    return found
