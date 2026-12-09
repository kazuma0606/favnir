# DELE — Durable Evolutionary Loop Engineering

FAVNIR を改善対象にした、自律型ソフトウェア改善ループの実験。
構想は [docs/loop_engineering_design.md](../loop_engineering_design.md)（v0.1）を参照。

このディレクトリには、構想書から先の設計判断（ADR）と計測記録を置く。
Favnir 言語そのものの ADR は [docs/adr/](../adr/) にあり、番号は別。

## 現在地（2026-12-10）

- ブランチ: `exp/dele`（master から分岐。push はしていない）
- ベースラインのコミット: `599f477`（コードは v110.0.0）
- 推論: ローカル LLM（Ollama 0.40.21、`127.0.0.1:11435`）で検証を始める
- ループ基盤: `loop/`（Python 3.14、uv で管理、実行時の依存 0 件）。DELE v0.1.0 で骨組みを作成（`uv run --directory loop dele --help`）
- ベースライン計測: 済み（クリーンビルド 269 秒、再ビルド 12 秒、target 7.98 GB、G1〜G7 合格、G8 に既知の問題 1 件）
- ロードマップ 2 本: 概要レベルで承認（2026-12-10）
- DELE v0.1.0（`loop/` の骨組み）: 完了。[spec / plan / tasks](versions/v0.1.0/tasks.md)
- 次の作業: DELE v0.2.0（評価器）。v0.3.0（事前検査）は v0.2.0 と並行できる

## ロードマップ（2026-12-10 承認、概要レベル）

| ロードマップ | 内容 | 誰が進めるか |
|---|---|---|
| [roadmap-dele-v0.1-v1.0.md](roadmap/roadmap-dele-v0.1-v1.0.md) | ループ基盤の Walking Skeleton（DELE v0.1〜v1.0） | 人と Claude（対話） |
| [roadmap-v110.1-v111.0.md](../../versions/roadmap/roadmap-v110.1-v111.0.md) | favnir の Build Weight 1.0（v110.1〜v111.0） | ループ（できるまでは人と Claude） |

DELE の各バージョンの spec / plan / tasks は `docs/dele/versions/vX.Y.Z/` に、着手時に作る。

2026-12-10 のユーザー判断:

- favnir の版番号は v110.x の連番に続ける
- 版ごとに儀式的なテストを足す決まりはやめる（テストは振る舞いが変わるときだけ足す。既存のテストは消さない）
- 25 モジュールの二重コンパイルは、INVARIANTS I-3 と衝突しても解消する（I-3 の改訂文言は v110.6.0 の着手時に決める）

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
