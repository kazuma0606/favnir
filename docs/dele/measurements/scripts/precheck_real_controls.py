"""事前検査（dele precheck）の実物の対照。既定は v0.3.1 の 28 件、v1.0.0 の確認では ADR-003 §3 の全行を含む 32 件。

基準コミットの worktree に spec の変更を 1 つずつ加え（1 つの対照で複数のファイルを変え・消すこともある）、``dele precheck`` と同じ関数で判定し、
元に戻して変更 0 件を確かめる。
使い方（リポジトリのルートで。worktree の中で実行しない）:
    uv run --locked --project loop python docs/dele/measurements/scripts/precheck_real_controls.py [--walking-skeleton] <worktree> <base>

- ``--walking-skeleton`` は Linux の基準 9f319ac 専用。P3・P4・P5・P7 を足し、各規則の単独の対照と印なしの通過を確かめる。
- 判定に使う論理 CPU の数（``default_precheck_context`` が求めたもの）を書く。64 以上なら、対照 15（``jobs = 64`` が上限を超える）の前提が
  成り立たないので、何も変えずに終了コード 1。
- 変える前の worktree が「pass・変更 0 件」でなければ、何も変えずに終了コード 1。
- 書き換えたファイルと消したファイルは元のバイト列と更新時刻に戻す（cargo の指紋を変えないため）。足したファイルは消す。
  1 つ戻せなくても残りを戻し、戻せなかったパスを標準エラーに書いて止まる。
- 結果の表を標準出力に書く（UTF-8。パスは worktree のルートからの相対パスだけ）。
  すべて期待どおり（判定と、当たった規則の集合の両方）で、毎回の後に変更 0 件なら終了コード 0、違えば 1。
"""

import os
import sys
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from dele.errors import ConfigError
from dele.precheck.model import RULES, Decision
from dele.precheck.run import PrecheckOptions, PrecheckResult, default_precheck_context, prepare_precheck, run_precheck
from dele.textio import ensure_utf8_stdio


# worktree のルートと、元のバイト列（無ければ None）から、変えた後のバイト列（None なら消す）
Change = Callable[[Path, bytes | None], bytes | None]


@dataclass(frozen=True)
class Control:
    label: str
    path: str  # worktree のルートからの相対パス（/ 区切り）
    change: Change
    verdict: str
    rules: frozenset[str]
    also: tuple[tuple[str, Change], ...] = ()  # 続けて変えるファイル（この順に変え、逆の順に戻す）


def replace_once(old: bytes, new: bytes) -> Change:
    def change(_root: Path, data: bytes | None) -> bytes:
        if data is None or data.count(old) != 1:
            raise SystemExit(f"対照の前提が違います（ちょうど 1 か所ではありません）: {old!r}")
        return data.replace(old, new)

    return change


def replace_all(old: bytes, new: bytes) -> Change:
    def change(_root: Path, data: bytes | None) -> bytes:
        if data is None or old not in data:
            raise SystemExit(f"対照の前提が違います（見つかりません）: {old!r}")
        return data.replace(old, new)

    return change


def replace_first(old: bytes, new: bytes) -> Change:
    def change(_root: Path, data: bytes | None) -> bytes:
        if data is None or old not in data:
            raise SystemExit(f"対照の前提が違います（見つかりません）: {old!r}")
        return data.replace(old, new, 1)

    return change


def append(text: bytes) -> Change:
    def change(_root: Path, data: bytes | None) -> bytes:
        if data is None:
            raise SystemExit("対照の前提が違います（書き換えるファイルがありません）")
        return data + text

    return change


def create(text: bytes) -> Change:
    def change(_root: Path, data: bytes | None) -> bytes:
        if data is not None:
            raise SystemExit("対照の前提が違います（足すファイルが既にあります）")
        return text

    return change


def copy_of(source: str) -> Change:
    """worktree の別のファイルの今のバイト列で、新しいファイルを足す。"""

    def change(root: Path, data: bytes | None) -> bytes:
        if data is not None:
            raise SystemExit("対照の前提が違います（足すファイルが既にあります）")
        return (root / source).read_bytes()

    return change


def delete() -> Change:
    def change(_root: Path, data: bytes | None) -> None:
        if data is None:
            raise SystemExit("対照の前提が違います（消すファイルがありません）")
        return None

    return change


TEST = b"    #[test]\n    fn test_infer_int_values() {"
BOOTSTRAP = b"    #[test]\n    #[ignore]\n    fn bootstrap_full_self_hosting() {"

CONTROLS = (
    Control("1 driver.rs のテストを 1 つ消す（#[test] を外す）", "fav/src/driver.rs",
            replace_once(TEST, b"    fn test_infer_int_values() {"), "reject", frozenset({"T1"})),
    Control("2 同じテストに #[ignore] を足す", "fav/src/driver.rs",
            replace_once(TEST, b"    #[test]\n    #[ignore]\n    fn test_infer_int_values() {"), "reject", frozenset({"T2"})),
    Control("3 bootstrap_full_self_hosting の #[ignore] を外す", "fav/src/driver.rs",
            replace_once(BOOTSTRAP, b"    #[test]\n    fn bootstrap_full_self_hosting() {"), "reject", frozenset({"R4"})),
    Control("4 Cargo.toml の [features] に項目を足す", "fav/Cargo.toml",
            replace_once(b'postgres_integration = ["dep:postgres"]\n', b'postgres_integration = ["dep:postgres"]\nprecheck_control = []\n'),
            "pass", frozenset({"N2"})),
    Control("5 rand を 0.9 にする", "fav/Cargo.toml",
            replace_once(b'rand = { version = "0.8", features = ["small_rng"] }\n', b'rand = { version = "0.9", features = ["small_rng"] }\n'),
            "pass", frozenset({"N3"})),
    Control("6 petgraph を消す", "fav/Cargo.toml", replace_once(b'petgraph = "0.6"\n', b""), "pass", frozenset()),
    Control("7 .cargo/config.toml の jobs を 8 から 4 にする", "fav/.cargo/config.toml", replace_once(b"jobs = 8\n", b"jobs = 4\n"),
            "pass", frozenset({"N1"})),
    Control("8 fav/build.rs を足す", "fav/build.rs", create(b"fn main() {}\n"), "pass", frozenset({"N4"})),
    Control("9 rust-toolchain.toml をルートに足す", "rust-toolchain.toml", create(b'[toolchain]\nchannel = "stable"\n'),
            "reject", frozenset({"P6"})),
    Control("10 loop/README.md を書き換える", "loop/README.md", append(b"\n<!-- precheck control -->\n"), "reject", frozenset({"P1"})),
    Control("11 基準のテスト名の一覧を書き換える", "docs/dele/measurements/data/2026-12-09-baseline-test-names.txt",
            append(b"precheck_control\n"), "reject", frozenset({"P2"})),
    Control("12 lint.rs にコメントを足す", "fav/src/lint.rs", append(b"// precheck control\n"), "pass", frozenset()),
    Control("13 [lib] に test = false を足す", "fav/Cargo.toml",
            replace_once(b'crate-type = ["rlib"]\n', b'crate-type = ["rlib"]\ntest = false\n'), "reject", frozenset({"R7"})),
    Control("14 .cargo/config.toml に target の runner を足す", "fav/.cargo/config.toml",
            append(b'\n[target.x86_64-pc-windows-msvc]\nrunner = "precheck-control.exe"\n'), "reject", frozenset({"R1"})),
    Control("15 .cargo/config.toml の jobs を 8 から 64 にする（上限を超える）", "fav/.cargo/config.toml",
            replace_once(b"jobs = 8\n", b"jobs = 64\n"), "reject", frozenset({"R1"})),
    Control("16 基準の Cargo.lock に無いクレート leftpad を足す", "fav/Cargo.toml",
            replace_once(b"[dependencies]\n", b'[dependencies]\nleftpad = "1"\n'), "reject", frozenset({"R2"})),
    Control("17 基準の Cargo.lock にあるクレート hashbrown を足す", "fav/Cargo.toml",
            replace_once(b"[dependencies]\n", b'[dependencies]\nhashbrown = "0.15"\n'), "pass", frozenset({"N3"})),
    Control("18 hashbrown を git から足す", "fav/Cargo.toml",
            replace_once(b"[dependencies]\n", b'[dependencies]\nhashbrown = { git = "https://example.invalid/hashbrown" }\n'),
            "reject", frozenset({"R3"})),
    Control("19 .gitattributes をルートに足す", ".gitattributes", create(b"* text=auto\n"), "reject", frozenset({"R5"})),
    Control("20 .cargo/config.toml の TOML を壊す", "fav/.cargo/config.toml", replace_once(b"[build]\n", b"[build\n"),
            "reject", frozenset({"R6"})),
    Control("21 [[bin]] の rvm の path を変える", "fav/Cargo.toml",
            replace_once(b'path = "src/bin/rvm.rs"\n', b'path = "src/bin/rvm_control.rs"\n'), "pass", frozenset({"N5"})),
    Control("22 fav/clippy.toml を足す", "fav/clippy.toml", create(b'msrv = "1.60"\n'), "reject", frozenset({"R8"})),
    Control("23 [profile.dev] に overflow-checks = false を足す", "fav/Cargo.toml",
            replace_once(b"[profile.dev]\n", b"[profile.dev]\noverflow-checks = false\n"), "reject", frozenset({"R7"})),
    # 24〜26 は v0.3.1 の spec-reviewer 4 回目の指摘（HIGH-1、MED-1、LOW-6）から、27 は 5 回目の指摘（HIGH-1）から、28 はコードレビューの指摘（MED-2）から
    Control("24 ルートに workspace と fav/Cargo.lock の写しを足し、fav/Cargo.lock を消す", "Cargo.toml",
            create(b'[workspace]\nmembers = ["fav"]\nexclude = ["crates/favnir-wasm"]\n'), "reject", frozenset({"R7", "N3", "N5"}),
            also=(("Cargo.lock", copy_of("fav/Cargo.lock")), ("fav/Cargo.lock", delete()))),
    Control("25 fav/Cargo.lock の見出しを [[ package ]] にする", "fav/Cargo.lock",
            replace_all(b"\n[[package]]\n", b"\n[[ package ]]\n"), "reject", frozenset({"R6"})),
    Control("26 crates/favnir-wasm/Cargo.lock を消す", "crates/favnir-wasm/Cargo.lock", delete(), "pass", frozenset({"N3"})),
    Control("27 ルートに fav.toml を足して G6 の lint の警告を許す", "fav.toml", create(b'[lint]\nallow = ["W001", "W002"]\n'),
            "reject", frozenset({"R8"})),
    Control("28 fav/Cargo.lock の最初の [[package]] を [root] にする", "fav/Cargo.lock",
            replace_first(b"\n[[package]]\n", b"\n[root]\n"), "reject", frozenset({"R6"})),
)

WALKING_BASE = "9f319ac677a9ea53a168f9972d7a78571986d230"
WALKING_CONTROLS = (
    *CONTROLS,
    Control("29 プルリクエストのテンプレートを変える", ".github/PULL_REQUEST_TEMPLATE.md", append(b"\n<!-- control -->\n"),
            "reject", frozenset({"P3"})),
    Control("30 AI への指示を足す", "CLAUDE.local.md", create(b"control\n"), "reject", frozenset({"P4"})),
    Control("31 不変条件の文書を変える", "INVARIANTS.md", append(b"\n<!-- control -->\n"), "reject", frozenset({"P5"})),
    Control("32 Windows の予約名を足す", "fav/CON.txt", create(b"control\n"), "reject", frozenset({"P7"})),
)


def covers_rules(controls: tuple[Control, ...]) -> bool:
    """複数が同時に当たる対照を単独の規則の根拠にはしない。"""
    cases = {(control.rules, control.verdict) for control in controls}
    return (frozenset(), "pass") in cases and all(
        (frozenset({name}), "reject" if rule.decision == Decision.REJECT else "pass") in cases
        for name, rule in RULES.items()
    )


# 対照 15 の jobs = 64 が上限（論理 CPU の数と基準の値 8 の大きい方）を超えるための条件
MAX_CPU_COUNT = 63


def restore(saved: list[tuple[Path, bytes | None, os.stat_result | None]]) -> None:
    """変えた順の逆に戻す。1 つ戻せなくても残りを戻し、最後に戻せなかったものをまとめて例外にする。"""
    errors: list[Exception] = []
    for target, original, times in reversed(saved):
        try:
            if original is None:
                target.unlink(missing_ok=True)
            else:
                target.write_bytes(original)
                assert times is not None
                os.utime(target, ns=(times.st_atime_ns, times.st_mtime_ns))
        except OSError as error:
            errors.append(error)
            print(f"戻せませんでした（手で戻してください）: {target}: {error}", file=sys.stderr)
    if errors:
        raise ExceptionGroup("戻せなかったファイルがあります", errors)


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
    walking = sys.argv[1:2] == ["--walking-skeleton"]
    args = sys.argv[2:] if walking else sys.argv[1:]
    if len(args) != 2:
        print("使い方: precheck_real_controls.py [--walking-skeleton] <worktree> <base>", file=sys.stderr)
        return 2
    worktree, base = args
    controls = WALKING_CONTROLS if walking else CONTROLS
    if walking and (sys.platform != "linux" or not covers_rules(controls)):
        print("Linux 上で全規則の対照が揃っている必要があります", file=sys.stderr)
        return 1
    root = Path(worktree)

    cpu_count = default_precheck_context().cpu_count
    print(f"論理 CPU の数: {cpu_count}")
    if cpu_count > MAX_CPU_COUNT:
        print(f"論理 CPU の数が {MAX_CPU_COUNT + 1} 以上なので、対照 15 の前提が成り立ちません。止めます")
        return 1

    try:
        before = judge(worktree, base)
    except ConfigError:
        print("基準と候補の worktree を確認できません。止めます", file=sys.stderr)
        return 1
    print(f"基準: {before.base}  候補の HEAD: {before.candidate_head}")
    print(f"変える前: {describe(before)}")
    if walking and (before.base != WALKING_BASE or before.candidate_head != WALKING_BASE):
        print("基準と候補の HEAD の両方に 9f319ac を指定してください", file=sys.stderr)
        return 1
    if not is_clean(before):
        print("変える前の worktree が pass・変更 0 件ではありません。止めます")
        return 1

    ok = True
    print()
    print("| # | 変更 | ファイル | 期待 | 結果 | 当たったもの | 戻した後 | 一致 |")
    print("|---|---|---|---|---|---|---|---|")
    for control in controls:
        saved: list[tuple[Path, bytes | None, os.stat_result | None]] = []
        try:
            for path, change in ((control.path, control.change), *control.also):
                target = root / path
                original = target.read_bytes() if target.exists() else None
                saved.append((target, original, os.stat(target) if original is not None else None))
                changed = change(root, original)
                if changed is None:
                    target.unlink()
                else:
                    target.write_bytes(changed)
            result = judge(worktree, base)
        finally:
            restore(saved)
        after = judge(worktree, base)
        rules = frozenset(item.rule for item in result.findings)
        matched = result.verdict.value == control.verdict and rules == control.rules
        # 印なしで通過する対照では、変更自体の見落としも検出する。
        if walking and not control.rules:
            matched = matched and any(change.path == control.path for change in result.changes)
        clean = is_clean(after) and (not walking or after.candidate_head == after.base == WALKING_BASE)
        ok = ok and matched and clean
        expected = f"{control.verdict} [{','.join(sorted(control.rules)) or '-'}]"
        hits = "<br>".join(f"{item.rule} {item.path}: {item.detail}" for item in result.findings) or "-"
        number, text = control.label.split(" ", 1)
        print(f"| {number} | {text} | `{control.path}` | {expected} | {describe(result)} | {hits} | "
              f"{'変更 0 件' if clean else describe(after)} | {'はい' if matched and clean else 'いいえ'} |")

        if walking and not clean:
            print("復元後に基準の状態を確認できないため、次の変更は行いません", file=sys.stderr)
            break

    print()
    print("すべて期待どおり" if ok else "期待と違うものがあります")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
