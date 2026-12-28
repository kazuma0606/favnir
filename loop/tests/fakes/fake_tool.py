"""偽の cargo、fav、wasm-pack（テスト専用）。

使い方: ``python fake_tool.py <シナリオの JSON> <cargo|fav|wasm-pack|rustc> <本物のツールの引数...>``

引数から「キー」（``build``、``test_run``、``check-compiler-default`` など）を決め、
シナリオの ``behaviors[キー]`` に書いた振る舞いをする。書いていなければ、何も出さずに終了コード 0。
呼ばれたことは、シナリオと同じディレクトリの ``calls.jsonl`` に 1 行ずつ追記する。

振る舞いのキー:
- ``exit``: 終了コード（既定 0）
- ``output``: 標準出力に書く文字列
- ``stderr``: 標準エラーに書く文字列
- ``write_files``: 候補のルートからの相対パス（/ 区切り）→ 中身。書き換えを起こすのに使う
- ``write_paths``: 絶対パス → 中身（git のメタデータの書き換えなど、候補の外を書き換えるのに使う）
- ``commands``: 候補のルートで実行するコマンド（argv のリスト）のリスト。失敗したら終了コード 99
- ``sleep``: 秒数（時間切れのテスト用）
- ``exe_bytes``: ``build`` のとき、``CARGO_TARGET_DIR/debug/`` に置く fav の実行ファイルの大きさ
- ``no_exe``: ``build`` のとき、真なら fav の実行ファイルを置かない（``[[bin]]`` の名前を変えた候補の役）
- ``binary_bytes``: ``test_no_run`` のとき、``CARGO_TARGET_DIR/debug/deps/`` に置くテストのバイナリ（``fav-test.exe``）の大きさ

シナリオの最上位の ``probe_env`` に書いた環境変数は、値（無ければ null）を ``calls.jsonl`` の ``env`` に記録する。
"""

import json
import os
import subprocess
import sys
import time
from pathlib import Path

TEST_BINARY = "fav-test.exe"


def cargo_key(args: list[str]) -> str:
    if args in (["-V"], ["--version"]):
        return "version"
    if args[:2] == ["build", "--locked"]:
        return "build"
    if args[:1] == ["clippy"]:
        return "clippy"
    if args == ["test", "--locked", "--no-run"]:
        return "test_no_run"
    if args == ["test", "--locked", "--no-fail-fast"]:
        return "test_run"
    if args == ["test", "--locked", "--", "--list"]:
        return "test_list"
    if args == ["test", "--locked", "--", "--list", "--ignored"]:
        return "test_list_ignored"
    if args[:4] == ["test", "--locked", "--bin", "fav"] and "--include-ignored" in args:
        return "bootstrap"
    return "unknown"


def fav_key(args: list[str]) -> str:
    file = Path(args[-1]).stem if args else ""
    if args[:1] == ["check"]:
        if "--legacy-check" in args:
            return f"check-{file}-legacy"
        return "check-compiler-default" if file == "compiler" else f"check-{file}"
    if args[:1] in (["lint"], ["fmt"], ["test"]):
        return f"{args[0]}-{file}"
    return "unknown"


def wasm_pack_key(args: list[str]) -> str:
    if args in (["-V"], ["--version"]):
        return "version"
    if args[:1] == ["build"]:
        return "build"
    return "unknown"


def main() -> int:
    scenario_path = Path(sys.argv[1])
    tool = sys.argv[2]
    args = sys.argv[3:]
    scenario = json.loads(scenario_path.read_text(encoding="utf-8"))
    if tool == "cargo":
        key = cargo_key(args)
    elif tool == "fav":
        key = fav_key(args)
    elif tool == "wasm-pack":
        key = wasm_pack_key(args)
    else:
        key = "version"
    record = {
        "tool": tool,
        "key": key,
        "args": args,
        "cwd": os.getcwd(),
        "target": os.environ.get("CARGO_TARGET_DIR"),
        "python_utf8": os.environ.get("PYTHONUTF8"),
        "env": {name: os.environ.get(name) for name in scenario.get("probe_env", [])},
    }
    with (scenario_path.parent / "calls.jsonl").open("a", encoding="utf-8") as calls:
        calls.write(json.dumps(record, ensure_ascii=False) + "\n")

    behaviors = scenario.get("behaviors", {})
    behavior = behaviors.get(f"{tool}:{key}", {})
    candidate = Path(scenario["candidate"])
    for relative, content in behavior.get("write_files", {}).items():
        path = candidate.joinpath(*relative.split("/"))
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content.encode("utf-8"))
    for absolute, content in behavior.get("write_paths", {}).items():
        with Path(absolute).open("ab") as file:  # 隠しファイル（Windows）でも書けるように、作り直さずに開く
            file.seek(0)
            file.truncate()
            file.write(content.encode("utf-8"))
    for command in behavior.get("commands", []):
        completed = subprocess.run(command, cwd=candidate, stdin=subprocess.DEVNULL, capture_output=True, check=False)
        if completed.returncode != 0:
            sys.stderr.buffer.write(completed.stderr)
            return 99
    if tool == "cargo" and key == "test_no_run":
        target = os.environ.get("CARGO_TARGET_DIR")
        if target and behavior.get("exit", 0) == 0:
            deps = Path(target) / "debug" / "deps"
            deps.mkdir(parents=True, exist_ok=True)
            (deps / TEST_BINARY).write_bytes(b"\0" * behavior.get("binary_bytes", 500))
    if tool == "cargo" and key == "build":
        if behavior.get("compiled", True):
            print("   Compiling fav v110.0.1", file=sys.stderr)
        target = os.environ.get("CARGO_TARGET_DIR")
        if target and behavior.get("exit", 0) == 0:
            debug = Path(target) / "debug"
            (debug / "deps").mkdir(parents=True, exist_ok=True)
            (debug / "deps" / "lib.rlib").write_bytes(b"\0" * 100)
            if not behavior.get("no_exe"):
                exe = debug / scenario.get("exe_name", "fav.exe")
                exe.write_bytes(b"\0" * behavior.get("exe_bytes", 1000))
    if behavior.get("sleep"):
        time.sleep(float(behavior["sleep"]))
    sys.stdout.buffer.write(behavior.get("output", "").encode("utf-8"))
    sys.stderr.buffer.write(behavior.get("stderr", "").encode("utf-8"))
    return int(behavior.get("exit", 0))


if __name__ == "__main__":
    raise SystemExit(main())
