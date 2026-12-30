# DELE — Durable Evolutionary Loop Engineering

FAVNIR を改善対象にした、自律型ソフトウェア改善ループの実験。
構想は [docs/loop_engineering_design.md](../loop_engineering_design.md)（v0.1）を参照。

このディレクトリには、構想書から先の設計判断（ADR）と計測記録を置く。
Favnir 言語そのものの ADR は [docs/adr/](../adr/) にあり、番号は別。

## 現在地（2026-12-30）

- ブランチは `exp/dele`。v0.6.1 と観察画面をマージした `1812fc7` まで push 済み
- ベースラインのコミット: `9f319ac`（favnir v110.0.1。2026-12-11 に `599f477`（v110.0.0）から取り直した。テスト名の集合は同じ）
- 推論先は実験用 Ollama（`127.0.0.1:11435`）の `qwen3-coder:30b`。[以前の観測](measurements/2026-12-09-local-llm.md)と今回の実験を区別し、実行時に版とモデルを確認する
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
- DELE v0.3.0（事前検査、`dele precheck`。G3 の無視されたテストと G6 の `.fav` のテスト名）: 完了（2026-12-17）。
  [spec / plan / tasks](versions/v0.3.0/tasks.md)、[計測記録](measurements/2026-12-16-precheck.md)（実物の対照 13 件、基準の一覧、新しい基準で基準コミットが `pass`、評価器の対照 C1〜C3）。
  広げた規則のうち却下の拡張は 2026-12-17 に承認、ほかは v0.3.1 で置き換えた
- DELE v0.3.1（事前検査の「人の判断ゲートへ」を、自動の通過（印）と却下に分ける）: 完了（2026-12-18。2026-12-17 のユーザーの判断による）。
  [spec / plan / tasks](versions/v0.3.1/tasks.md)、[計測記録 §9](measurements/2026-12-16-precheck.md)（実物の対照 28 件、C1〜C3 の変更での事前検査）。
  判定は `pass`・`reject` だけ（終了コード 4 は無い）。人が見るのは、規定回数を超えた不合格、版ごとの設計判断、マージの時の印のまとめだけ（ADR-003 §7）
- DELE v0.4.0（状態ストア、`dele state`）: 完了（2026-12-20）。[spec](versions/v0.4.0/spec.md)・[plan](versions/v0.4.0/plan.md)・[tasks](versions/v0.4.0/tasks.md)。
  [ADR-005](adr/005-state-store.md) に沿って実装し、[強制終了 200 回](measurements/2026-12-20-state-store.md)で確定通知を受けたイベントの欠落は 0 件。Windows 実機でのジャンクションの確認は持ち越し
- DELE v0.5.0（Worker の差し替え口、偽の Worker、作業ツリーへのパッチの適用）が完了（2026-12-20）。[spec](versions/v0.5.0/spec.md)・[plan](versions/v0.5.0/plan.md)・[tasks](versions/v0.5.0/tasks.md)。
  [実物の対照 8 件](measurements/2026-12-20-worker-controls.md)と試験用の子の中断で 9 シナリオを確認。正解は事前検査を通過。評価器の実行と変更の採用は次の版で扱う
- DELE v0.6.0（制御ループの一周）が完了（2026-12-28）。[ADR-006](adr/006-single-task-control.md) を承認。[spec](versions/v0.6.0/spec.md)・[plan](versions/v0.6.0/plan.md)・[tasks](versions/v0.6.0/tasks.md)。
  [正解パッチの実評価](measurements/2026-12-21-single-task.md)の 3 回目が合格し、候補を専用のローカル参照に保存。依存は 645 から 619 パッケージに減少。G4 は未検証、監視 5 件の再発と免除は 0 件
- DELE v0.6.1（観察用の読み取りと記録）が完了（2026-12-28）。[spec](versions/v0.6.1/spec.md)・[plan](versions/v0.6.1/plan.md)・[tasks](versions/v0.6.1/tasks.md)。
  [画面ごとの読み取り手順](measurements/2026-12-27-observation.md)と[実評価の履歴](measurements/data/2026-12-28-state-events.json)、[G3 の途中経過](measurements/data/2026-12-28-progress-g3.json)を用意した。状態の形式は `dele.state/1` のまま
- DELE v0.7.0（資源の事前確認と停止条件）が完了（2026-12-28）。[ADR-007](adr/007-run-limits.md)・[spec](versions/v0.7.0/spec.md)・[plan](versions/v0.7.0/plan.md)・[tasks](versions/v0.7.0/tasks.md)。
  [停止と再開の確認](measurements/2026-12-28-run-limits.md)、[再試行と判断待ちの見本](measurements/data/2026-12-28-retry-events.json)、[試行前の容量不足の見本](measurements/data/2026-12-28-limit-events.json)を記録した。
- DELE v0.8.0（偽の Worker の障害注入テスト）が完了（2026-12-29）。[spec](versions/v0.8.0/spec.md)・[plan](versions/v0.8.0/plan.md)・[tasks](versions/v0.8.0/tasks.md)。
  [9 シナリオの検証](measurements/2026-12-28-fault-injection.md)では、重複配送で保存が 1 回に限られ、強制終了後も指示を保って再開できた。観察画面用に [166 イベントの見本](measurements/data/2026-12-28-fault-events.json)と、[強制終了前後の 14 イベント](measurements/data/2026-12-28-crash-events.json)・[指示の原文](measurements/data/2026-12-28-crash-request.json)を用意した。
- DELE v0.9.0（Ollama Worker で Favnir v110.1.0 を試す）は実装と代替試験まで進み、実モデルでの検証待ち。[ADR-008](adr/008-isolated-ollama-worker.md)・[spec](versions/v0.9.0/spec.md)・[plan](versions/v0.9.0/plan.md)・[tasks](versions/v0.9.0/tasks.md)。
  2026-12-29 に設計を承認。Linux で制御し、候補の全コマンドを bubblewrap に分離する。2026-12-30 までに Linux で 1,321 件を確認。残る 16 件は Windows 固有。[実験前の調査](measurements/2026-12-29-ollama-preflight.md)で不足していた空き容量、GPU と `io_uring` の条件は未達。[検証記録](measurements/2026-12-29-ollama-validation.md)、[実験機の診断結果](measurements/data/2026-12-30-ollama-diagnostic.json)、[容量停止の 4 イベント](measurements/data/2026-12-29-ollama-limit-events.json)、[起動手順](../../loop/README.md#実験用の-ollamalinux)を用意した。
- DELE v1.0.0（Walking Skeleton 宣言）の準備を開始。[ADR-009](adr/009-walking-skeleton.md)・[spec](versions/v1.0.0/spec.md)・[plan](versions/v1.0.0/plan.md)・[tasks](versions/v1.0.0/tasks.md)。[6 項目のうち 4 項目を確認](measurements/2026-12-30-walking-skeleton.md)。残りは同じ評価器での基準の分離評価と実モデルの合否・報告。宣言は保留している。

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

2026-12-17 のユーザー判断:

- ループエンジニアリングは、人が介在しなくて済むように、ルールベースか AI エージェントで判断を組み立てる。候補ごとに人へ許可を求める設計にしない
  （「これだと結構な確率で人の許可を得に来る。ブランチを切っているのだから、あえて大量に人に流す必要はない」）
- 事前検査は、評価器が結果で捕まえられるものは通過（印を付けて記録）、評価を信用できなくするものは自動で却下（Worker が作り直す）。`build.rs` は通過にする（2026-12-15 の判断を改めた）。→ v0.3.1
- v0.3.0 で広げた規則のうち、却下の拡張（P2、P4、P6、P7、T2）は承認

2026-12-21 に決まったこと（[ADR-006](adr/006-single-task-control.md)）

- 基準と評価器のコミットを別々に固定する。合格した候補だけを専用のローカル参照に保存し、チェック済みの tasks.md はその候補だけに含める。保存の成否が不明なときは停止する。
- テスト 5 件の再発を報告で強調する。免除は 0 件で、不合格を保持する。新たな不安定性は基準でも調べる。

2026-12-28 に決まったこと（[ADR-007](adr/007-run-limits.md)）

- 各保存先で開始前 30 GB、処理中 15 GB、子孫のメモリは 12 GiB。Linux は監視、Windows は Job で制限する。確認できた試行の一時領域だけを片付ける。
- 一つの実行は 6 時間・3 試行まで。同じ木の再評価、環境の故障や資源の不足では止まり、3 回目の不合格で人の判断を待つ。
- G4 の見直しは ADR-008 に記録した。Windows 実機での Job、ロック、再解析ポイントの確認は持ち越す。

2026-12-29 に決まったこと（[ADR-008](adr/008-isolated-ollama-worker.md)）

- Linux の bubblewrap に候補の全コマンドを分離し、同じ環境の専用 Ollama を使う。変更できるのは Favnir の依存 3 件の削除と対応する lock の整理だけ。
- G4 の修正を確認できず、未検証を継続する。v1.0.0 宣言前の再検討は ADR-009 に記録した。実モデルによる合否と報告が得られるまで v0.9.0 は完了にしない。

2026-12-30 に決まったこと（[ADR-009](adr/009-walking-skeleton.md)）

- 既定の 6 項目と人の判断で確認する。AI 監査役の自動実行は次の段階へ送る。
- G4 は未検証のまま 1.0.1 で再検討する。期限の変更は v0.9.0 完了後、1.0.0 への版上げと同時に行う。

## ADR

| 番号 | タイトル | 状態 |
|---|---|---|
| [001](adr/001-scope-and-process.md) | ループ基盤をこのリポジトリに同居させ、従来の進め方を踏襲する | 提案（一部確定） |
| [002](adr/002-model-gateway-local-first.md) | 推論は差し替え可能な部品にし、ローカル LLM から始める | 提案（一部確定） |
| [003](adr/003-evaluator-trust-boundary.md) | 完了の判断は決定的な評価器が持ち、AI の監査はその上に重ねる | 提案 |
| [004](adr/004-disk-and-resource-budget.md) | ディスクと GPU を予算として扱い、ループの単位ごとに空きを確保する | 提案（一部確定） |
| [005](adr/005-state-store.md) | 状態はイベントの追記で残し、成果物を先に保存してから DB のトランザクションで確定する | 承認（2026-12-20） |
| [006](adr/006-single-task-control.md) | 評価器と基準を別々に固定し、合格した候補だけを専用のローカル参照に保存する | 承認（2026-12-21） |
| [007](adr/007-run-limits.md) | 試行ごとの資源確認、子孫の回収、停止と再試行の条件 | 承認（2026-12-28） |
| [008](adr/008-isolated-ollama-worker.md) | Linux での候補の分離と実験用 Ollama Worker | 承認（2026-12-29） |
| [009](adr/009-walking-skeleton.md) | Walking Skeleton の確認と G4 の次の見直し | 承認（2026-12-30） |

状態機械とイベントの永続化は ADR-005 に、単一の書き手の再開手順は ADR-006 に記載。並列化したときの lease / fencing とバックアップからの復旧は未決定。

## 計測記録

| 日付 | 内容 |
|---|---|
| [2026-12-09](measurements/2026-12-09-local-llm.md) | ローカル LLM 2 モデル（`qwen2.5-coder:14b`、`qwen3-coder:30b`）の速度と品質 |
| [2026-12-09](measurements/2026-12-09-baseline.md) | ベースライン（ビルド・テスト・必須ゲート G1〜G8、改善の候補） |
| [2026-12-10〜16](measurements/2026-12-10-evaluator-baseline.md) | 評価器（DELE v0.2.0）による基準コミットの評価。G4 の確認、不合格の原因、指標の基準値。v0.2.1 の評価し直し（§6） |
| [2026-12-16〜18](measurements/2026-12-16-precheck.md) | 事前検査（DELE v0.3.0）の実物の対照、基準の一覧（無視されたテスト名、`.fav` のテスト名）と照合、新しい基準での評価、メモリの見張り、評価器の対照 C1〜C3。§9 は v0.3.1 の規則での実物の対照 28 件 |
| [2026-12-20](measurements/2026-12-20-state-store.md) | 状態ストア（DELE v0.4.0）の強制終了 200 回、確定済みのイベントと開き直しにかかった時間 |
| [2026-12-20](measurements/2026-12-20-worker-controls.md) | 偽の Worker とパッチ適用（DELE v0.5.0）の対照、作業ツリーの分離と掃除、事前検査と記録の照合 |
| [2026-12-21〜28](measurements/2026-12-21-single-task.md) | 1 タスクの実評価（DELE v0.6.0）、基準との対照と保存の照合 |
| [2026-12-27〜28](measurements/2026-12-27-observation.md) | 観察画面で使うコマンド、イベントと Worker の成果物、ゲートの途中経過（DELE v0.6.1） |
| [2026-12-28](measurements/2026-12-28-run-limits.md) | 容量不足、再試行と人の判断待ちの見本、プロセス回収と実環境での停止（DELE v0.7.0） |
| [2026-12-28〜29](measurements/2026-12-28-fault-injection.md) | 偽の Worker の 9 シナリオ、強制終了と再開、観察画面の読み取り確認（DELE v0.8.0） |
| [2026-12-29](measurements/2026-12-29-ollama-preflight.md) | DELE v0.9.0 の実験前の実行条件と Worker に渡す依存関係の範囲 |
| [2026-12-29](measurements/2026-12-29-ollama-validation.md) | DELE v0.9.0 の試行前停止、分離した基準の入力と代替試験 |
| [2026-12-30](measurements/2026-12-30-walking-skeleton.md) | DELE v1.0.0 の 6 項目の確認、[人向け報告](measurements/2026-12-30-walking-skeleton-report.md)と実験記録の照合手順 |
