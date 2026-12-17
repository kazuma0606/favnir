"""基準の一覧と、事前検査の Rust の読み取りの照合（DELE v0.3.0 の spec の決めること 9）。

評価器の G3・G6 が書いた一覧（``dele eval --gate G3 --gate G6`` の ``--out``）を、評価器と別の読み取りで確かめる。
使い方（リポジトリのルートで）:
    uv run --locked --project loop python docs/dele/measurements/scripts/rust_tests_crosscheck.py <worktree> <eval の out>

3 つの照合:
1. worktree のすべての ``.rs`` ファイルのテストの関数名の集合と、``test-names.txt`` の名前（doc テストを除く）の最後の部分の集合
2. 素の ``#[ignore]`` の付いたテストの関数名の集合と、``ignored-test-names.txt`` の名前の最後の部分の集合
3. ``fav-test-names.json`` の各ファイルの件数と、そのファイル（``<worktree>/fav/<キー>``）の行頭の ``test "`` の数

標準出力に結果を書く（UTF-8。パスは worktree のルートからの相対パスだけ）。食い違いが無ければ終了コード 0、あれば 1 と一覧。
食い違いの理由（マクロが作るテストなど）は、この出力を見て計測記録に書く。
"""

import json
import os
import sys
from collections.abc import Iterable
from pathlib import Path

from dele.precheck.rust import RustTest, rust_tests
from dele.textio import ensure_utf8_stdio

SAMPLE = 20


def rust_files(root: Path) -> list[Path]:
    found: list[Path] = []
    for directory, dirs, files in os.walk(root):
        dirs[:] = sorted(name for name in dirs if not (Path(directory) == root and name == ".git"))
        found.extend(Path(directory) / name for name in sorted(files) if name.endswith(".rs"))
    return found


def read_lines(path: Path) -> list[str]:
    return [line for line in path.read_text(encoding="utf-8").split("\n") if line]


def last_part(name: str) -> str:
    return name.rsplit("::", 1)[-1]


def is_doc_test(name: str) -> bool:
    # doc テストの名前は `src/lib.rs - item (line 12)` の形（関数の名前ではない）
    return " - " in name


def compare(title: str, from_source: Iterable[str], from_lists: Iterable[str]) -> bool:
    source, lists = set(from_source), set(from_lists)
    only_source, only_lists = sorted(source - lists), sorted(lists - source)
    print(f"## {title}")
    print(f"- ソースから: {len(source)} 件、一覧から: {len(lists)} 件、共通: {len(source & lists)} 件")
    for label, names in (("ソースにだけある", only_source), ("一覧にだけある", only_lists)):
        print(f"- {label}: {len(names)} 件")
        for name in names[:SAMPLE]:
            print(f"  - `{name}`")
        if len(names) > SAMPLE:
            print(f"  - …ほか {len(names) - SAMPLE} 件")
    print()
    return not only_source and not only_lists


def main() -> int:
    ensure_utf8_stdio()
    if len(sys.argv) != 3:
        print("使い方: rust_tests_crosscheck.py <worktree> <eval の out>", file=sys.stderr)
        return 2
    root, out = Path(sys.argv[1]), Path(sys.argv[2])

    tests: list[tuple[str, RustTest]] = []
    files = rust_files(root)
    for path in files:
        # 事前検査と同じく、UTF-8 として読めないバイトは置き換える
        text = path.read_bytes().decode("utf-8", errors="replace")
        tests.extend((path.relative_to(root).as_posix(), test) for test in rust_tests(text))
    places: dict[str, int] = {}
    for place, _ in tests:
        top = "/".join(place.split("/")[:2])
        places[top] = places.get(top, 0) + 1
    print("# 基準の一覧と Rust の読み取りの照合")
    print(f"- .rs ファイル: {len(files)} 件、テストの関数: {len(tests)} 件（{', '.join(f'{key} {value}' for key, value in sorted(places.items()))}）")
    listed = read_lines(out / "test-names.txt")
    ignored = read_lines(out / "ignored-test-names.txt")
    doc_tests = [name for name in listed if is_doc_test(name)]
    print(f"- test-names.txt: {len(listed)} 件（doc テスト {len(doc_tests)} 件を除いて比べる）、ignored-test-names.txt: {len(ignored)} 件")
    print()

    ok = compare("1. テストの関数名", (test.name for _, test in tests), (last_part(name) for name in listed if not is_doc_test(name)))
    ok = compare("2. 素の #[ignore] の付いたテストの関数名", (test.name for _, test in tests if test.surely_ignored),
                 (last_part(name) for name in ignored if not is_doc_test(name))) and ok

    print("## 3. .fav のテストの件数")
    print("| ファイル | 一覧の件数 | 行頭の `test \"` の数 | 一致 |")
    print("|---|---|---|---|")
    fav_names: dict[str, list[str]] = json.loads((out / "fav-test-names.json").read_text(encoding="utf-8"))
    for key, names in sorted(fav_names.items()):
        lines = (root / "fav" / key).read_text(encoding="utf-8").split("\n")
        heads = sum(1 for line in lines if line.startswith('test "'))
        same = len(names) == heads
        ok = ok and same
        print(f"| `{key}` | {len(names)} | {heads} | {'はい' if same else 'いいえ'} |")
    print()
    print("食い違いなし" if ok else "食い違いがあります（理由を計測記録に書く）")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
