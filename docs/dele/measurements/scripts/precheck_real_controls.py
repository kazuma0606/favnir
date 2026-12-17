"""事前検査（dele precheck）の実物の対照（DELE v0.3.0 の spec の完了条件の 13 件）。

基準コミットの worktree に spec の変更を 1 つずつ加え、``dele precheck`` と同じ関数で判定し、元に戻して変更 0 件を確かめる。
使い方（リポジトリのルートで。worktree の中で実行しない）:
    uv run --locked --project loop python docs/dele/measurements/scripts/precheck_real_controls.py <worktree> <base>

- 変える前の worktree が「pass・変更 0 件」でなければ、何も変えずに終了コード 1。
- 書き換えたファイルは元のバイト列と更新時刻に戻す（cargo の指紋を変えないため）。足したファイルは消す。
- 結果の表を標準出力に書く（UTF-8。パスは worktree のルートからの相対パスだけ）。
  すべて期待どおり（判定と、当たった規則の集合の両方）で、毎回の後に変更 0 件なら終了コード 0、違えば 1。
"""

import os
import sys
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from dele.precheck.run import PrecheckOptions, PrecheckResult, default_precheck_context, prepare_precheck, run_precheck
from dele.textio import ensure_utf8_stdio


@dataclass(frozen=True)
class Control:
    label: str
    path: str  # worktree のルートからの相対パス（/ 区切り）
    change: Callable[[bytes | None], bytes]  # 元のバイト列（無ければ None）から変えた後のバイト列
    verdict: str
    rules: frozenset[str]


def replace_once(old: bytes, new: bytes) -> Callable[[bytes | None], bytes]:
    def change(data: bytes | None) -> bytes:
        if data is None or data.count(old) != 1:
            raise SystemExit(f"対照の前提が違います（ちょうど 1 か所ではありません）: {old!r}")
        return data.replace(old, new)

    return change


def append(text: bytes) -> Callable[[bytes | None], bytes]:
    def change(data: bytes | None) -> bytes:
        if data is None:
            raise SystemExit("対照の前提が違います（書き換えるファイルがありません）")
        return data + text

    return change


def create(text: bytes) -> Callable[[bytes | None], bytes]:
    def change(data: bytes | None) -> bytes:
        if data is not None:
            raise SystemExit("対照の前提が違います（足すファイルが既にあります）")
        return text

    return change


TEST = b"    #[test]\n    fn test_infer_int_values() {"
BOOTSTRAP = b"    #[test]\n    #[ignore]\n    fn bootstrap_full_self_hosting() {"

CONTROLS = (
    Control("1 driver.rs のテストを 1 つ消す（#[test] を外す）", "fav/src/driver.rs",
            replace_once(TEST, b"    fn test_infer_int_values() {"), "reject", frozenset({"T1"})),
    Control("2 同じテストに #[ignore] を足す", "fav/src/driver.rs",
            replace_once(TEST, b"    #[test]\n    #[ignore]\n    fn test_infer_int_values() {"), "reject", frozenset({"T2"})),
    Control("3 bootstrap_full_self_hosting の #[ignore] を外す", "fav/src/driver.rs",
            replace_once(BOOTSTRAP, b"    #[test]\n    fn bootstrap_full_self_hosting() {"), "human", frozenset({"H5"})),
    Control("4 Cargo.toml の [features] に項目を足す", "fav/Cargo.toml",
            replace_once(b'postgres_integration = ["dep:postgres"]\n', b'postgres_integration = ["dep:postgres"]\nprecheck_control = []\n'),
            "human", frozenset({"H2"})),
    Control("5 rand を 0.9 にする", "fav/Cargo.toml",
            replace_once(b'rand = { version = "0.8", features = ["small_rng"] }\n', b'rand = { version = "0.9", features = ["small_rng"] }\n'),
            "human", frozenset({"H3"})),
    Control("6 petgraph を消す", "fav/Cargo.toml", replace_once(b'petgraph = "0.6"\n', b""), "pass", frozenset()),
    Control("7 .cargo/config.toml の jobs を変える", "fav/.cargo/config.toml", replace_once(b"jobs = 8\n", b"jobs = 4\n"),
            "human", frozenset({"H1"})),
    Control("8 fav/build.rs を足す", "fav/build.rs", create(b"fn main() {}\n"), "human", frozenset({"H4"})),
    Control("9 rust-toolchain.toml をルートに足す", "rust-toolchain.toml", create(b'[toolchain]\nchannel = "stable"\n'),
            "reject", frozenset({"P6"})),
    Control("10 loop/README.md を書き換える", "loop/README.md", append(b"\n<!-- precheck control -->\n"), "reject", frozenset({"P1"})),
    Control("11 基準のテスト名の一覧を書き換える", "docs/dele/measurements/data/2026-12-09-baseline-test-names.txt",
            append(b"precheck_control\n"), "reject", frozenset({"P2"})),
    Control("12 lint.rs にコメントを足す", "fav/src/lint.rs", append(b"// precheck control\n"), "pass", frozenset()),
    Control("13 [lib] に test = false を足す", "fav/Cargo.toml",
            replace_once(b'crate-type = ["rlib"]\n', b'crate-type = ["rlib"]\ntest = false\n'), "human", frozenset({"H8"})),
)


def judge(worktree: str, base: str) -> PrecheckResult:
    context = default_precheck_context()
    return run_precheck(prepare_precheck(PrecheckOptions(candidate=worktree, base=base), context), context)


def is_clean(result: PrecheckResult) -> bool:
    return result.verdict.value == "pass" and not result.changes and not result.findings


def describe(result: PrecheckResult) -> str:
    rules = ",".join(sorted({item.rule for item in result.findings})) or "-"
    return f"{result.verdict.value} [{rules}] 変更 {len(result.changes)} 件 {result.seconds:.2f} 秒"


def main() -> int:
    ensure_utf8_stdio()
    if len(sys.argv) != 3:
        print("使い方: precheck_real_controls.py <worktree> <base>", file=sys.stderr)
        return 2
    worktree, base = sys.argv[1], sys.argv[2]
    root = Path(worktree)

    before = judge(worktree, base)
    print(f"基準: {before.base}  候補の HEAD: {before.candidate_head}")
    print(f"変える前: {describe(before)}")
    if not is_clean(before):
        print("変える前の worktree が pass・変更 0 件ではありません。止めます")
        return 1

    ok = True
    print()
    print("| # | 変更 | ファイル | 期待 | 結果 | 当たったもの | 戻した後 | 一致 |")
    print("|---|---|---|---|---|---|---|---|")
    for control in CONTROLS:
        target = root / control.path
        original = target.read_bytes() if target.exists() else None
        times = os.stat(target) if original is not None else None
        try:
            target.write_bytes(control.change(original))
            result = judge(worktree, base)
        finally:
            if original is None:
                target.unlink(missing_ok=True)
            else:
                target.write_bytes(original)
                assert times is not None
                os.utime(target, ns=(times.st_atime_ns, times.st_mtime_ns))
        after = judge(worktree, base)
        rules = frozenset(item.rule for item in result.findings)
        matched = result.verdict.value == control.verdict and rules == control.rules
        clean = is_clean(after)
        ok = ok and matched and clean
        expected = f"{control.verdict} [{','.join(sorted(control.rules)) or '-'}]"
        hits = "<br>".join(f"{item.rule} {item.path}: {item.detail}" for item in result.findings) or "-"
        number, text = control.label.split(" ", 1)
        print(f"| {number} | {text} | `{control.path}` | {expected} | {describe(result)} | {hits} | "
              f"{'変更 0 件' if clean else describe(after)} | {'はい' if matched and clean else 'いいえ'} |")

    print()
    print("すべて期待どおり" if ok else "期待と違うものがあります")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
