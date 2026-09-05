# Spec: v100.3.0 — docker-compose.yml mock サーバーを `json-server` に差し替え

## Background

`infra/e2e-demo/sap-odata/docker-compose.yml` の `sap-mock` サービスは
`@sap-ux/mockserver-main` を使用しているが、このパッケージは npm に存在しない
（または動作しない）。SAP OData E2E デモを実際に動かすには、
実在する mock サーバーに差し替える必要がある。

`json-server` は広く使われる npm パッケージで、JSON ファイルから REST API を即座に提供する。
`db.json` に `BusinessPartnerCollection` / `SalesOrderCollection` キーを定義するだけで
`GET /BusinessPartnerCollection`、`GET /SalesOrderCollection` が動く。

## Goals

1. `docker-compose.yml` を `json-server` ベースに更新する
2. `mock/db.json` を作成する（json-server 用統合 JSON、既存 mock データを流用）
3. driver.rs に確認テスト 2 件を追加する

## 変更後の docker-compose.yml（sap-mock サービス）

```yaml
services:
  sap-mock:
    image: node:20-alpine
    working_dir: /app
    command: >
      sh -c "npm install -g json-server &&
             json-server --watch /app/db.json --port 4004 --host 0.0.0.0"
    ports:
      - "4004:4004"
    volumes:
      - ./mock:/app
```

- `json-server` は `GET /BusinessPartnerCollection` → `db.json["BusinessPartnerCollection"]` を返す
- `GET /BusinessPartnerCollection` のレスポンスは JSON 配列（OData の `value` キーなし）

## mock/db.json 形式

```json
{
  "BusinessPartnerCollection": [
    { "BusinessPartner": "1000001", "BusinessPartnerName": "SAP SE", ... },
    ...
  ],
  "SalesOrderCollection": [
    { "SalesOrder": "0000000001", "SoldToParty": "1000001", ... },
    ...
  ]
}
```

既存の `mock/BusinessPartnerCollection.json` と `mock/SalesOrderCollection.json` の
`value` 配列を統合した形式。

## テスト

| テスト名 | 内容 |
|---|---|
| `docker_compose_uses_json_server` | `docker-compose.yml` に `json-server` が含まれることを確認 |
| `mock_db_json_exists` | `infra/e2e-demo/sap-odata/mock/db.json` が存在することを確認 |

期待テスト数: 4,283 + 2 = **4,285**

## Files to modify

| ファイル | 変更内容 |
|---|---|
| `infra/e2e-demo/sap-odata/docker-compose.yml` | `@sap-ux/mockserver-main` → `json-server` に差し替え |
| `infra/e2e-demo/sap-odata/mock/db.json` | 新規作成（json-server 用統合 JSON） |
| `fav/src/driver.rs` | `mod v100300_tests` 追加（2 テスト） |
| `fav/Cargo.toml` | version `100.2.0` → `100.3.0` |
| `CHANGELOG.md` | v100.3.0 エントリ追加 |

> **注意**: `site/content/docs/runes/sap-odata.mdx` の更新は不要（docker-compose の変更はインフラのみ）。
>
> **driver.rs テストのパス**: `fav/` ディレクトリを cwd として実行するため、`../infra/e2e-demo/sap-odata/` が正しいパスプレフィックス。

## Success Criteria

- `docker-compose.yml` に `json-server` が含まれ、`@sap-ux/mockserver-main` が含まれない
- `mock/db.json` が存在し、`BusinessPartnerCollection` / `SalesOrderCollection` キーを持つ
- `cargo test -j 1 -- --test-threads=1` で 4,285 tests, 0 failures
