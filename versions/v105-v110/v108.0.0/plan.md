# v108.0.0 Plan — Platform Hardening 1.0 宣言

Date: 2026-09-14

---

## 実装順序

### Step 1: 事前確認（T0）

- Cargo.toml version = `107.0.0` を確認する
- `cargo test -- --test-threads=1` で 4,452 passed を確認する
- Rune ファイル 8 件・RetryPolicy in ast.rs・全 `#[cfg(test)]` 付与を確認する

### Step 2: Cargo.toml バージョン更新（T1）

`fav/Cargo.toml` の `version = "107.0.0"` → `version = "108.0.0"` に変更する。

### Step 3: MILESTONE.md 更新（T2、CHANGELOG より前に実施）

MILESTONE.md の先頭付近（最新エントリより上）に v108.0.0 エントリを追加する:

```markdown
| v108.0.0 — Platform Hardening 1.0 宣言 | **完了** | ... |
```

### Step 4: CHANGELOG.md 更新（T3、driver.rs 更新より前に実施）

先頭に v108.0.0 エントリを追加する（total: 4,456 tests）。

### Step 5: driver.rs 更新（T4）

1. `mod v108000_tests`（4 tests）を `mod v107900_tests` の直前に挿入する
2. 既存の `cargo_toml_version_is_XXX` テスト（全件）を `"107.0.0"` → `"108.0.0"` に `replace_all: true` で一括更新する

### Step 6: テスト実行（T5）

- `cargo test v108000 --bin fav` で 4/4 PASS を確認する
- `cargo clean` を実施する
- `cargo test -j8 -- --test-threads=1` で 4,456 passed, 0 failures を確認する（クリーンビルド後）

### Step 7: ドキュメント更新（T6）

- `versions/current.md`: 最新安定版 = v108.0.0 に更新
- `roadmap-v107.1-v108.0.md`: Status を「完了」に更新
- `roadmap-v105.1-v110.0.md`: v108.0.0 行を「完了」に更新

### Step 8: CI チェック（T7）

- `cargo clippy --locked -- -D warnings`
- `./target/debug/fav fmt --check self/compiler.fav`
- `./target/debug/fav fmt --check self/checker.fav`
