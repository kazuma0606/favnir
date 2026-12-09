# DELE — Durable Evolutionary Loop Engineering

FAVNIR を改善対象にした、自律型ソフトウェア改善ループの実験。
構想は [docs/loop_engineering_design.md](../loop_engineering_design.md)（v0.1）を参照。

このディレクトリには、構想書から先の設計判断（ADR）と計測記録を置く。
Favnir 言語そのものの ADR は [docs/adr/](../adr/) にあり、番号は別。

## 現在地（2026-12-09）

- ベースラインのコミット: `55f2ede`（v110.0.0 + 構想書）
- 推論: ローカル LLM（Ollama 0.40.21、`127.0.0.1:11435`）で検証を始める
- ループ基盤の実装言語: Python（uv で管理）。`loop/` に置く（未作成）
- ベースライン計測: 済み（クリーンビルド 269 秒、再ビルド 12 秒、target 7.98 GB、G1〜G7 合格、G8 に既知の問題 1 件）
- 次の作業: 偽の Worker による最小の一周

## ADR

| 番号 | タイトル | 状態 |
|---|---|---|
| [001](adr/001-scope-and-process.md) | ループ基盤をこのリポジトリに同居させ、従来の進め方を踏襲する | 提案（一部確定） |
| [002](adr/002-model-gateway-local-first.md) | 推論は差し替え可能な部品にし、ローカル LLM から始める | 提案（一部確定） |
| [003](adr/003-evaluator-trust-boundary.md) | 完了の判断は決定的な評価器が持ち、AI の監査はその上に重ねる | 提案 |
| [004](adr/004-disk-and-resource-budget.md) | ディスクと GPU を予算として扱い、ループの単位ごとに空きを確保する | 提案（一部確定） |

予定（構想書 §14.4）: 状態機械、Checkpoint のスキーマ、イベントのスキーマ、永続化の順序、冪等性、lease / fencing、障害からの復旧。

## 計測記録

| 日付 | 内容 |
|---|---|
| [2026-12-09](measurements/2026-12-09-local-llm.md) | ローカル LLM 2 モデル（`qwen2.5-coder:14b`、`qwen3-coder:30b`）の速度と品質 |
| [2026-12-09](measurements/2026-12-09-baseline.md) | ベースライン（ビルド・テスト・必須ゲート G1〜G8、改善の候補） |
