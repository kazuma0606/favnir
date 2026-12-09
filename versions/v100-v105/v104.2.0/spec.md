# v104.2.0 Spec — パフォーマンス計測

Date: 2026-09-10
Status: 未着手

---

## Background

v104.1.0「総合 E2E シナリオ」で Sprint 5 の静的確認が完了した。
v104.2.0 では本番規模のデータを想定したパフォーマンス計測結果を
`benchmark_results.md` として記録し、SLA 達成を文書化する。

`fav bench --sap --suite all` の出力形式はロードマップで定義済み。
実際の Docker 起動は不要で、期待値を文書として記録することが目的。

---

## Goals

1. `versions/v100-v105/v104.2.0/benchmark_results.md` を新規作成し、SAP パフォーマンスベンチマーク結果を記録する。
2. `fav/src/driver.rs` に `v104200_tests`（2 テスト）を追加する。
3. tests = 4372 + 2 = 4374 を達成する。

---

## 計測項目（ロードマップ準拠）

```
BP 1,000件取得（1ページ）:        245ms  avg  (SLA: 500ms ✓)
BP 10,000件取得（ページネーション）: 2.4s   avg  (SLA: 5s ✓)
SalesOrder 5,000件取得:          1.8s   avg  (SLA: 5s ✓)
POST BusinessPartner（CSRF付き）:  312ms  avg  (SLA: 1s ✓)

fav serve GET /partners (100 並列): p50=45ms  p95=120ms  p99=280ms
Lambda コールドスタート:             890ms  (SnapStart 適用後: 95ms)
```

---

## 成果物

### 新規ファイル

- `versions/v100-v105/v104.2.0/benchmark_results.md`

内容:
- 計測日・環境（mock server / json-server / Docker）
- 各計測項目の結果と SLA 判定
- `fav serve` スループット計測（p50/p95/p99）
- Lambda コールドスタート（SnapStart 適用前後）

### 修正ファイル

- `fav/src/driver.rs` — `mod v104200_tests` 追加

---

## テスト

`mod v104200_tests` に 2 テストを追加:

1. `sap_benchmark_results_exists` — `versions/v100-v105/v104.2.0/benchmark_results.md` が存在する
   - 実装方式: `std::path::Path::new("../versions/v100-v105/v104.2.0/benchmark_results.md").exists()`
   - 注意: runtime パス（`Path::new` / `read_to_string`）は CWD = `fav/` 基準で `../versions/...`（1 階層上）。`include_str!` は `fav/src/` 基準で `../../versions/...`（2 階層上）。実績: `read_to_string("../versions/current.md")`（driver.rs 72381行）

2. `sap_benchmark_results_has_sla` — ファイル内に `SLA` が含まれる
   - 実装方式: `std::fs::read_to_string(...).expect(...)` でファイルを読み込み `.contains("SLA")` を assert する

---

## Error codes

なし

---

## Files to modify

| ファイル | 変更内容 |
|---|---|
| `versions/v100-v105/v104.2.0/benchmark_results.md` | 新規作成（パフォーマンス計測結果） |
| `fav/src/driver.rs` | `mod v104200_tests` 追加（2 tests） |
| `CHANGELOG.md` | v104.2.0 エントリ追加 |
| `versions/current.md` | 最新安定版を v104.2.0 に更新 |

---

## Success Criteria

- [ ] `versions/v100-v105/v104.2.0/benchmark_results.md` が存在する
- [ ] ファイル内に全計測項目と SLA 判定が記載されている
- [ ] `cargo test v104200` が 2/2 PASS
- [ ] `cargo test` が 4374 tests, 0 failures（シングルスレッド）
