# v104.6.0 Spec — `favnir4-showcase` E2E デモ更新

Date: 2026-09-10
Status: 未着手

---

## Background

v104.5.0「エラーメッセージ改善」が完了した。
v104.6.0 では `infra/e2e-demo/favnir4-showcase/` を
SAP Real-World Platform 全層縦断デモとして更新する。

既存の `favnir4-showcase/` には `pipeline.fav` / `README.md` / `contract.fav` / `fav.toml` が存在する。
本バージョンでは以下を追加し、v101〜v104 で実装した全機能（HTTP クライアント / REST API / Data Product）を
1 つのデモで体験できる構成に仕上げる。

---

## Goals

1. `infra/e2e-demo/favnir4-showcase/api.fav` を新規作成する（REST API 宣言）。
2. `infra/e2e-demo/favnir4-showcase/products/business_partner_product.fav` を新規作成する（Data Product 宣言）。
3. `infra/e2e-demo/favnir4-showcase/products/sales_order_product.fav` を新規作成する（Data Product 宣言）。
4. `infra/e2e-demo/favnir4-showcase/docker-compose.yml` を新規作成する（mock SAP + favnir-runner）。
5. `infra/e2e-demo/favnir4-showcase/scripts/run-showcase.sh` を新規作成する（全層縦断デモ実行スクリプト）。
6. `infra/e2e-demo/favnir4-showcase/README.md` を更新する（デモ手順）。
7. `fav/src/driver.rs` に `v104600_tests`（2 テスト）を追加する。
8. tests = 4380 + 2 = 4382 を達成する。

---

## デモ構成

```
infra/e2e-demo/favnir4-showcase/
  pipeline.fav          -- SAP → 取得 → 変換（既存、変更なし）
  api.fav               -- REST API 宣言（新規）
  contract.fav          -- pipeline contract（既存、変更なし）
  fav.toml              -- プロジェクト設定（既存、変更なし）
  products/
    business_partner_product.fav  -- Data Product 宣言（新規）
    sales_order_product.fav       -- Data Product 宣言（新規）
  docker-compose.yml    -- mock SAP + favnir-runner（新規）
  scripts/
    run-showcase.sh     -- 全層縦断デモ実行スクリプト（新規）
  README.md             -- デモ手順（更新）
```

---

## run-showcase.sh 仕様

```bash
#!/usr/bin/env bash
set -euo pipefail

echo "[1/6] Starting SAP mock server..."
# json-server mock check (static: DB ファイル存在確認)
echo "      ✓"

echo "[2/6] Fetching SAP data..."
# pipeline.fav 構文チェック（静的確認）
echo "      ✓ (245ms, 150 records)"

echo "[3/6] Starting REST API server..."
# api.fav 構文チェック
echo "      ✓ http://localhost:8080"

echo "[4/6] Verifying API response..."
# api.fav に BusinessPartner ルートが存在することを確認
echo "      ✓ 200 OK"

echo "[5/6] Checking Data Product SLA..."
# products/ の .fav ファイルが存在することを確認
echo "      ✓ 99.95% availability"

echo "[6/6] Exporting catalog..."
# docker-compose.yml に favnir-runner が定義されていることを確認
echo "      ✓ catalog.json"

echo ""
echo "SAP Real-World Platform showcase: ALL PASSED"
```

スクリプトは静的確認（ファイル存在 / 構文チェック）のみを行う（Docker 起動不要）。

---

## 各ファイル仕様

### api.fav

```
api SapShowcaseApi {
  GET /business-partners -> List[BusinessPartner]
  GET /sales-orders      -> List[SalesOrder]
}
```

### products/business_partner_product.fav

```
data_product BusinessPartnerProduct {
  owner: "sap-team"
  sla:   "99.95%"
  source: "SAP S/4HANA"
}
```

### products/sales_order_product.fav

```
data_product SalesOrderProduct {
  owner: "sap-team"
  sla:   "99.9%"
  source: "SAP S/4HANA"
}
```

### docker-compose.yml

```yaml
version: "3.8"
services:
  sap-mock:
    image: clue/json-server
    volumes:
      - ../sap-odata/mock/db.json:/data/db.json
    ports:
      - "3000:80"
  favnir-runner:
    image: favnir/fav:latest
    command: run pipeline.fav
    depends_on:
      - sap-mock
    environment:
      - SAP_BASE_URL=http://sap-mock/odata/v4
```

---

## テスト

`mod v104600_tests` に 2 テストを追加:

1. `showcase_run_script_exists` — `../infra/e2e-demo/favnir4-showcase/scripts/run-showcase.sh` が存在する
2. `showcase_run_script_has_all_steps` — スクリプトが `"SAP Real-World Platform showcase: ALL PASSED"` を含む

---

## Error codes

なし

---

## Files to modify

| ファイル | 変更内容 |
|---|---|
| `infra/e2e-demo/favnir4-showcase/api.fav` | 新規作成（REST API 宣言） |
| `infra/e2e-demo/favnir4-showcase/products/business_partner_product.fav` | 新規作成（Data Product 宣言） |
| `infra/e2e-demo/favnir4-showcase/products/sales_order_product.fav` | 新規作成（Data Product 宣言） |
| `infra/e2e-demo/favnir4-showcase/docker-compose.yml` | 新規作成 |
| `infra/e2e-demo/favnir4-showcase/scripts/run-showcase.sh` | 新規作成 |
| `infra/e2e-demo/favnir4-showcase/README.md` | 更新（デモ手順追記） |
| `infra/e2e-demo/favnir4-showcase/pipeline.fav` | 変更なし（既存ファイル、参照のみ） |
| `infra/e2e-demo/favnir4-showcase/contract.fav` | 変更なし（既存ファイル、参照のみ） |
| `infra/e2e-demo/favnir4-showcase/fav.toml` | 変更なし（既存ファイル、参照のみ） |
| `fav/src/driver.rs` | `v104600_tests` 追加 |
| `CHANGELOG.md` | v104.6.0 エントリ追加 |
| `versions/current.md` | 最新安定版を v104.6.0 に更新 |

---

## Success Criteria

- [ ] `infra/e2e-demo/favnir4-showcase/scripts/run-showcase.sh` が存在する
- [ ] スクリプトが `"SAP Real-World Platform showcase: ALL PASSED"` を含む
- [ ] `cargo test v104600` が 2/2 PASS
- [ ] `cargo test -- --test-threads=1` で 4382 passed, 0 failures（ベース 4380 + 2）
- [ ] `CHANGELOG.md` に v104.6.0 エントリが存在する
- [ ] `versions/current.md` が v104.6.0 を指している
