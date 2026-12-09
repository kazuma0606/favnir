# v106.7.0 Plan — `derive` マクロ（宣言的トレイト導出・スタブ）

Date: 2026-09-13
Status: 計画中

---

## 実装ステップ

### Step 1: 事前確認

- `fav/Cargo.toml` の version が `106.0.0` であることを確認する（v106.x スプリント中は v107.0.0 宣言まで Cargo.toml を更新しないため `106.0.0` のままが正しい）
- `cargo test -- --test-threads=1` で現在のベース数が 4,424 であることを確認する
- `versions/current.md` が v106.5.0 を指していることを確認する（v106.6.0 はスキップ）
- `fav/tmp/hello.fav` が存在することを確認する

### Step 2: `runes/sap-odata/derive.fav` 新規作成

```favnir
-- SAP OData derive マクロ Rune（v106.7.0）
-- 型定義への derive 宣言（Eq, Hash, Serialize, Deserialize 等）を提供する

-- NOTE: v106.7.0 はスタブ実装。後続バージョンで `derive` キーワード構文（ast.rs/parser.rs 拡張）と
--       checker.rs のトレイト自動導出に昇格予定。
public fn derive_generate(ty_name: String, traits: String) -> String {
    "derive(" ++ traits ++ ") for " ++ ty_name
}

-- NOTE: v106.7.0 はスタブ実装。後続バージョンで型定義に付与された derive 属性を
--       checker.rs が解析してトレイト実装を自動生成する実装に昇格予定。
public fn derive_traits(ty_name: String) -> String {
    ty_name ++ ": [Eq, Hash, Serialize, Deserialize]"
}
```

### Step 3: `CHANGELOG.md` 更新

`## [v106.7.0]` エントリを先頭に追加する（`driver.rs` テスト追加より前に実施）:
- Added: `runes/sap-odata/derive.fav`（`derive_generate` / `derive_traits`）
- Added: `mod v106700_tests`（2 tests）

### Step 4: `fav/src/driver.rs` 更新

`mod v106500_tests` の `#[cfg(test)]` 行の直前に `mod v106700_tests` を挿入する:

```rust
#[cfg(test)]
mod v106700_tests {
    #[test]
    fn derive_fav_has_derive_generate() {
        let src = include_str!("../../runes/sap-odata/derive.fav");
        assert!(src.contains("public fn derive_generate"), "derive.fav must have public fn derive_generate");
    }

    #[test]
    fn derive_fav_has_derive_traits() {
        let src = include_str!("../../runes/sap-odata/derive.fav");
        assert!(src.contains("public fn derive_traits"), "derive.fav must have public fn derive_traits");
    }
}
```

### Step 5: テスト実行 + ドキュメント更新

- `cargo test v106700` で 2/2 PASS を確認する
- `cargo test -- --test-threads=1` で 4,426 passed, 0 failures を確認する
- `versions/current.md` の「最終更新」「最新安定版」「進行中バージョン」を v106.7.0 に更新する
- `roadmap-v106.1-v107.0.md` の v106.7.0 行を「完了」に更新する
- `roadmap-v105.1-v110.0.md` の v106.7.0 行を「完了」に更新する

### Step 6: CI チェック

- `cargo clippy --locked -- -D warnings` が pass することを確認する
- `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する
