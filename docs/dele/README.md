# DELE — Durable Evolutionary Loop Engineering

FAVNIR を改善対象にした、自律型ソフトウェア改善ループの実験。
構想は [docs/loop_engineering_design.md](../loop_engineering_design.md)（v0.1）を参照。

このディレクトリには、構想書から先の設計判断（ADR）と計測記録を置く。
Favnir 言語そのものの ADR は [docs/adr/](../adr/) にあり、番号は別。

## 現在地（2026-12-17）

- ブランチ: `exp/dele`（master から分岐。push はしていない）
- ベースラインのコミット: `9f319ac`（favnir v110.0.1。2026-12-11 に `599f477`（v110.0.0）から取り直した。テスト名の集合は同じ）
- 推論: ローカル LLM（Ollama 0.40.21、`127.0.0.1:11435`）で検証を始める
- ループ基盤: `loop/`（Python 3.14、uv で管理、実行時の依存 0 件）。DELE v0.1.0 で骨組みを作成（`uv run --directory loop dele --help`）
- ベースライン計測: 済み（2026-12-09。クリーンビルド 269 秒、再ビルド 12 秒、target 7.98 GB、G8 に既知の問題 1 件。
  G4 の「合格」は 0 件の実行だったと 2026-12-10 に訂正）。指標の基準値は、評価器による完了確認の 3 回目（[計測記録 §5](measurements/2026-12-10-evaluator-baseline.md)）
- ロードマップ 2 本: 概要レベルで承認（2026-12-10）
- DELE v0.1.0（`loop/` の骨組み）: 完了。[spec / plan / tasks](versions/v0.1.0/tasks.md)
- DELE v0.2.0（評価器、`dele eval`）: 完了（2026-12-11。完了条件の読み替えは 2026-12-16 に承認）。[spec / plan / tasks](versions/v0.2.0/tasks.md)、
  [完了確認の計測記録](measurements/2026-12-10-evaluator-baseline.md)（基準コミット `9f319ac` で判定 `pass`、G4 は未検証）
- favnir v110.0.1（並列実行で競合するテストの修正）: 完了（2026-12-11）。DELE v0.2.0 の完了確認で見つけて差し込んだ
- DELE v0.2.1（評価器の直し。v0.2.0 のコードレビューから）: 完了（2026-12-16）。[spec / plan / tasks](versions/v0.2.1/tasks.md)、
  [評価し直しの記録](measurements/2026-12-10-evaluator-baseline.md)（§6。基準コミット `9f319ac` で判定 `pass`。target を使い回した 2 回目と、コードレビューの指摘を直した後の 3 回目も同じ）。
  ユーザーの判断で、v0.3.0（事前検査）の前に入れた
- DELE v0.3.0（事前検査、`dele precheck`。G3 の無視されたテストと G6 の `.fav` のテスト名）: 完了（2026-12-17。**規則の拡張は人の承認待ち**）。
  [spec / plan / tasks](versions/v0.3.0/tasks.md)、[計測記録](measurements/2026-12-16-precheck.md)（実物の対照 13 件、基準の一覧、新しい基準で基準コミットが `pass`、評価器の対照 C1〜C3）。
  ADR-003 §3 の草案とユーザーの判断から広げた規則と事前検査の終了コード 4 は、完了報告で承認を求める（ADR-003 §3 の「人の承認待ち」の列）
- 次の作業: DELE v0.3.0 のコードレビューの対応の確認とコミット、規則の拡張の承認、その後 DELE v0.4.0（状態ストア。ADR-005 から）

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

2026-12-15 に記録したユーザー判断:

- v0.2.0 のコードレビューで v0.3.0 に送った評価器の直しは、v0.3.0 とは別に v0.2.1 で先に直す
- 事前検査（v0.3.0）: `bootstrap_*` の `#[ignore]` を外す変更と `build.rs` の追加・変更は人の判断ゲートへ、`rust-toolchain.toml` の追加・変更は却下

2026-12-16 のユーザー判断:

- v0.2.0 の完了条件の読み替え（G4 の期待値を `known_failure` にする、G8 は既知の問題を除いて `pass`、評価器の固定を v0.6.0 に送る、判定が `pass` でも G4 は未検証）を承認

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
| [2026-12-10〜16](measurements/2026-12-10-evaluator-baseline.md) | 評価器（DELE v0.2.0）による基準コミットの評価。G4 の確認、不合格の原因、指標の基準値。v0.2.1 の評価し直し（§6） |
| [2026-12-16〜17](measurements/2026-12-16-precheck.md) | 事前検査（DELE v0.3.0）の実物の対照、基準の一覧（無視されたテスト名、`.fav` のテスト名）と照合、新しい基準での評価、メモリの見張り、評価器の対照 C1〜C3 |
