# SAP Data Products — E2E デモ

SAP データ（BusinessPartner / SalesOrder）を `data_product` として宣言し、
`fav catalog` / `fav mesh` コマンドで管理する縦断デモ。

## 前提

```bash
cargo build
# ./target/debug/fav が生成されていること
```

## Step 1: データ製品一覧

```bash
./target/debug/fav catalog list infra/e2e-demo/sap-odata/products/products.fav
```

期待出力:

```
Data Products in infra/e2e-demo/sap-odata/products/products.fav:

  BusinessPartnerProduct   v1.0.0   owner: data-platform-team   SLA: 99.9%
  SalesOrderProduct        v1.0.0   owner: sales-team           SLA: 99.5%

Total: 2 products
```

## Step 2: スキーマ契約チェック

```bash
./target/debug/fav mesh validate infra/e2e-demo/sap-odata/products/products.fav
```

期待出力:

```
OK: 2 data product(s) validated
```

## Step 3: SLA 宣言チェック

```bash
./target/debug/fav mesh check-sla infra/e2e-demo/sap-odata/products/products.fav
```

期待出力:

```
SLA check: 2 data product(s)

  BusinessPartnerProduct    sla: 99.9%     OK
  SalesOrderProduct         sla: 99.5%     OK

Result: 0 violation(s)
```

## Step 4: カタログ JSON 出力

```bash
./target/debug/fav catalog export infra/e2e-demo/sap-odata/products/products.fav --out catalog.json
```

期待出力:

```
Exporting catalog...
  Output: catalog.json
  Exported: 2 data products
```

生成される `catalog.json`（OpenMetadata 互換形式）:

```json
{
  "entities": [
    {
      "name": "BusinessPartnerProduct",
      "owner": "data-platform-team",
      "version": "1.0.0",
      "sla": "99.9%",
      "schema": {
        "type": "record",
        "name": "BusinessPartner",
        "fields": [
          { "name": "partner_id",   "type": "String" },
          { "name": "company_name", "type": "String" },
          { "name": "country",      "type": "String" },
          { "name": "email",        "type": "String?" },
          { "name": "category",     "type": "String" }
        ]
      }
    },
    {
      "name": "SalesOrderProduct",
      "owner": "sales-team",
      "version": "1.0.0",
      "sla": "99.5%",
      "schema": {
        "type": "record",
        "name": "SalesOrder",
        "fields": [
          { "name": "order_id",   "type": "String" },
          { "name": "partner_id", "type": "String" },
          { "name": "amount",     "type": "Float" },
          { "name": "currency",   "type": "String" },
          { "name": "status",     "type": "String" }
        ]
      }
    }
  ]
}
```
