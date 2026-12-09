# v108.4.0 Plan — `fav doctor` v2

Date: 2026-09-15
Status: DRAFT

---

## 実装順序

### Step 1: 事前確認
- `fav/Cargo.toml` の version が `108.0.0` であることを確認する
- `cargo test --bin fav -- --test-threads=1` で現在のベース数が 4,462 であることを確認する
- `versions/current.md` の「最新安定版」が v108.3.0 を指していることを確認する
- `fav/tmp/hello.fav` が存在することを確認する

### Step 2: CHANGELOG.md 更新（テストモジュール追加より前に実施）
- 先頭に v108.4.0 エントリを追加する（total: 4,464 tests）

### Step 3: `fav/src/driver.rs` 更新
1. `doctor_v2_check_items` スタブ関数を `lsp_rename_symbol` の直後（`mod v108300_tests` の直前）に追加する
2. `mod v108400_tests` ブロックを `mod v108300_tests` の直前に挿入する
3. `#[cfg(test)]` を `mod v108400_tests` に 1 つだけ付与する
4. `use super::*` は不要（`super::doctor_v2_check_items` を直接呼び出す）

### Step 4: テスト実行
- `cargo test v108400 --bin fav` で 2/2 PASS を確認する
- `cargo test -j8 -- --test-threads=1` で 4,464 passed, 0 failures を確認する

### Step 5: ドキュメント更新
- `versions/current.md` の最新安定版・進行中バージョン・次に切る版・インストールコマンドを更新する
- `versions/roadmap/roadmap-v108.1-v109.0.md` の v108.4.0 行を「完了」に更新する
- `versions/roadmap/roadmap-v105.1-v110.0.md` の v108.4.0 行を「完了」に更新する

### Step 6: CI チェック
- `cargo clippy --locked -- -D warnings` が pass することを確認する
- `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する

---

## 依存関係

```
Step 1 (確認) → Step 2 (CHANGELOG) → Step 3 (driver.rs) → Step 4 (テスト) → Step 5 (ドキュメント) → Step 6 (CI)
```

Step 2 は Step 3 より前に実施する（`changelog_has_vXXX` テストが先に通る必要があるため）。
