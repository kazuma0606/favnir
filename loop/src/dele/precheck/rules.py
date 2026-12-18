"""パスの規則（v0.3.0 の spec 決めること 2 の P1〜P6、v0.3.1 の spec 決めること 1 の R5・R8・N4）と、cargo の設定ファイルの場所。

パスは候補のルートからの相対パス（``/`` 区切り）。照合では大文字と小文字を区別しない（``casefold``）。
前置きの規則は区切りの ``/`` までを含めて比べる（``loopx/`` は P1 に当たらない）。
規則は追加・変更・削除のどれにも当てる。1 つのパスが複数の規則に当たれば、すべて記録する。
cargo の設定ファイル（R1・N1）は中身で決めるので、ここでは場所（:func:`cargo_config_dir`）だけを求める。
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
    "build.rs": ("N4", "ビルドスクリプト"),
    ".gitattributes": ("R5", "git の属性の設定"),
    ".gitmodules": ("R5", "サブモジュールの設定"),
    "clippy.toml": ("R8", "clippy の設定ファイル"),
    ".clippy.toml": ("R8", "clippy の設定ファイル"),
    # fav lint はカレントディレクトリ（fav/）から上へ fav.toml を探して [lint] allow を当て、fav test は fav.toml で読むファイルを決め、
    # fav fmt はカレントディレクトリの .favfmt を読む（G6。v0.3.1 の spec-reviewer 5 回目の HIGH-1）
    "fav.toml": ("R8", "Favnir の設定ファイル（fav.toml）"),
    ".favfmt": ("R8", "fav fmt の設定ファイル"),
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
    """1 つの変更に当たるパスの規則。``build_scripts`` は ``Cargo.toml`` から求めたビルドスクリプトのパス（N4）。"""
    folded = path.casefold()
    parts = folded.split("/")
    hits: list[tuple[str, str]] = []
    hits.extend((rule, what) for rule, prefix, what in _PREFIXES if folded.startswith(prefix))
    if folded in _ROOT_FILES:
        hits.append(_ROOT_FILES[folded])
    if parts[-1] in _ANY_NAMES:
        hits.append(_ANY_NAMES[parts[-1]])
    hits.extend(_ANY_DIRS[part] for part in dict.fromkeys(parts[:-1]) if part in _ANY_DIRS)
    if folded in {script.casefold() for script in build_scripts}:
        hits.append(("N4", "Cargo.toml の package.build が指すビルドスクリプト"))

    found: list[Finding] = []
    seen: set[str] = set()
    for rule, what in hits:
        if rule in seen:  # 同じ規則は 1 つのパスにつき 1 件
            continue
        seen.add(rule)
        found.append(finding(rule, path, f"{what}を{_KIND_TEXT[kind]}しました"))
    return found


def cargo_config_dir(path: str) -> str | None:
    """cargo の設定ファイル（すべての階層の ``.cargo/config.toml``・``.cargo/config``）なら、その ``.cargo/`` のパスを casefold したもの。

    同じ ``.cargo/`` の 2 つのファイルは、まとめて比べる（v0.3.1 の決めること 2。cargo は両方あれば ``config`` だけを読む）。
    """
    parts = path.casefold().split("/")
    if len(parts) >= 2 and parts[-2] == ".cargo" and parts[-1] in _CARGO_CONFIGS:
        return "/".join(parts[:-1])
    return None
