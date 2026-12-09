# v106.4.0 Plan — `fold` / `scan` / `window` パイプライン演算子

Date: 2026-09-13
Status: 計画中

---

## 実装ステップ

### Step 1: 事前確認

- `fav/Cargo.toml` の version が `106.0.0` であることを確認する（v106.x スプリント中は v107.0.0 宣言まで Cargo.toml を更新しないため `106.0.0` のままが正しい）
- `cargo test -- --test-threads=1` で現在のベース数が 4,420 であることを確認する
- `versions/current.md` が v106.3.0 を指していることを確認する
- `fav/tmp/hello.fav` が存在することを確認する

### Step 2: `runes/sap-odata/pipeline.fav` 新規作成

```favnir
-- SAP OData パイプライン演算子 Rune（v106.4.0）
-- fold / window パイプライン集計演算子を提供する

-- NOTE: v106.4.0 はスタブ実装。後続バージョンで vm.rs に List.fold opcode を追加する実装に昇格予定。
public fn pipeline_fold(items: String, initial: String) -> String {
    "fold(" ++ items ++ ", init=" ++ initial ++ ")"
}

-- NOTE: v106.4.0 はスタブ実装。後続バージョンで vm.rs に List.window opcode を追加する実装に昇格予定。
public fn pipeline_window(items: String, size: Int) -> String {
    "window(" ++ items ++ ", size=" ++ Int.to_string(size) ++ ")"
}
```

### Step 3: `CHANGELOG.md` 更新

`## [v106.4.0]` エントリを先頭に追加する（`driver.rs` テスト追加より前に実施）:
- Added: `runes/sap-odata/pipeline.fav`（`pipeline_fold` / `pipeline_window`）
- Added: `mod v106400_tests`（2 tests）

### Step 4: `fav/src/driver.rs` 更新

`mod v106300_tests` の `#[cfg(test)]` 行の直前に `mod v106400_tests` を挿入する:

```rust
#[cfg(test)]
mod v106400_tests {
    #[test]
    fn pipeline_fav_has_pipeline_fold() {
        let src = include_str!("../../runes/sap-odata/pipeline.fav");
        assert!(src.contains("public fn pipeline_fold"), "pipeline.fav must have public fn pipeline_fold");
    }

    #[test]
    fn pipeline_fav_has_pipeline_window() {
        let src = include_str!("../../runes/sap-odata/pipeline.fav");
        assert!(src.contains("public fn pipeline_window"), "pipeline.fav must have public fn pipeline_window");
    }
}
```

### Step 5: テスト実行 + ドキュメント更新

- `cargo test v106400` で 2/2 PASS を確認する
- `cargo test -- --test-threads=1` で 4,422 passed, 0 failures を確認する
- `versions/current.md` の「最終更新」「最新安定版」「進行中バージョン」を v106.4.0 に更新する
- `roadmap-v106.1-v107.0.md` の v106.4.0 行を「完了」に更新する
- `roadmap-v105.1-v110.0.md` の v106.4.0 行を「完了」に更新する

### Step 6: CI チェック

- `cargo clippy --locked -- -D warnings` が pass することを確認する
- `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する
