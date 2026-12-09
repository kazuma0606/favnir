# Spec: v103.7.0 — E2E デモ（SAP Data Products）

## Background

v103.1.0〜v103.6.0 で SAP Data Products の基盤コマンド群を実装した：
- `data_product` キーワード（v103.1.0）
- `fav catalog list` / `fav catalog diff` / `fav catalog export`（v103.2.0, v103.5.0, v103.6.0）
- `fav mesh validate` / `fav mesh check-sla`（v103.3.0, v103.4.0）

これらのコマンドが実際の SAP データ（BusinessPartner / SalesOrder）に対して
縦断的に動作することを示す E2E デモを作成する。

> **sla フィールド形式**: v103.4.0 の実装で `DataProductDecl.sla` は `Option<String>` に縮小された
> （実行時メトリクスを持たない静的解析ツールとして、ネストブロック構造から文字列へ変更）。
> products.fav では `sla: "99.9%"` のような文字列形式を使用する。

## Goals

1. `infra/e2e-demo/sap-odata/products/products.fav` を作成する
   - `BusinessPartner` 型定義 + `BusinessPartnerProduct` data_product 宣言
   - `SalesOrder` 型定義 + `SalesOrderProduct` data_product 宣言
2. `infra/e2e-demo/sap-odata/products/README.md` を作成する
   - 各コマンドの実行例と期待出力を記載
3. `fav/src/driver.rs` に `mod v103700_tests` を追加する（2 テスト）
   - `cargo_toml_version_is_103_7_0`
   - `changelog_has_v103_7_0`
   - ※ デモファイルの存在確認テストは v104.0.0 の `sap_products_dir_exists` で行うため、本バージョンでは含めない

## 実際のコマンド仕様（実装との整合）

> 注意: v103.1.0〜v103.6.0 で実装されたコマンドは全て **単一 `.fav` ファイル** を入力とする。
> ロードマップのディレクトリ入力（`./products/`）は実装に合わせ単一ファイル入力に変更する。

```bash
# 1. データ製品一覧
$ fav catalog list infra/e2e-demo/sap-odata/products/products.fav
Data Products in infra/e2e-demo/sap-odata/products/products.fav:

  BusinessPartnerProduct   v1.0.0   owner: data-platform-team   SLA: 99.9%
  SalesOrderProduct        v1.0.0   owner: sales-team           SLA: 99.5%

Total: 2 products

# 2. スキーマ契約チェック
$ fav mesh validate infra/e2e-demo/sap-odata/products/products.fav
OK: 2 data product(s) validated

# 3. SLA 宣言チェック（全製品）
$ fav mesh check-sla infra/e2e-demo/sap-odata/products/products.fav
SLA check: 2 data product(s)
  BusinessPartnerProduct    sla: 99.9%     OK
  SalesOrderProduct         sla: 99.5%     OK
Result: 0 violation(s)

# 4. カタログ JSON 出力
$ fav catalog export infra/e2e-demo/sap-odata/products/products.fav --out catalog.json
Exporting catalog...
  Output: catalog.json
  Exported: 2 data products
```

## products.fav の内容

```favnir
-- SAP BusinessPartner データ製品

type BusinessPartner {
    partner_id:   String,
    company_name: String,
    country:      String,
    email:        String?,
    category:     String
}

data_product BusinessPartnerProduct {
    owner:       "data-platform-team",
    version:     "1.0.0",
    description: "SAP BusinessPartner マスターデータ",
    sla:         "99.9%",
    schema:      BusinessPartner
}

-- SAP SalesOrder データ製品

type SalesOrder {
    order_id:    String,
    partner_id:  String,
    amount:      Float,
    currency:    String,
    status:      String
}

data_product SalesOrderProduct {
    owner:       "sales-team",
    version:     "1.0.0",
    description: "SAP SalesOrder トランザクションデータ",
    sla:         "99.5%",
    schema:      SalesOrder
}
```

## Success Criteria

- `infra/e2e-demo/sap-odata/products/products.fav` が存在する
- `infra/e2e-demo/sap-odata/products/README.md` が存在する
- `cargo test` で 4,362 tests（+2）, 0 failures
- `mod v103700_tests` に 2 テスト存在する（`cargo_toml_version_is_103_7_0` / `changelog_has_v103_7_0`）
- `cargo clippy --locked -- -D warnings` pass

## Files to Modify

- `fav/Cargo.toml` — version: 103.6.0 → 103.7.0
- `CHANGELOG.md` — v103.7.0 エントリ追加
- `fav/src/driver.rs` — `mod v103700_tests` 追加（2 tests）
- `versions/current.md` — v103.7.0 に更新

## Files to Create

- `infra/e2e-demo/sap-odata/products/products.fav`
- `infra/e2e-demo/sap-odata/products/README.md`
