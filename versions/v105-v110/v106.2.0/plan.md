# v106.2.0 Plan — スキーマ進化（`migrate` ブロック）

Date: 2026-09-13
Status: 計画中

---

## 実装ステップ

### Step 1: 事前確認

- `fav/Cargo.toml` の version が `106.0.0` であることを確認する（v106.x スプリント中は v107.0.0 宣言まで Cargo.toml を更新しないため `106.0.0` のままが正しい）
- `cargo test -- --test-threads=1` で現在のベース数が 4,416 であることを確認する
- `versions/current.md` が v106.1.0 を指していることを確認する
- `fav/tmp/hello.fav` が存在することを確認する

### Step 2: `runes/sap-odata/migrate.fav` 新規作成

```favnir
-- SAP OData スキーマ進化 Rune（v106.2.0）
-- SAP エンティティのスキーマ変更を宣言的に扱うマイグレーション関数を提供する

-- NOTE: v106.2.0 はスタブ実装。後続バージョンで `migrate` ブロック構文（ast.rs / parser.rs 拡張）に昇格予定。
public fn migrate_plan(entity: String, from_version: String, to_version: String) -> String {
    "migrate " ++ entity ++ " from " ++ from_version ++ " to " ++ to_version
}

-- NOTE: v106.2.0 はスタブ実装。後続バージョンで実データの変換処理を行う実装に昇格予定。
public fn migrate_execute(entity: String, plan: String) -> Result<String, String> {
    Result.ok("executed: " ++ entity ++ " | " ++ plan)
}
```

### Step 3: `CHANGELOG.md` 更新

`## [v106.2.0]` エントリを先頭に追加する（`driver.rs` テスト追加より前に実施）:
- Added: `runes/sap-odata/migrate.fav`（`migrate_plan` / `migrate_execute`）
- Added: `mod v106200_tests`（2 tests）

### Step 4: `fav/src/driver.rs` 更新

`mod v106100_tests` の `#[cfg(test)]` 行の直前に `mod v106200_tests` を挿入する:

```rust
#[cfg(test)]
mod v106200_tests {
    #[test]
    fn migrate_fav_has_migrate_plan() {
        let src = include_str!("../../runes/sap-odata/migrate.fav");
        assert!(src.contains("public fn migrate_plan"), "migrate.fav must have public fn migrate_plan");
    }

    #[test]
    fn migrate_fav_has_migrate_execute() {
        let src = include_str!("../../runes/sap-odata/migrate.fav");
        assert!(src.contains("public fn migrate_execute"), "migrate.fav must have public fn migrate_execute");
    }
}
```

### Step 5: テスト実行

- `cargo test v106200` で 2/2 PASS を確認する
- `cargo test -- --test-threads=1` で 4,418 passed, 0 failures を確認する

### Step 6: CI チェック

- `cargo clippy --locked -- -D warnings` が pass することを確認する
- `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する
