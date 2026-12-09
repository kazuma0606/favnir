# v107.9.0 Plan — コードフリーズ・最終確認

Date: 2026-09-14

---

## 実装順序

### Step 1: 事前確認（T0）

v107.8.0 完了後のベース状態を確認する:
- Cargo.toml version = `107.0.0`（非宣言バージョン、更新不要）
- `cargo test -- --test-threads=1` で 4,450 passed
- v107.1〜v107.8 の全 Rune ファイル 8 件が存在すること（retry_policy / circuit_breaker / timeout_mgr / pool / rate_limiter / tracing / health_check / bench_sap）
- `RetryPolicy` が `fav/src/ast.rs` に存在すること
- v107.1〜v107.8 の全 `mod vXXXXXX_tests` に `#[cfg(test)]` が付与されていること

### Step 2: CHANGELOG.md 更新（T2、T3 より前）

先頭に v107.9.0 エントリを追加する:
- total: 4,452 tests（+2）

### Step 3: driver.rs 更新（T3）

`mod v107800_tests` ブロック直前に `mod v107900_tests` を挿入する:
- `sprint_hardening_all_runes_exist` — v107.1〜v107.8 の全 Rune が存在することを `Path::new(path).exists()` で検証
- `sprint_hardening_retry_policy_in_ast` — `ast.rs` に `RetryPolicy` が含まれることを検証

### Step 4: テスト実行（T4）

- `cargo test v107900` — 2/2 PASS 確認
- `cargo test -- --test-threads=1` — 4,452 passed, 0 failures 確認

### Step 5: ドキュメント更新（T5）

- `versions/current.md`: 最新安定版 = v107.9.0、進行中 = v108.0.0 に更新
- `roadmap-v107.1-v108.0.md`: v107.9.0 行を「完了」に更新
- `roadmap-v105.1-v110.0.md`: v107.9.0 行を「完了」に更新

### Step 6: CI チェック（T6）

- `cargo clippy --locked -- -D warnings`
- `./target/debug/fav fmt --check self/compiler.fav`
- `./target/debug/fav fmt --check self/checker.fav`
