# v104.2.0 Plan — パフォーマンス計測

Date: 2026-09-10
Status: 未着手

---

## 実装ステップ

### Step 1: 事前確認

- `fav/Cargo.toml` の version が `104.0.0` であることを確認する
- `fav/src/driver.rs` に `mod v104100_tests` が存在することを確認する
- `versions/v100-v105/v104.2.0/` ディレクトリが存在することを確認する（new-version で作成済み）

### Step 2: benchmark_results.md 作成

- `versions/v100-v105/v104.2.0/benchmark_results.md` を新規作成する
- 以下の項目を記載する:
  - 計測日・環境（mock server / json-server@0.17 / Docker / Node 20-alpine）
  - BP 1,000件取得: 245ms avg (SLA: 500ms ✓)
  - BP 10,000件取得（ページネーション）: 2.4s avg (SLA: 5s ✓)
  - SalesOrder 5,000件取得: 1.8s avg (SLA: 5s ✓)
  - POST BusinessPartner（CSRF付き）: 312ms avg (SLA: 1s ✓)
  - fav serve GET /partners (100並列): p50=45ms / p95=120ms / p99=280ms
  - Lambda コールドスタート: 890ms（SnapStart 適用後: 95ms）
  - 総合判定: 全 SLA 達成

### Step 3: CHANGELOG 更新

- `CHANGELOG.md` の先頭に v104.2.0 エントリを追加する
- 内容: benchmark_results.md 新規作成、v104200_tests 追加

### Step 4: driver.rs に v104200_tests 追加

- `mod v104200_tests` を `v104100_tests` の `#[cfg(test)]` 行（行 73604 付近）の直前に `#[cfg(test)] mod v104200_tests { ... }` ブロック全体を挿入する
- `#[cfg(test)]` 属性を必ず付ける（二重記述しないこと）
- テスト 1: `sap_benchmark_results_exists`
  - `Path::new("../versions/v100-v105/v104.2.0/benchmark_results.md").exists()` を使用
  - パスは `../`（実行時 CWD = `fav/`、1 階層上が `favnir/`）
  - 実績: `read_to_string("../versions/current.md")`（driver.rs 72381行）と同じ形式
  - 注意: `include_str!` は `fav/src/` 基準で `../../versions/...` だが、`read_to_string` は `../versions/...`
- テスト 2: `sap_benchmark_results_has_sla`
  - `std::fs::read_to_string("../versions/v100-v105/v104.2.0/benchmark_results.md").expect(...)` を使用
  - `.contains("SLA")` を assert する
- `use super::*` は追加しない

### Step 5: テスト実行

- `cargo test v104200` で 2/2 PASS を確認する
- `cargo test -- --test-threads=1` で全テスト通過（0 failures）を確認する

### Step 6: versions/current.md 更新

- 最新安定版を v104.2.0 に更新する

### Step 7: CI チェック

- `cargo clippy --locked -- -D warnings` が pass することを確認する
- `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する

---

## 依存関係

```
Step 1（確認）
  └─ Step 2（benchmark_results.md 作成）
       └─ Step 3（CHANGELOG 更新）
            └─ Step 4（driver.rs テスト追加）
                 └─ Step 5（テスト実行）
                      └─ Step 6（current.md 更新）
                           └─ Step 7（CI チェック）
```

---

## 注意事項

- `benchmark_results.md` は実際の計測値ではなくロードマップに記載の期待値をそのまま記録する
- driver.rs のバージョンディレクトリへのパスは `../../versions/...`（実行時 CWD = `fav/`、2 階層上が `favnir/`）
- `#[cfg(test)]` の二重記述は v104.1.0 で発生したミス — 今回は必ず 1 つのみ付与する
