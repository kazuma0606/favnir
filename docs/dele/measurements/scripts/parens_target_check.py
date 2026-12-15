"""括弧と空白を含む target での、G3 の見出しの読み取りを、本物の cargo の出力で確かめる（DELE v0.2.1 の完了条件の手作業の確認）。

使い方（リポジトリのルートで）:
    PYTHONIOENCODING=utf-8 uv run --locked --project loop python docs/dele/measurements/scripts/parens_target_check.py <作業用のディレクトリ>

<作業用のディレクトリ> は存在しないか空にする。その下に小さなクレート（lib、bin、tests/ の結合テスト、ドキュメントテスト）を書き、
``<dir>\\p (1)\\target`` を CARGO_TARGET_DIR にして ``cargo test --offline --no-fail-fast`` を実行する（依存は無いのでネットワークは使わない）。
クレートの ``.cargo/config.toml`` には、見出しの形を変える ``[term]`` の設定（``verbose``・``quiet``・``progress``）を書き、cargo には評価器の
``dele.evaluator.gates.CARGO_TERM_ENV`` をそのまま渡す（環境変数が候補の設定ファイルに勝つことを、本物の cargo で確かめる。
打ち消しが漏れると、cargo が verbose と quiet の両方の誤りで止まるか、見出しの形が変わって数が合わなくなる）。
出力を ``dele.evaluator.parsing`` で読み、見出しの数（4 個）と要約の行の数が同じで、取り出した実行ファイルの名前（3 個）が
``<target>\\debug\\deps\\`` に実在し、``Running`` の見出し（3 個）がどれも ``p (1)`` を含めば終了コード 0
（cargo が相対パスで見出しを出した場合に、確かめが空回りしないように）。表示するパスは ``<dir>`` に置き換える（記録に残すため）。
対照として、v0.2.0 の見出しの正規表現で数えた数も表示する。
"""

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

from dele.evaluator.gates import CARGO_TERM_ENV
from dele.evaluator.parsing import cargo_test_binaries, cargo_test_totals

EXPECTED_HEADERS = 4  # lib、bin、結合テスト、ドキュメントテスト
EXPECTED_FILES = 3  # ドキュメントテストには実行ファイルの名前が無い
# v0.2.0 の見出しの正規表現（括弧の中に括弧を許さない）。対照として数える
V020_HEADER = re.compile(r"^ +(?:Running (?:unittests )?\S+(?: \(([^\n()]+)\))?|Doc-tests \S+)$", re.MULTILINE)

FILES = {
    "Cargo.toml": '[package]\nname = "parens_check"\nversion = "0.1.0"\nedition = "2021"\n\n[dependencies]\n',
    "src/lib.rs": (
        "/// ```\n/// assert_eq!(parens_check::add(1, 2), 3);\n/// ```\n"
        "pub fn add(a: i32, b: i32) -> i32 {\n    a + b\n}\n\n"
        "#[cfg(test)]\nmod tests {\n    #[test]\n    fn adds() {\n        assert_eq!(super::add(2, 2), 4);\n    }\n}\n"
    ),
    "src/main.rs": (
        "fn main() {\n    println!(\"{}\", parens_check::add(1, 2));\n}\n\n"
        "#[cfg(test)]\nmod tests {\n    #[test]\n    fn main_adds() {\n        assert_eq!(parens_check::add(3, 4), 7);\n    }\n}\n"
    ),
    "tests/it.rs": "#[test]\nfn integration_adds() {\n    assert_eq!(parens_check::add(1, 1), 2);\n}\n",
    # 候補が置き得る設定（DELE v0.2.1 の code-reviewer と spec-reviewer の指摘）。評価器の CARGO_TERM_ENV で打ち消されるはず
    ".cargo/config.toml": '[term]\nverbose = true\nquiet = true\nprogress = { when = "always", width = 80 }\n',
}


def main() -> int:
    if len(sys.argv) != 2:
        print("使い方: parens_target_check.py <作業用のディレクトリ>", file=sys.stderr)
        return 2
    work = Path(sys.argv[1]).resolve()
    if work.exists() and any(work.iterdir()):
        print(f"作業用のディレクトリは存在しないか空にしてください: {work}", file=sys.stderr)
        return 2
    crate = work / "crate"
    for relative, content in FILES.items():
        path = crate.joinpath(*relative.split("/"))
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content.encode("utf-8"))
    target = work / "p (1)" / "target"
    cargo = shutil.which("cargo")
    if cargo is None:
        print("cargo が PATH にありません", file=sys.stderr)
        return 2
    env = {**os.environ, "CARGO_TARGET_DIR": str(target), **CARGO_TERM_ENV}
    completed = subprocess.run(
        [cargo, "test", "--offline", "--no-fail-fast"],
        cwd=crate,
        env=env,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        check=False,
    )
    text = completed.stdout.decode("utf-8", errors="replace").replace("\r\n", "\n")
    (work / "cargo-test.log").write_text(text, encoding="utf-8", newline="\n")

    def hide(line: str) -> str:
        return re.sub(re.escape(str(work)), "<dir>", line, flags=re.IGNORECASE)

    version = subprocess.run([cargo, "-V"], capture_output=True, encoding="utf-8", check=False).stdout.strip()
    binaries = cargo_test_binaries(text)
    totals = cargo_test_totals(text)
    deps = target / "debug" / "deps"
    present = [name for name in binaries.files if (deps / name).is_file()]
    print(f"cargo: {version}")
    print(f"target: {hide(str(target))}")
    for line in FILES[".cargo/config.toml"].splitlines():
        print(f"crate .cargo/config.toml: {line}")
    for name, value in sorted(CARGO_TERM_ENV.items()):
        print(f"env passed to cargo: {name}={value}")
    print(f"exit code: {completed.returncode}")
    running = [line.strip() for line in text.splitlines() if line.lstrip().startswith("Running ")]
    for line in text.splitlines():
        if line.lstrip().startswith(("Running ", "Doc-tests ")):
            print(f"header: {hide(line.strip())}")
    with_parens = [line for line in running if "p (1)" in line]
    print(f"headers: {binaries.count} (expected {EXPECTED_HEADERS})")
    print(f"result lines: {totals.result_lines} (expected {EXPECTED_HEADERS})")
    print(f"files: {len(binaries.files)} (expected {EXPECTED_FILES}), present in deps: {len(present)}")
    print(f"Running headers containing 'p (1)': {len(with_parens)} of {len(running)} (expected {EXPECTED_FILES})")
    print(f"control: headers counted by the v0.2.0 pattern: {len(V020_HEADER.findall(text))}")
    bare_cr = text.count("\r")  # 進捗の表示が混ざったか（CRLF は上で LF にした）
    print(f"bare CR in the output: {bare_cr} (expected 0)")
    ok = (
        completed.returncode == 0
        and binaries.count == totals.result_lines == EXPECTED_HEADERS
        and len(binaries.files) == EXPECTED_FILES
        and len(present) == EXPECTED_FILES
        and len(running) == len(with_parens) == EXPECTED_FILES
        and bare_cr == 0
    )
    print("all as expected" if ok else "MISMATCH")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
