# SAP API Example

SAP S/4HANA の BusinessPartner を REST API として公開する最小 example。

## 前提

- Favnir v104.0.0 以上
- `SAP_BASE_URL` 環境変数に SAP S/4HANA（または mock）の URL を設定済み

## 起動

```bash
export SAP_BASE_URL=http://localhost:3000
fav serve api.fav --port 8080
```

## エンドポイント

| メソッド | パス | 説明 |
|----------|------|------|
| `GET` | `/business-partners` | BusinessPartner 一覧 |
| `GET` | `/business-partners/{id}` | BusinessPartner 詳細 |

## SAP mock サーバーの使用

SAP 接続がない場合は mock サーバーを使用できます:

```bash
cd ../../infra/e2e-demo/sap-odata
docker-compose up sap-mock
```

その後、別ターミナルで:

```bash
export SAP_BASE_URL=http://localhost:3000
fav serve api.fav --port 8080
```

## 詳細

[SAP Real-World Platform ガイド](../../site/content/docs/guides/sap-real-world-platform.mdx) を参照してください。
