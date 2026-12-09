# v106.3.0 Plan — SAP エンティティバリデーター

Date: 2026-09-13
Status: 計画中

---

## 実装ステップ

### Step 1: 事前確認

- `fav/Cargo.toml` の version が `106.0.0` であることを確認する（v106.x スプリント中は v107.0.0 宣言まで Cargo.toml を更新しないため `106.0.0` のままが正しい）
- `cargo test -- --test-threads=1` で現在のベース数が 4,418 であることを確認する
- `versions/current.md` が v106.2.0 を指していることを確認する
- `fav/tmp/hello.fav` が存在することを確認する

### Step 2: `runes/sap-odata/validator.fav` 新規作成

```favnir
-- SAP OData エンティティバリデーター Rune（v106.3.0）
-- SAP エンティティ固有のバリデーションルールを提供する

-- NOTE: v106.3.0 はスタブ実装。後続バージョンで checker.rs と連携した `where` 節バリデーションに昇格予定。
public fn validator_check_field(field: String, value: String) -> Result<String, String> {
    Result.ok("validated: " ++ field ++ "=" ++ value)
}

-- NOTE: v106.3.0 はスタブ実装。後続バージョンで SAP 意味論的ルール（"1"/"2"/"3" のみ有効）の実チェックに昇格予定。
public fn validator_check_category(category: String) -> Result<String, String> {
    Result.ok("category_ok: " ++ category)
}
```

### Step 3: `CHANGELOG.md` 更新

`## [v106.3.0]` エントリを先頭に追加する（`driver.rs` テスト追加より前に実施）:
- Added: `runes/sap-odata/validator.fav`（`validator_check_field` / `validator_check_category`）
- Added: `mod v106300_tests`（2 tests）

### Step 4: `fav/src/driver.rs` 更新

`mod v106200_tests` の `#[cfg(test)]` 行の直前に `mod v106300_tests` を挿入する:

```rust
#[cfg(test)]
mod v106300_tests {
    #[test]
    fn validator_fav_has_validator_check_field() {
        let src = include_str!("../../runes/sap-odata/validator.fav");
        assert!(src.contains("public fn validator_check_field"), "validator.fav must have public fn validator_check_field");
    }

    #[test]
    fn validator_fav_has_validator_check_category() {
        let src = include_str!("../../runes/sap-odata/validator.fav");
        assert!(src.contains("public fn validator_check_category"), "validator.fav must have public fn validator_check_category");
    }
}
```

### Step 5: テスト実行

- `cargo test v106300` で 2/2 PASS を確認する
- `cargo test -- --test-threads=1` で 4,420 passed, 0 failures を確認する

### Step 6: CI チェック

- `cargo clippy --locked -- -D warnings` が pass することを確認する
- `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する
