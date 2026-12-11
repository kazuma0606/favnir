# Current — Favnir 進行状況

最終更新: 2026-12-11（v110.0.1。並列実行で競合するテストの修正）

---

## 現行マスターロードマップ

**進行中**: [roadmap/roadmap-v110.1-v111.0.md](roadmap/roadmap-v110.1-v111.0.md)（Build Weight 1.0。DELE ループ実験の第 1 テーマ。ブランチ `exp/dele`）

前フェーズ（完了）: [roadmap/roadmap-v105.1-v110.0.md](roadmap/roadmap-v105.1-v110.0.md)（SAP Platform Expansion Era 完了）

前フェーズ（完了）: [roadmap/roadmap-v100.1-v105.0.md](roadmap/roadmap-v100.1-v105.0.md)（SAP Real-World Platform Era 完了）

前フェーズ（完了）: [roadmap/roadmap-v95.1-v100.0.md](roadmap/roadmap-v95.1-v100.0.md)（v100.0.0 宣言完了）

前フェーズ（完了）: [roadmap/roadmap-v97.1-v98.0.md](roadmap/roadmap-v97.1-v98.0.md)（v98.0.0 宣言完了）

前フェーズ（完了）: [roadmap/roadmap-v90.1-v95.0.md](roadmap/roadmap-v90.1-v95.0.md)

前フェーズ（完了）: [roadmap/roadmap-v85.1-v90.0.md](roadmap/roadmap-v85.1-v90.0.md)

前フェーズ（完了）: [roadmap/roadmap-v80.1-v85.0.md](roadmap/roadmap-v80.1-v85.0.md)

前フェーズ（完了）: [roadmap/roadmap-v75.1-v80.0.md](roadmap/roadmap-v75.1-v80.0.md)

前フェーズ（完了）: [roadmap/roadmap-v70.1-v75.0.md](roadmap/roadmap-v70.1-v75.0.md)

前フェーズ（完了）: [roadmap/roadmap-v65.1-v70.0.md](roadmap/roadmap-v65.1-v70.0.md)

前フェーズ（完了）: [roadmap/roadmap-v60.1-v65.0.md](roadmap/roadmap-v60.1-v65.0.md)

サブスプリント（完了）: [roadmap/roadmap-v54.1-v55.0.md](roadmap/roadmap-v54.1-v55.0.md)（v55.0.0 宣言完了）

サブスプリント（完了）: [roadmap/roadmap-v53.1-v54.0.md](roadmap/roadmap-v53.1-v54.0.md)（v54.0.0 宣言完了）

前フェーズ（完了）: [roadmap/roadmap-v45.1-v50.0.md](roadmap/roadmap-v45.1-v50.0.md)

---

## 最新安定版

**v110.0.0** — SAP Platform 2.0 宣言 — 4,500 tests（2026-09-16）

- `cargo install fav --version "110.0.0"`

前バージョン: v109.9.0 — コードフリーズ・最終確認 — 4,496 tests（2026-09-16）

テストの修正版: v110.0.1 — 並列実行で競合するテストの修正 — 4,500 tests（2026-12-11。`fav/Cargo.toml` は 110.0.0 のまま。
[spec](v110-v115/v110.0.1/spec.md)）

---

## 進行中バージョン

なし（Build Weight 1.0 は未着手）

---

## 次に切る版

**v110.1.0** — 使っていない依存（`tonic`、`prost`、`petgraph`）の削除。DELE ループの最小の一周の題材
（[roadmap-v110.1-v111.0.md](roadmap/roadmap-v110.1-v111.0.md)）

---

## !Effect 廃止ロードマップ

| バージョン | スプリント | 内容 |
|---|---|---|
| v35.3.0 | v34.7A | examples/ + infra/ から !Effect 除去 ✅ |
| v35.4.0 | v34.8A | parser で !Effect を E0374 ハードエラー化 ✅ |
| v35.6.0 | v34.9A | Effect enum + effects フィールドの完全削除 ✅ |
| v35.6.0 | v35.0A | サイト MDX 125 件を ctx 構文に統一 + v35.0 Production Ready 宣言 ✅ |

---

## マイルストーン進捗

| マイルストーン | 状態 | 備考 |
|---|---|---|
| v26.0 — Rune Foundation | **完了** | コア Rune 実質化 |
| v27.0 — Streaming Native | **完了** | Kafka / Kinesis ストリーム |
| v28.0 — Data Lakehouse | **完了** | Delta Lake / Iceberg / DuckDB |
| v29.0 — Observability First | **完了** | OTel / Prometheus / Datadog |
| v30.0 — Ecosystem Maturity | **完了** | Rune Registry / コミュニティ Rune |
| v31.0 — Real-World Readiness | **完了** | v30.1〜v30.9 完了後に宣言（2026-07-02） |
| v32.0 — Language Polish | **完了** | v31.1〜v31.9 完了後に宣言（2026-07-03） |
| v33.0 — Language Power | **完了** | v32.1〜v32.9 完了後に宣言（2026-07-03） |
| v34.0 — Performance & Tooling | **完了** | v33.x 完了後（2026-07-04）|
| v35.0 — Production Ready | **完了** | v34.x 完了後（2026-07-04）|
| v36.0 — Deployment Story | **完了** | v35.1〜v35.9 完了後に宣言（2026-07-08） |
| v37.0 — Data Quality First | **完了** | v36.1〜v36.9 完了後に宣言（2026-07-09） |
| v38.0 — Multi-Source ETL Power | **完了** | v37.1〜v37.9 完了後に宣言（2026-07-10） |
| v39.0 — Intelligence & Assistance | **完了** | v38.1〜v38.9 完了後に宣言（2026-07-10） |
| v40.0 — Enterprise Governance | **完了** | v39.1〜v39.9 完了後に宣言（2026-07-11） |
| v65.0 — Performance 1.0 | **完了** | v60.1〜v64.9 完了後（2026-08-04） |
| v70.0 — Intelligent ETL 1.0 | **完了** | v65.1〜v69.9 完了後（2026-08-08） |
| v71.0 — Language Complete 1.0 | **完了** | v70.1〜v70.9（積み残し解消 + compiler.fav 完全化）（2026-08-09） |
| v72.0 — Type System 2.0 | **完了** | v71.1〜v71.9（依存型・refined type・AOT・WASM・phantom type）（2026-08-11） |
| v73.0 — Developer Exp 2.0 | **完了** | v72.1〜v72.9（VS Code・AI アシスタント・REPL・Playground・fav learn）（2026-08-13） |
| v74.0 — Production Proven | **完了** | v73.1〜v73.9 完了後（2026-08-13） |
| v75.0 — Favnir 2.0 | **完了** | v74.1〜v74.9（統合・Rune マーケット・宣言）（2026-08-14） |
| v80.0 — Favnir 3.0 | **完了** | v75.1〜v79.9（時間型・来歴型・証明可能型・実行戦略）（2026-08-16） |
| v81.0 — Test-Driven Data 1.0 | **完了** | v80.1〜v80.9（fav test・GoldenDataset・SchemaSnapshot）（2026-08-16） |
| v82.0 — Data Quality 2.0 | **完了** | v81.1〜v81.9（QualityRule・QualityGate・AnomalyDetector）（2026-08-20） |
| v83.0 — Pipeline Contracts 1.0 | **完了** | v82.1〜v82.9（IoContract・SlaContract・ContractRegistry）（2026-08-18） |
| v84.0 — Observability 2.0 | **完了** | v83.1〜v83.9（PipelineMetrics・AlertRule・SloStatus・fav observe）（2026-08-21） |
| v85.0 — Favnir 4.0 | **完了** | v84.1〜v84.9（E2E ショーケース・ドキュメント完全化・OSS 強化・宣言）（2026-08-22） |
| v86.0 — SAP Foundation 1.0 | **完了** | v85.1〜v85.9（SapTomlConfig・sap-odata Rune・Docker Compose・SSM Terraform）（2026-08-23） |
| v87.0 — SAP Master Data 1.0 | **完了** | v86.1〜v86.9（BusinessPartner CRUD・E2E パイプライン・Rune Registry 登録）（2026-08-23） |
| v88.0 — SAP Sales 1.0 | **完了** | v87.1〜v87.9（SalesOrder CRUD・ページネーション・売上レポート・E2E パイプライン）（2026-08-23） |
| v89.0 — SAP Procurement 1.0 | **完了** | v88.1〜v88.9（Material・PurchaseOrder・在庫×受注クロスチェック）（2026-08-24） |
| v90.0 — SAP Integration 1.0 | **完了** | v89.1〜v89.9（JournalEntry・4 シナリオ E2E・fav infer・ドキュメント）（2026-08-25） |
| v91.0 — SAP Ctx 統合 1.0 | **完了** | v90.1〜v90.9（SapClient interface・AppCtx.sap・MockSapClient）（2026-08-26） |
| v92.0 — SAP OData Query 1.0 | **完了** | v91.1〜v91.9（$select/$expand/$filter 型表現・SapQueryClient）（2026-08-27） |
| v93.0 — SAP QueryBuilder 1.0 | **完了** | v92.1〜v92.9（QueryBuilder<T>・Page<T>・W060 N+1 lint） |
| v94.0 — SAP Metadata Infer 1.0 | **完了** | v93.1〜v93.9（$metadata XML → Favnir 型自動生成）（2026-08-30） |
| v95.0 — SAP Advanced 1.0 | **完了** | v94.1〜v94.9（$batch・Lambda SnapStart・総合ベンチマーク）（2026-08-30） |
| v96.0 — SAP Real-time 1.0 | **完了** | v95.1〜v95.9（$delta・Event Mesh・Deep Insert・fav sap-mock）（2026-09-01） |
| v97.0 — SAP Multi-system 1.0 | **完了** | v96.1〜v96.9（SapEnvironment・Snowflake 同期・CleanCore・CrossSystem JOIN・RetryPolicy）（2026-09-01） |
| v98.0 — SAP Workflow 1.0 | **完了** | v97.1〜v97.9（!Approval 型・IFlowClient・MockWorkflowClient・Ctx.mock_workflow・ガイド）（2026-09-02） |
| v102.0 — SAP HTTP Layer 1.0 | **完了** | v101.1〜v101.9（CSRF・OAuth2 Bearer・OData ページネーション・タイムアウト/リトライ・sap ping/mock・write 系プリミティブ・完全ガイド）（2026-09-07） |
| v103.0 — SAP API Exposure 1.0 | **完了** | v102.1〜v102.9（`api` 宣言・`fav serve`・Lambda ハンドラ・OpenAPI スキーマ・Bearer 認証・ページネーション・E2E デモ・ガイド）（2026-09-08） |
| v104.0 — SAP Data Products 1.0 | **完了** | v103.1〜v103.9（`data_product`・`fav catalog`・`fav mesh`・E2E デモ・ガイド）（2026-09-09） |
| v108.0 — Platform Hardening 1.0 | **完了** | v107.1〜v107.9（SAP 信頼性基盤：リトライ・サーキットブレーカー・タイムアウト・接続プーリング・レート制限・分散トレーシング）（2026-09-14） |
| v109.0 — Developer Experience 3.0 | **完了** | v108.1〜v108.9（LSP v3 強化・`fav doctor` v2・`fav repl` SAP・Playground・ミニスモーク）（2026-09-15） |

詳細は [INDEX.md](INDEX.md) / [roadmap/roadmap-v70.1-v75.0.md](roadmap/roadmap-v70.1-v75.0.md) を参照。
