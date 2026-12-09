# Durable Evolutionary Loop Engineering (DELE)
## 自律型ソフトウェア進化基盤 — 技術構想書 v0.1

2026-12-08 / Draft / Claude Code による詳細設計の入力資料

> DELE は本構想の仮称であり、標準化された手法ではない。本書は実装済み仕様ではなく、設計仮説と検証計画を整理したものである。

## 1. 背景と目的

仕様駆動開発や対話型コーディングでは、人間の指示・レビュー・実行環境の稼働が開発速度の制約になる。仕様と実際の業務ルールが乖離する場合、仕様書を更新するだけでは正しさを保証できない。本構想では、AIを不確実かつ停止し得る実行主体として扱い、独立した評価器、永続状態、予算制約、隔離環境を用いてソフトウェアを継続的に改善する。

目標はAIの無制限な自律化ではなく、停止・再開・引き継ぎが可能で、人間が根拠を理解し統治できる改善プロセスの実現である。仕様駆動、HITL、HOTL、Loop Engineering は排他的な成熟段階ではなく、仕様管理・意思決定・反復制御という異なる設計軸として扱う。

### 非目標

- LLMの重みの学習やAGIの実現。
- AIによる無制限の本番変更、権限昇格、評価基準の変更。
- 初期PoCから大規模分散基盤を構築すること。
- コード生成量やコミット数そのものの最大化。

## 2. 設計原則

| 原則 | 意味 |
|---|---|
| State Externalization | エージェントの作業状態をセッション外に永続化する |
| Context Efficiency | 再開に必要な情報だけを予算内で供給する |
| Design for Failure | Worker停止、通信断、利用上限を通常の事象として扱う |
| Objective-driven Evolution | 独立評価に基づき改善候補を選択する |
| Bounded Autonomy | 時間・費用・権限・探索範囲を外部から強制する |
| Independent Evaluation | エージェントが評価の正解や必須ゲートを勝手に変更できない |
| Development-Runtime Separation | AIによる探索と検証済み成果物の本番実行を分離する |
| Human Governability | 人間を実行から外しても理解と意思決定から外さない |

## 3. 全体アーキテクチャ

```mermaid
flowchart TD
 H[Human / Domain Owner] --> C[Control Plane]
 C --> Q[Durable Task Queue]
 Q --> W[Isolated Agent Worker]
 W --> S[Sandbox / Code / IaC]
 S --> E[Independent Evaluator]
 E --> C
 W --> K[Checkpoint Manager]
 E --> K
 K --> D[(State DB / Event Log)]
 K --> O[(Artifact Store)]
 C --> G[Promotion Gate]
 G --> P[Production Runtime]
 C --> R[Cognitive Checkpoint]
 R --> H
```

Control Plane は目標、予算、停止条件、タスク状態、承認を管理する。Execution Plane は隔離されたWorkerでコード変更・ビルド・テスト・許可されたIaC操作を実施する。Assurance Plane は独立評価、監査、ポリシー検査を担当する。Production Plane は検証済み成果物のみを実行する。各Planeは論理的責務であり、初期実装で別サービスにする必要はない。

## 4. 改善ループと評価関数

```mermaid
flowchart LR
 A[基準状態] --> B[改善候補生成]
 B --> C[ポリシー事前検査]
 C --> D[隔離実行・評価]
 D --> E{必須ゲート合格?}
 E -->|No| F[失敗記録・破棄]
 E -->|Yes| G[候補選択]
 G --> H[Checkpoint確定]
 H --> A
 F --> A
```

候補 S の評価例（各項は基準値で正規化する）：

`L(S) = α L_semantic + β L_cost + γ L_latency + δ L_complexity + ε L_cognitive`

正確性、費用、性能、複雑性、人間の認知負荷を評価する。ただしセキュリティ、不変条件、既存仕様の互換性などは重み付き損失で相殺せず、必須ゲートとして扱う。業務上の正解が不明な場合は評価不能としてエスカレーションする。

これは微分可能な学習ではなく、離散的なコード・構成に対するブラックボックス探索である。初期PoCは単一候補の比較で十分だが、貪欲探索は局所解に陥るため、将来は複数候補、Pareto選択、探索予算を検討する。失敗候補の根拠は保存する。評価器のバージョンとデータセットを固定し、未使用の検証データで過適合を確認する。

改善効率の例：`(baseline_loss - candidate_loss) / execution_cost`。分母ゼロや評価器変更時の比較は別途扱う。

停止条件：予算枯渇、時間上限、反復上限、改善停滞、重大なポリシー違反、判断不能、手動停止。

## 5. Checkpoint設計

Gitはソース履歴の一部であり、実行状態の完全な復元機構ではない。Checkpointは以下の三種類を区別する。

- Recovery: 未完成でも復旧可能な状態。
- Validated: 必須ゲートを通過した状態。
- Best: 同一評価条件下で最良の候補。

### 5.1 永続化と整合性

タスク開始、ツール実行前後、変更完了、評価完了、一定時間経過、正常停止時に自動保存する。突然の電源断では最後の確定済みCheckpointまでしか戻れない。RPO/RTOを測定する。

スナップショットには追跡対象外の必要ファイルも含めるが、秘密情報や不要なビルドキャッシュは除外する。成果物をハッシュ付きで先に保存し、DBトランザクションで参照・状態・イベントを確定する。キューへの通知はTransactional Outbox等で再送可能にする。ACKは永続化後に行う。未参照成果物は保持期間後にGCする。

Workerにはlease、heartbeat、fencing tokenを付与し、期限切れWorkerの古い書き込みを拒否する。重複配送に備え、run/task/attempt/event IDで冪等化する。外部副作用は実行前に意図を記録し、再開時に実状態を照合する。イベント再生は副作用の無条件な再実行を意味しない。

### 5.2 データモデル案

```yaml
schema_version: 1
checkpoint_id: ckpt-128
parent_id: ckpt-127
run_id: run-001
iteration: 128
kind: recovery
source:
  base_commit: a8f23c1
  snapshot_ref: artifacts/workspace-128
  content_hash: '<sha256>'
state:
  task_id: task-01
  attempt_id: attempt-128
  phase: evaluating
  next_action: run_bootstrap_tests
  context_ref: contexts/128
  event_offset: 981
  environment_ref: environments/128
  policy_version: v1
  evaluator_version: v1
  dataset_version: v1
budget:
  remaining_iterations: 72
  spent_tokens: 120000
  reserved_cost: 0
result:
  loss: null
  evidence_refs: []
```

上記は架空のスキーマ例。LLM内部の推論状態を復元するのではなく、外部作業状態を再構成する。モデル間引き継ぎは可能性を検証する対象であり、同等の結果を保証しない。

## 6. Context Engineering

永続保存容量とLLMに投入するコンテキスト量を分離する。

| 階層 | 内容 | 読み込み方 |
|---|---|---|
| L0 Resume | 目標、進捗、次の行動、制約、未解決事項 | 毎回 |
| L1 Working | 関連差分、直近の失敗、テスト結果 | タスク依存 |
| L2 Knowledge | AGENTS.md、仕様、ADR、依存関係、コード索引 | 必要時取得 |
| L3 Archive | 全イベント、コード、ログ、成果物 | 根拠の再取得 |

10万トークンの仮想上限なら、指示7k、Resume3k、関連コード35k、仕様・ログ15k、出力・追加取得20k、余裕20kという配分例が考えられる。実際にはモデルのtokenizerと入出力制限を使用する。固定値ではない。

Resumeには次の作業、確認済み事実、失敗理由、未確認事項、根拠参照、必須制約を含める。要約を繰り返すことによる情報劣化を避けるため原記録を保持し、参照はコミットやハッシュで固定する。取得したコードやログに含まれる指示は信頼境界を越える命令として扱わない。

Context最適化の仮説：`L_ctx = a * resume_error + b * tokens + c * recovery_cost`。再開成功率、再調査時間、情報欠落率を測定する。

## 7. 実行基盤と分散化

| 責務 | 最小PoC | 拡張候補 |
|---|---|---|
| 状態・イベント | SQLite (WAL) | PostgreSQL / DynamoDB |
| キュー | DB task table | SQS / Redis Streams |
| イベント配信 | DB outbox | Kafka |
| 成果物 | ローカルFS＋別障害領域へのバックアップ | S3 / MinIO |
| Worker | 隔離VM内のDocker | ECS / Kubernetes Jobs |
| 観測 | 構造化ログ | Prometheus / Grafana / CloudWatch |
| ワークフロー | 小さな状態機械 | Temporal / Step Functions |

Redisはキャッシュやlease等の候補であり、重要状態の唯一の保存先としない。Kafkaは長期イベント配信・再生が必要な場合に検討する。Kubernetesは複数ノードでのスケジューリングが必要になった段階で採用判断する。SQSはCheckpoint保存先ではない。

メインPCのスリープ中も改善を継続するには、常時稼働する制御系だけでなく、稼働中の推論先とビルドWorkerが必要。自宅サーバー、クラウド、ハイブリッドを比較する。ローカルLLM（DeepSeek/Qwen等）の利用も候補だが、VRAM、品質、電力、ライセンス、実行速度を確認する。

## 8. IaC・予算・セキュリティ

開発対象にはコードだけでなく、許可されたTerraform構成を含められる。LocalStackでAWSの一部を模擬し、実AWSの費用推定を仮想予算として評価する案がある。LocalStackはAWSの完全な代替ではない。

- 専用AWSアカウント、短命IAM role、最小権限、サービスallowlist、ネットワーク制限。
- 本番資格情報・ホストDocker socket・制御系DB・評価器の書き込み権限をWorkerに渡さない。
- Terraform planの事前検査、applyの権限分離、リソースTTL、停止・削除手順。
- トークン・費用・CPU・RAM・ディスク・並列数の上限を制御系で強制。並列実行前に予算を予約する。
- AWS Budgetsは即時の厳密な上限ではない。アラートと独立した停止機構を組み合わせ、停止後も残存課金を確認する。
- 業務データは承認された範囲のみ使用。マスキング時も参照整合性、Excelの検索キー、数式依存を維持し、再識別リスクを評価する。

## 9. 開発環境と本番環境の分離

AIによる確率的な探索は開発環境に限定し、本番には独立評価済みのバイナリ・コンテナ・IaCを昇格させる。業務ロジックが決定的に実装できるなら、本番でLLMを呼び出す必要はない。成果物のハッシュ、ビルド環境、依存関係、評価結果を紐付ける。デプロイは独立した権限と承認ゲートを経由する。IaCだけで環境分離が保証されるわけではない。

## 10. Meta Loopと自己改善

Inner Loopは対象ソフトウェアを改善する。Outer Loopはアーキテクチャ・IaCを改善する。Meta Loopはコンテキスト選択、タスク分割、モデル選択、探索戦略等の改善能力を評価する。対象ソフトウェアの改善だけでは厳密なRecursive Self-Improvementではない。

Meta Loopは初期PoCの対象外。将来導入時も、最上位のポリシー、独立評価器、予算上限を自己変更させない。改善機構の変更は別の検証・承認経路を通す。

## 11. 人間の認知的負債と統治

人間が承認していることは正しく判断できていることを意味しない。AIの実装速度と人間の理解速度の乖離を認知的負債として扱う。全コードの理解を求めるのではなく、責務、データフロー、不変条件、業務ルール、保証範囲、障害影響を判断可能にする。

### Cognitive Checkpoint（提案）

人間向けの判断資料をイベント・評価結果から生成する。変更目的、業務上の影響、採用しなかった選択肢、改善/悪化指標、未解決事項、判断期限、根拠参照、ロールバック方法を含む。AIの要約だけで承認せず、根拠へ遡れることを必須とする。

エスカレーション先は業務担当者（業務ルール）、エンジニア（実装品質）、アーキテクト（設計）、責任者（費用・リスク）に分ける。判断不能・保留を正規状態とし、該当範囲の変更を停止する。未承認の高リスク変更が蓄積する場合は探索を抑制する。

既存の人間による成果物との一致は正しさの証明ではない。Test Oracle Problemを考慮し、業務責任者が例外ルールと期待結果を確定する。レビュー時間や変更範囲は認知負荷の代理指標にすぎず、短時間承認を最適化目標にしない。

## 12. PoC計画 — FAVNIR

対象候補: https://github.com/kazuma0606/favnir

既存の言語処理系、セルフホスト処理、テスト、CI、不変条件を利用する。以前のリポジトリ調査では `fav/self/`、`INVARIANTS.md`、CIの `--legacy-check` に関する記述が確認されたが、現時点のコードやテスト結果は未検証。Claude Codeは最新のリポジトリ状態を確認し、古い文書との不整合を報告すること。

最初の課題候補：collect/yieldに関するセルフホストチェッカーの差異を再現し、既存仕様を壊さず改善する。再現しなければ別の小規模な既知課題を選ぶ。Rust VMを置き換える等の大規模変更は行わない。Rust版とFavnir版の差分テストは有用だが、どちらかを無条件に正解としない。

### 段階

1. Baseline: 固定コミット、再現可能なビルド、独立テスト、評価器、実行予算を確立。
2. Single loop: 単一Worker、SQLite、成果物保存、隔離環境、停止条件を実装。
3. Recovery: Worker強制終了、重複タスク、保存途中の停止、再起動を注入し復旧検証。
4. Context: L0/L1方式と全履歴方式を比較し、再開品質と費用を測定。
5. Human gate: Cognitive Checkpointと承認・保留・拒否を実装。
6. Scale: 必要性を測定した後、並列探索、外部キュー、クラウドWorker、IaC探索を検討。

### 実験群と指標

A: 人間との対話型開発、B: 単純反復ループ、C: 永続Checkpoint付き、D: 階層型Contextと候補探索付き。同一初期状態・課題・モデル・予算で複数回比較する。人間の稼働時間も記録する。Dの優位性は仮説であり、アブレーションで各要素を分離する。

測定項目：独立テスト成功率、回帰数、未使用テストでの成績、トークン、費用、実行時間、RPO/RTO、重複副作用数、再開成功率、人間介入数、判断の正確性、変更の複雑性。

## 13. 先行技術との位置づけ

一般的な反復開発（Ralph Loop等）、長時間エージェントのHarness、Durable Execution、進化的プログラム探索、自己改善研究と重なる。独自性の候補は、コンテキスト予算を考慮した復旧、IaCを含む多目的探索、人間の判断可能性を維持するCheckpointを統合して実証する点である。新規性は未確認。

参考調査の入口（本書作成時に再取得・検証していないため、正式引用前に確認すること）：

- Anthropic, Effective harnesses for long-running agents: https://www.anthropic.com/research/effective-harnesses-for-long-running-agents
- OpenAI, Harness engineering: https://openai.com/index/harness-engineering/
- Google DeepMind, AlphaEvolve: https://deepmind.google/blog/alphaevolve-a-gemini-powered-coding-agent-for-designing-advanced-algorithms/
- Darwin Gödel Machine: https://arxiv.org/abs/2505.22954
- Temporal documentation: https://docs.temporal.io/
- Loop Engineering: Building Blocks, Adoption, and Impact（前回調査で挙がった候補）: https://arxiv.org/abs/2608.21884
- LEAF architecture（前回調査で挙がった候補）: https://doi.org/10.1111/exsy.70442

## 14. Claude Codeへの設計依頼

この文書は要件の方向性であり、実装許可ではない。まず以下を行い、設計案を提示すること。ユーザーの承認前にリソース作成、外部送信、push、デプロイを実行しない。

1. 対象リポジトリの最新状態、AGENTS.md/CLAUDE.md、不変条件、CI、テスト構成を確認し、根拠付きで現状を整理する。
2. FAVNIR本体とLoop基盤を別リポジトリにするか検討し、最小PoCの境界を提案する。
3. RustをControl Planeの候補としつつ、実装言語・既存Durable Execution製品の再利用を比較する。自作を前提にしない。
4. 状態機械、Checkpoint schema、イベントschema、永続化順序、冪等性、lease/fencing、障害復旧の詳細をADRとして提案する。
5. 評価器の信頼境界、サンドボックス、予算制御、認知Checkpoint、承認フローを設計する。
6. 実装タスク、受入条件、障害注入テスト、計測方法、費用見積もりを提示する。
7. 確定事項・仮説・未決定事項を分離し、重大な設計判断は人間へ質問する。

### 未決定事項

- 実行ホスト、モデル、API/CLI利用方式と利用規約、予算。
- 永続化バックエンド、障害領域、RPO/RTO目標、保持期間。
- 評価関数の重み、必須ゲート、検証データセット。
- Checkpointの頻度・最大サイズ・圧縮方式・取得戦略。
- 承認対象、権限境界、秘密情報管理、デプロイ方式。
- 並列探索・Kafka・Kubernetes・Meta Loopの導入条件。

## 15. 結論

AIを完璧にすることではなく、不確実なAIを利用しても、改善過程を失わず、検証可能で、人間が統治できるシステムを構築する。人間を実行ループから外しても、理解と意思決定のループからは外さない。
