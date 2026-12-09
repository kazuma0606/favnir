# v109.0.0 Plan — Developer Experience 3.0 宣言 ★クリーンアップ

Date: 2026-09-15
Status: DRAFT

---

## 実装順序

### Step 1: 事前確認
- `fav/Cargo.toml` の version が `108.0.0` であることを確認する
- `cargo test --bin fav -- --test-threads=1` で現在のベース数が 4,474 であることを確認する
- `versions/current.md` の「最新安定版」が v108.9.0 を指していることを確認する
- `fav/tmp/hello.fav` が存在することを確認する

### Step 2: `fav/Cargo.toml` バージョン更新
- version を `"108.0.0"` → `"109.0.0"` に変更する

### Step 3: `MILESTONE.md` 更新（先頭に追加）
- v109.0.0 Developer Experience 3.0 宣言エントリを先頭に追加する

### Step 4: `CHANGELOG.md` 更新（Step 5 より前に実施）
- 先頭に v109.0.0 エントリを追加する（total: 4,478 tests）

### Step 5: `fav/src/driver.rs` 更新
1. `mod v109000_tests` ブロック（4 テスト）を最新の `mod v108900_tests` の直前に挿入する
2. 既存の `cargo_toml_version_is_XXX` テスト（全件 — T0 で `grep -c cargo_toml_version_is fav/src/driver.rs` で件数確認）の `"108.0.0"` を `"109.0.0"` に一括置換する

### Step 6: テスト実行
- `cargo test v109000 --bin fav` で 4/4 PASS を確認する
- `cargo clean` を実施する（target/ 削除、クリーンビルド）
- `cargo test -- --test-threads=1` で 4,478 passed, 0 failures を確認する（クリーンビルド後）

### Step 7: ドキュメント更新
- `versions/current.md` の最新安定版・進行中バージョン・次に切る版・インストールコマンドを更新する
- `versions/roadmap/roadmap-v108.1-v109.0.md` の Status を「完了」に更新する
- `versions/roadmap/roadmap-v105.1-v110.0.md` の v109.0.0 行を「完了」に更新する

### Step 8: CI チェック
- `cargo clippy --locked -- -D warnings` が pass することを確認する
- `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する

---

## 依存関係

```
Step 1 (確認)
  → Step 2 (Cargo.toml バージョン更新)
  → Step 3 (MILESTONE.md)
  → Step 4 (CHANGELOG.md)  ← Step 5 の changelog_has_v109_0_0 テストより前に必須
  → Step 5 (driver.rs: mod v109000_tests + cargo_toml_version_is 一括更新)
  → Step 6 (テスト + cargo clean + クリーンビルド)
  → Step 7 (ドキュメント)
  → Step 8 (CI チェック)
```

Step 2 は Step 5 より前に実施する（`cargo_toml_version_is_109_0_0` テストが先に通る必要があるため）。
Step 4 は Step 5 より前に実施する（`changelog_has_v109_0_0` テストが先に通る必要があるため）。
Step 3 は Step 5 より前に実施する（`milestone_has_developer_experience_3` テストが先に通る必要があるため）。
