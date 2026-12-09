# v106.8.0 Plan — コンパイル時定数（`const` 定義・スタブ）

Date: 2026-09-13
Status: 計画中

---

## 実装ステップ

### Step 1: 事前確認

- `fav/Cargo.toml` の version が `106.0.0` であることを確認する（v106.x スプリント中は v107.0.0 宣言まで Cargo.toml を更新しないため `106.0.0` のままが正しい）
- `cargo test -- --test-threads=1` で現在のベース数が 4,426 であることを確認する
- `versions/current.md` が v106.7.0 を指していることを確認する
- `fav/tmp/hello.fav` が存在することを確認する

### Step 2: `runes/sap-odata/const_def.fav` 新規作成

```favnir
-- SAP OData コンパイル時定数 Rune（v106.8.0）
-- const キーワードによる定数定義を提供する

-- NOTE: v106.8.0 はスタブ実装。後続バージョンで `const` キーワード構文（ast.rs/parser.rs 拡張）と
--       checker.rs のコンパイル時定数型チェックに昇格予定。
public fn const_define(name: String, value: String) -> String {
    "const " ++ name ++ " = " ++ value
}

-- NOTE: v106.8.0 はスタブ実装。後続バージョンでコンパイル時定数テーブルから値を参照する
--       実装に昇格予定。
public fn const_resolve(name: String) -> String {
    "resolve(" ++ name ++ ")"
}
```

### Step 3: `CHANGELOG.md` 更新

`## [v106.8.0]` エントリを先頭に追加する（`driver.rs` テスト追加より前に実施）:
- Added: `runes/sap-odata/const_def.fav`（`const_define` / `const_resolve`）
- Added: `mod v106800_tests`（2 tests）

### Step 4: `fav/src/driver.rs` 更新

`mod v106700_tests` の `#[cfg(test)]` 行の直前に `mod v106800_tests` を挿入する:

```rust
#[cfg(test)]
mod v106800_tests {
    #[test]
    fn const_def_fav_has_const_define() {
        let src = include_str!("../../runes/sap-odata/const_def.fav");
        assert!(src.contains("public fn const_define"), "const_def.fav must have public fn const_define");
    }

    #[test]
    fn const_def_fav_has_const_resolve() {
        let src = include_str!("../../runes/sap-odata/const_def.fav");
        assert!(src.contains("public fn const_resolve"), "const_def.fav must have public fn const_resolve");
    }
}
```

### Step 5: テスト実行 + ドキュメント更新

- `cargo test v106800` で 2/2 PASS を確認する
- `cargo test -- --test-threads=1` で 4,428 passed, 0 failures を確認する
- `versions/current.md` の「最終更新」「最新安定版」「進行中バージョン」を v106.8.0 に更新する
- `roadmap-v106.1-v107.0.md` の v106.8.0 行を「完了」に更新する
- `roadmap-v105.1-v110.0.md` の v106.8.0 行を「完了」に更新する

### Step 6: CI チェック

- `cargo clippy --locked -- -D warnings` が pass することを確認する
- `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する
