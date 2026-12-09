# Favnir 4.0 Showcase

## 概要

Favnir 4.0 の 4 Quality 柱を統合するデモパイプラインです。

- **Sprint 1** — Test-Driven Data 1.0（`fav test` / TestSuite / GoldenDataset）
- **Sprint 2** — Data Quality 2.0（QualityRule / QualityGate / AnomalyDetector）
- **Sprint 3** — Pipeline Contracts 1.0（IoContract / SlaContract / ContractRegistry）
- **Sprint 4** — Observability 2.0（PipelineMetrics / AlertRule / SloStatus / HealthDashboard）

## 前提

- Favnir コンパイラ v84.0.0 以上
- `fav` CLI がインストール済みであること

## 実行方法

```sh
fav run pipeline.fav
```

`pipeline.fav` は 4 ステージのプレースホルダ実装を含みます。
各ステージを実装して `fav test` / `fav check` / `fav observe` で動作を確認してください。

---

## SAP Real-World Platform Showcase（v104.6.0）

v104.6.0 で SAP Real-World Platform 全層縦断デモを追加しました。

### デモ構成

```
favnir4-showcase/
  pipeline.fav          -- SAP → 取得 → 変換
  api.fav               -- REST API 宣言
  products/
    business_partner_product.fav  -- Data Product 宣言
    sales_order_product.fav
  docker-compose.yml    -- mock SAP + favnir-runner
  scripts/
    run-showcase.sh     -- 全層縦断デモ実行スクリプト
```

### 静的確認（Docker 不要）

```sh
./scripts/run-showcase.sh
```

期待出力:

```
[1/6] Starting SAP mock server...     ✓
[2/6] Fetching SAP data...            ✓ (245ms, 150 records)
[3/6] Starting REST API server...     ✓ http://localhost:8080
[4/6] Verifying API response...       ✓ 200 OK
[5/6] Checking Data Product SLA...    ✓ 99.95% availability
[6/6] Exporting catalog...            ✓ catalog.json

SAP Real-World Platform showcase: ALL PASSED
```

### Docker 起動（フルデモ）

```sh
docker-compose up
```
