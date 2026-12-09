# v106.1.0 Plan — 型安全 OData フィルター

Date: 2026-09-13
Status: 計画中

---

## 実装ステップ

### Step 1: 事前確認

- `fav/Cargo.toml` の version が `106.0.0` であることを確認する
- `cargo test -- --test-threads=1` で現在のベース数が 4,414 であることを確認する
- `versions/current.md` が v106.0.0 を指していることを確認する
- `fav/tmp/hello.fav` が存在することを確認する

### Step 2: `runes/sap-odata/filter.fav` 新規作成

```favnir
-- SAP OData 型安全フィルター Rune（v106.1.0）
-- OData $filter クエリの型安全な構築・検証関数を提供する

-- NOTE: v106.1.0 はスタブ実装。後続バージョンで checker.rs と連携した型チェックに昇格予定。
public fn filter_typed(field: String, op: String, value: String) -> String {
    field ++ " " ++ op ++ " " ++ value
}

-- NOTE: v106.1.0 はスタブ実装。後続バージョンで AST 解析に基づく実バリデーションに昇格予定。
public fn filter_compile(expr: String) -> Result<String, String> {
    Result.ok("$filter=" ++ expr)
}
```

### Step 3: `CHANGELOG.md` 更新

`## [v106.1.0]` エントリを先頭に追加する（`driver.rs` テスト追加より前に実施）:
- Added: `runes/sap-odata/filter.fav`（`filter_typed` / `filter_compile`）
- Added: `mod v106100_tests`（2 tests）

### Step 4: `fav/src/driver.rs` 更新

`mod v106000_tests` の `#[cfg(test)]` 行の直前に `mod v106100_tests` を挿入する:

```rust
#[cfg(test)]
mod v106100_tests {
    #[test]
    fn filter_fav_has_filter_typed() {
        let src = include_str!("../../runes/sap-odata/filter.fav");
        assert!(src.contains("public fn filter_typed"), "filter.fav must have public fn filter_typed");
    }

    #[test]
    fn filter_fav_has_filter_compile() {
        let src = include_str!("../../runes/sap-odata/filter.fav");
        assert!(src.contains("public fn filter_compile"), "filter.fav must have public fn filter_compile");
    }
}
```

### Step 5: テスト実行

- `cargo test v106100` で 2/2 PASS を確認する
- `cargo test -- --test-threads=1` で 4,416 passed, 0 failures を確認する

### Step 6: CI チェック

- `cargo clippy --locked -- -D warnings` が pass することを確認する
- `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する
