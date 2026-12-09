# v106.9.0 Plan — コードフリーズ・最終確認

Date: 2026-09-13
Status: 計画中

---

## 実装ステップ

### Step 1: 事前確認

- `fav/Cargo.toml` の version が `106.0.0` であることを確認する
- `cargo test -- --test-threads=1` で現在のベース数が 4,428 であることを確認する
- `versions/current.md` が v106.8.0 を指していることを確認する
- `fav/tmp/hello.fav` が存在することを確認する
- ロードマップ確認項目を手動チェックする:
  - `runes/sap-odata/par_timeout.fav` に `par_timeout_run` / `par_timeout_merge` が存在する
  - `runes/sap-odata/derive.fav` に `derive_generate` / `derive_traits` が存在する
  - `runes/sap-odata/const_def.fav` に `const_define` / `const_resolve` が存在する
  - `migrate` キーワードが `fav/src/frontend/parser.rs` に存在する

### Step 2: `CHANGELOG.md` 更新

`## [v106.9.0]` エントリを先頭に追加する（`driver.rs` テスト追加より前に実施）:
- Added: `mod v106900_tests`（2 tests）

### Step 3: `fav/src/driver.rs` 更新

`mod v106800_tests` の `#[cfg(test)]` 行の直前に `mod v106900_tests` を挿入する。

> **パスについて**: `include_str!("driver.rs")` は `fav/src/driver.rs` から自ファイルを参照する形式（`include_str!` はソースファイルと同じディレクトリを基点とする）。`include_str!("../../CHANGELOG.md")` は `fav/src/` → `fav/` → プロジェクトルート → `CHANGELOG.md` の正しい相対パス。

```rust
#[cfg(test)]
mod v106900_tests {
    #[test]
    fn driver_has_all_v106_sprint_test_mods() {
        let src = include_str!("driver.rs");
        assert!(src.contains("mod v106100_tests"), "driver.rs must have mod v106100_tests");
        assert!(src.contains("mod v106200_tests"), "driver.rs must have mod v106200_tests");
        assert!(src.contains("mod v106300_tests"), "driver.rs must have mod v106300_tests");
        assert!(src.contains("mod v106400_tests"), "driver.rs must have mod v106400_tests");
        assert!(src.contains("mod v106500_tests"), "driver.rs must have mod v106500_tests");
        assert!(src.contains("mod v106700_tests"), "driver.rs must have mod v106700_tests");
        assert!(src.contains("mod v106800_tests"), "driver.rs must have mod v106800_tests");
    }

    #[test]
    fn changelog_has_all_v106_sprint_entries() {
        let src = include_str!("../../CHANGELOG.md");
        assert!(src.contains("[v106.1.0]"), "CHANGELOG must have v106.1.0 entry");
        assert!(src.contains("[v106.2.0]"), "CHANGELOG must have v106.2.0 entry");
        assert!(src.contains("[v106.3.0]"), "CHANGELOG must have v106.3.0 entry");
        assert!(src.contains("[v106.4.0]"), "CHANGELOG must have v106.4.0 entry");
        assert!(src.contains("[v106.5.0]"), "CHANGELOG must have v106.5.0 entry");
        assert!(src.contains("[v106.7.0]"), "CHANGELOG must have v106.7.0 entry");
        assert!(src.contains("[v106.8.0]"), "CHANGELOG must have v106.8.0 entry");
    }
}
```

### Step 4: テスト実行 + ドキュメント更新

- `cargo test v106900` で 2/2 PASS を確認する
- `cargo test -- --test-threads=1` で 4,430 passed, 0 failures を確認する
- `versions/current.md` の「最終更新」「最新安定版」「進行中バージョン」を v106.9.0 に更新する
- `roadmap-v106.1-v107.0.md` の Status（ファイル先頭）を「完了」に更新する
- `roadmap-v106.1-v107.0.md` の v106.9.0 行を「完了」に更新する
- `roadmap-v105.1-v110.0.md` の v106.9.0 行を「完了」に更新する

### Step 5: CI チェック

- `cargo clippy --locked -- -D warnings` が pass することを確認する
- `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する
