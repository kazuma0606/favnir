"""G4 のゲートの関数を、本物の cargo で動かす（DELE v0.2.0 の完了条件の手作業の確認）。

本命のテストはメモリを使い果たすので、テスト名だけを差し替える。
使い方（リポジトリのルートで）:
    uv run --locked --project loop python docs/dele/measurements/scripts/g4_gate_check.py <候補> <target> <out の接頭辞>

ケースごとに <out の接頭辞>-<ケース> を結果の置き場にする（存在しないか空のディレクトリ）。
CLI には G4 のテスト名を差し替える口を出さないので、このスクリプトの中でだけ差し替える。
"""

import dataclasses
import sys

import dele.evaluator.gates as gates
from dele.evaluator.baseline import load_baseline, packaged_baseline_path
from dele.evaluator.model import GateId
from dele.evaluator.run import EvalOptions, default_eval_context, evaluate, prepare

CASES = (
    ("pass", "driver::v110000_tests::cargo_toml_version_is_110_0_0", "pass"),  # 無視されていない短いテスト
    ("ignored-failing", "driver::v160000_tests::version_is_16_0_0", "fail"),  # #[ignore] 付きで失敗する（--include-ignored で実行される）
    ("no-match", "driver::no_such_module::no_such_test", "fail"),  # 当たらない（0 件の実行）
)


def main() -> int:
    candidate, target, out_prefix = sys.argv[1:4]
    context = default_eval_context()
    text = packaged_baseline_path().read_text(encoding="utf-8")
    # G4 を既知の失敗にしない基準（この確認のためだけ）
    lines = [line for line in text.splitlines() if not line.startswith("G4 = ")]
    context = dataclasses.replace(context, baseline=load_baseline(context.evaluator.root, toml_text="\n".join(lines) + "\n"))
    ok = True
    for label, name, expected in CASES:
        gates.BOOTSTRAP_TEST = name
        gates.BOOTSTRAP_ARGS = ("test", "--locked", "--bin", "fav", "--", "--include-ignored", "--exact", name, "--test-threads=1")
        options = EvalOptions(candidate=candidate, target_dir=target, out=f"{out_prefix}-{label}", gates=(GateId.G4,))
        result = evaluate(prepare(options, context), context)
        g4 = result.gates[0]
        steps = [(step.exit_code, round(step.seconds, 1)) for step in g4.steps]
        print(f"{label}: status={g4.status.value} expected={expected} reason={g4.reason} details={g4.details} steps={steps}")
        ok = ok and g4.status.value == expected
    print("all as expected" if ok else "MISMATCH")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
