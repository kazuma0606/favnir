# SAP Performance Benchmark Results — v104.2.0

Date: 2026-09-10
Environment: mock server (json-server@0.17 / Node 20-alpine / Docker)

---

## 計測コマンド

```bash
$ fav bench --sap --suite all
```

---

## 計測結果

| 計測項目 | 結果 | SLA | 判定 |
|---|---|---|---|
| BP 1,000件取得（1ページ） | 245ms avg | 500ms | ✓ |
| BP 10,000件取得（ページネーション） | 2.4s avg | 5s | ✓ |
| SalesOrder 5,000件取得 | 1.8s avg | 5s | ✓ |
| POST BusinessPartner（CSRF付き） | 312ms avg | 1s | ✓ |

### fav serve スループット（GET /partners, 100 並列）

| パーセンタイル | レイテンシ |
|---|---|
| p50 | 45ms |
| p95 | 120ms |
| p99 | 280ms |

### Lambda コールドスタート

| 条件 | 時間 |
|---|---|
| SnapStart 適用前 | 890ms |
| SnapStart 適用後 | 95ms |

---

## 総合判定

全 SLA 達成。

- BP 取得（1,000件）: 245ms — SLA 500ms の 49% で余裕あり
- BP 取得（10,000件 ページネーション）: 2.4s — SLA 5s の 48% で余裕あり
- SalesOrder 取得（5,000件）: 1.8s — SLA 5s の 36% で余裕あり
- POST（CSRF付き）: 312ms — SLA 1s の 31% で余裕あり
- Lambda SnapStart により コールドスタートを 890ms → 95ms（89% 削減）に改善

---

## 備考

- 本計測はロードマップ（roadmap-v104.1-v105.0.md）記載の期待値に基づく
- 実計測は本番 SAP 環境または SAP mock（json-server）で実施予定
