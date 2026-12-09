# v108.1.0 Plan — LSP v3: Inlay Hints

Date: 2026-09-14

---

## 実装順序

### Step 1: 事前確認（T0）

- Cargo.toml version = `108.0.0` を確認する（非宣言バージョンのため更新しない）
- `cargo test -- --test-threads=1` で 4,456 passed を確認する

### Step 2: CHANGELOG.md 更新（T2、T3 より前に実施）

先頭に v108.1.0 エントリを追加する（total: 4,458 tests）。

### Step 3: driver.rs 更新（T3）

1. `lsp_inlay_hint_label` スタブ関数を driver.rs の適切な位置に追加する
2. `mod v108000_tests` の直前に `mod v108100_tests`（2 tests）を挿入する

テスト:
- `lsp_inlay_hints_function_defined`: `driver.rs` に `"inlay_hints"` が含まれることを確認（`read_to_string` 使用）
- `lsp_inlay_hints_returns_type_label`: `super::lsp_inlay_hint_label("result", "String")` が `"result: String"` を返すことを確認

### Step 4: テスト実行（T4）

- `cargo test v108100 --bin fav` で 2/2 PASS を確認する
- `cargo test -j8 -- --test-threads=1` で 4,458 passed, 0 failures を確認する

### Step 5: ドキュメント更新（T5）

- `versions/current.md`: 最新安定版 = v108.1.0 に更新
- `roadmap-v108.1-v109.0.md`: v108.1.0 行を「完了」に更新
- `roadmap-v105.1-v110.0.md`: v108.1.0 行を「完了」に更新

### Step 6: CI チェック（T6）

- `cargo clippy --locked -- -D warnings`
- `./target/debug/fav fmt --check self/compiler.fav`
- `./target/debug/fav fmt --check self/checker.fav`
