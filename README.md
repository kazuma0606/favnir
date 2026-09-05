# Favnir

**Favnir** はデータパイプラインの構築・解析に特化した、型安全なパイプラインファースト言語です。

SAP・DB・CSV・API——それぞれ「接続」はできても、型がなく、境界が見えず、スキーマ変更が静かに下流を壊す。
Favnir は型とエフェクトで境界を引き、パイプラインを設計図として表現できる言語です。

---

## クイックスタート

```bash
git clone https://github.com/kazuma0606/favnir
cd favnir/fav
cargo build --release
export PATH="$PATH:$(pwd)/target/release"
```

```bash
fav new myproject       # プロジェクト作成
fav run pipeline.fav    # 実行
fav check pipeline.fav  # 型チェック
fav test pipeline.fav   # テスト
fav fmt pipeline.fav    # フォーマット
fav lint pipeline.fav   # 静的解析
```

---

## コード例

SAP BusinessPartner を取得し、GDPR マスキングして Snowflake に保存する pipeline:

```favnir
pipeline sap_partner_sync !SapOData !Snowflake {
    stage Fetch {
        bind client <- ctx.sap.connect("BusinessPartner")
        bind result <- client.query_builder<BusinessPartner>()
            |> QueryBuilder.filter("Country eq 'JP'")
            |> QueryBuilder.page(1000, 0)
            |> client.execute
    }
    |> stage Mask {
        bind masked <- List.map(result.value, fn(p) -> mask(p.Email))
    }
    |> stage Save {
        bind _ <- Snowflake.insert("partner_masked", masked)
    }
}
```

テスト時は `Ctx.mock()` で本番接続なしにパイプライン全体を検証できます:

```favnir
fn test_sync(ctx: AppCtx) -> Result<Bool, String> {
    bind mock <- Ctx.mock(MockSapClient.empty(), MockSnowflake.empty())
    bind _    <- sap_partner_sync(mock)
    Result.ok(true)
}
```

---

## 主な機能

**言語コア**
- 型チェッカー（ジェネリクス・HM 型推論・境界付きジェネリクス `T with Ord`）
- パターンマッチ（ネスト・ガード・or-pattern・list-pattern）
- 名目型ラッパー（`type Email(String) where |v| String.contains(v, "@")`）
- `interface` / `impl` — 型クラス的な多態性
- `par [A, B] |> Merge` — 並列 stage 実行

**Capability Context**
- 副作用は `ctx: AppCtx` 引数で表現。`capability 引数がなければ純粋` が言語レベルで保証される
- `Ctx.build()` で本番設定を注入、`Ctx.mock()` でテスト用スタブに差し替え

**CLI ツール**
- `fav run` / `fav check` / `fav test` / `fav fmt` / `fav lint`
- `fav explain --lineage` — パイプライン依存関係の静的可視化
- `fav infer --from sap --metadata <url>` — SAP `$metadata` から型を自動生成
- `fav doc` — `///` コメントから Markdown ドキュメント生成
- `fav bench` / `fav profile` / `fav watch` / `fav repl`

**Rune エコシステム**
- SAP OData（BusinessPartner / SalesOrder / Material / PurchaseOrder / JournalEntry）
- Snowflake / PostgreSQL / DuckDB / Redis / DynamoDB
- AWS（S3 / SQS / Secrets Manager）/ Azure Blob / GCP BigQuery
- Kafka / HTTP / gRPC / GraphQL / LLM（Claude / OpenAI）

**セルフホスト**
- コンパイラ・型チェッカー・CLI を Favnir 自身で実装（`fav/self/`）
- Bootstrap 検証: `bytecode_A == bytecode_B` を CI で毎回確認

---

## なぜ Favnir を作ったのか

Favnir が生まれるまでに 2 つの試みがありました。

**RINQ**（Rust 版 LINQ クレート）では「なぜライブラリではなく言語が必要なのか」という問いに行き当たりました。
**ForgeScript**（Rust ラッパー言語）では、汎用言語として維持するには範囲が広すぎました。

「データパイプライン」に絞ることで、コンパイラが `stage` と `seq` の構造を理解し、
エフェクトの静的追跡・リネージ可視化・型安全な依存注入が実現できました。

> 失敗から学んだ核心：「スコープを絞ることが言語の強さになる」

---

## 現在の状態

**v100.0.0 — Favnir SAP Platform 1.0 宣言（2026-09-04）**

- テスト数: **4,279 件**（0 failures）
- `cargo install fav --version "100.0.0"`

バージョン履歴は [CHANGELOG.md](./CHANGELOG.md)、マイルストーン一覧は [MILESTONE.md](./MILESTONE.md) を参照。

---

## リポジトリ構成

```
favnir/
  fav/          コンパイラ・VM・CLI ツールチェーン（Rust）
  fav/self/     Favnir 製セルフホストコンパイラ・型チェッカー
  runes/        標準 Rune ライブラリ（Favnir）
  site/         リファレンスサイト（Next.js）
  infra/        インフラ（Terraform / AWS）
  versions/     バージョン履歴・ロードマップ・言語仕様
```

---

## 対応プラットフォーム

| OS | 状態 | 備考 |
|----|------|------|
| Windows (MSVC) | サポート | `.cargo/config.toml` に `/utf-8` フラグ設定済み |
| Linux / WSL | サポート | `export CXXFLAGS=` を `~/.bashrc` に追加 |
| macOS | 非対応 | 将来対応予定 |

---

## バージョン履歴インデックス

主要マイルストーン一覧。詳細は [CHANGELOG.md](./CHANGELOG.md) を参照。

| バージョン | マイルストーン | 主な機能 |
|---|---|---|
| v14.6.0 | Azure Blob Storage Rune | Azure Blob / AzureBlob（v14.5.0 も含む） |
| v25.0 | v25.0 Milestone | v1 release 相当の安定化 |
| v26.0 | v26.0 Milestone | 言語安定化 |
| v27.0 | v27.0 Milestone | 追加 Rune |
| v28.0 | v28.0 Milestone | Data Lakehouse（v28.0.0） |
| v29.0 | v29.0 Milestone | Observability First（v29.0.0） |
| v30.0 | v30.0 Milestone | Ecosystem Maturity 宣言 |
| v31.0 | v31.0 Milestone | Real-World Readiness |
| v32.0 | v32.0 Milestone | Language Polish |
| v33.0 | v33.0 Milestone | Language Power |
| v34 | v34 Milestone | v34 Performance（v34.5 ctx migration series） |
| v35 | v35 Milestone | v35 Production Ready |
| v36.0 | Deployment Story | デプロイ戦略（Deployment Story） |
| v37.0 | Data Quality First | Data Quality / データ品質 |
| v38.0 | Multi-Source ETL | 複数ソース統合 |
| v39.0 | Intelligence & Assistance | AI 支援 ETL |
| v40.0 | Enterprise Governance | ガバナンス |
| v41.0 | Streaming Foundations | streaming 基盤 |
| v42.0 | Type Precision | 型精度向上 |
| v43.0 | Real-Time Power | リアルタイム処理 |
| v44.0 | Language Expressiveness | 言語表現力（v44.0） |
| v45.0 | Precision & Flow | 精度とフロー（v45.0） |
| v46.0 | Language Refinement | 言語精錬 |
| v47.0 | Developer Experience | 開発者体験 1.0 |
| v48.0 | Standard Library 2.0 | stdlib 拡充 |
| v49.0 | Module & Package 2.0 | モジュール・package system（fav add） |
| v50.0 | Language Maturity | 言語成熟 |
| v51.0 | DX 3.0 | Developer Experience 3.0 |
| v52.0 | Performance & Scale | パフォーマンス・スケール |
| v53.0 | Data Quality | データ品質 2.0 |
| v54.0 | Integration Sprint | 統合スプリント |
| v54.1 | Production 3.0 準備 | v54.1 安定化 |
| v54.6 | Production 3.0 | Production 3.0 宣言 |
| v55.0 | Production 3.0 | 本番運用 3.0（Production 3.0） |
| v56.0 | Streaming Native 2.0 | ネイティブストリーミング 2.0 |
| v57.0 | Language Power 2.0 | 言語パワー 2.0 |
| v58.0 | Enterprise Security | セキュリティ強化 |
| v59.0 | Governance & Deployment 2.0 | ガバナンス 2.0 |
| v59.7 | Enterprise 1.0 | エンタープライズ 1.0 |
| v60.0 | Enterprise 1.0 | Enterprise 1.0 宣言 |
| v61.0 | Developer Experience 2.0 | DX 2.0 |
| v62.0.0 | Language Polish | 言語磨き（v62.0.0） |
| v63.0.0 | AOT Native | AOT ネイティブコンパイル（v63.0.0）、native build |
| v64.0.0 | Incremental & Scale | インクリメンタルコンパイル（v64.0.0） |
| v65.0 | Performance 1.0 | パフォーマンス 1.0 |
| v66.0 | Math & Science | 数値計算（v66.0） |
| v67.0 | AI-Native | AI ネイティブ統合（v67.0） |
| v68.0 | Developer Intelligence | 開発者インテリジェンス（v68.0） |
| v69.0 | Distributed Favnir | 分散実行 |
| v70.0 | Intelligent ETL | インテリジェント ETL（v70.0）、NaN-boxing、pushdown / プッシュダウン |
| v71.0 | Language Complete | 言語完成 |
| v72.0 | Type System 2.0 | 型システム 2.0（v72.0） |
| v73.0 | Developer Experience 2.0 | DX 2.0 宣言（v73.0）、coverage / カバレッジ、DAP / デバッガー |
| v74.0 | Production Proven | 本番実績 |
| v75.0 | Favnir 2.0 | Favnir 2.0 宣言（v75.0） |
| v76.0 | Temporal | 時系列処理、Temporal |
| v77.0 | Provenance | データ来歴（Provenance） |
| v78.0 | Verifiable Pipelines | 検証可能パイプライン（v78.0） |
| v79.0 | Execution Effects | エフェクト実行（Execution Effects） |
| v80.0 | Favnir 3.0 | Favnir 3.0 宣言 |
| v82.0 | QualityGate | 品質ゲート |
| v83.0 | ContractRegistry | 契約レジストリ |
| v84.0 | fav observe | 観測コマンド（fav observe）、OpenTelemetry / OTel、orchestrate / DAG |
| v85.0 | Favnir 4.0 | Favnir 4.0 宣言、VM in Favnir |
| v90.0 | SAP Integration | SAP Integration 1.0、SapQueryClient / OData Query |
| v92.0 | SAP Advanced | SAP Advanced 機能、Metadata Infer |
| v95.0 | SAP Advanced | SAP Advanced Platform |
| v96.0 | SAP Real-time | SAP Real-time データ処理（SAP Real-time） |
| v97.0 | SAP Multi-system | SAP Multi-system 連携 |
| v98.0 | SAP Workflow 1.0 | SAP ワークフロー（SAP Workflow 1.0） |
| v99.0 | SAP Analytics | SAP Analytics 1.0 |
| v100.0 | Favnir SAP Platform 1.0 | schema / effect inference / bounded generics、streaming / native |

**言語機能キーワード**: f-string（`f"`）、record spread（`...`）、bounded generics、effect inference、package system、schema、streaming、native build、NaN-boxing、pushdown、DAP、coverage、OTel、fav observe、ContractRegistry、QualityGate、Distributed Favnir、Verifiable Pipelines、Temporal、Provenance、Execution Effects、VM in Favnir、AOT Native、Incremental & Scale

---

## ライセンス

MIT
