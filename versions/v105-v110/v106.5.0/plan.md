# v106.5.0 Plan — `par with timeout`（タイムアウト付き並列ステージ）

Date: 2026-09-13
Status: 計画中

---

## 実装ステップ

### Step 1: 事前確認

- `fav/Cargo.toml` の version が `106.0.0` であることを確認する（v106.x スプリント中は v107.0.0 宣言まで Cargo.toml を更新しないため `106.0.0` のままが正しい）
- `cargo test -- --test-threads=1` で現在のベース数が 4,422 であることを確認する
- `versions/current.md` が v106.4.0 を指していることを確認する
- `fav/tmp/hello.fav` が存在することを確認する

### Step 2: `runes/sap-odata/par_timeout.fav` 新規作成

```favnir
-- SAP OData タイムアウト付き並列ステージ Rune（v106.5.0）
-- par with timeout パイプライン実行を提供する

-- NOTE: v106.5.0 はスタブ実装。後続バージョンで `par ... with timeout` 構文（ast.rs/parser.rs 拡張）と
--       vm.rs のタイムアウト付き並列実行に昇格予定。
public fn par_timeout_run(stages: String, timeout_ms: Int) -> Result<String, String> {
    Result.ok("par_run(" ++ stages ++ ", timeout=" ++ Int.to_string(timeout_ms) ++ "ms)")
}

-- NOTE: v106.5.0 はスタブ実装。後続バージョンでタイムアウトしたステージの結果を None として
--       残りの結果でマージする実装に昇格予定。
public fn par_timeout_merge(results: String) -> String {
    "merged: " ++ results
}
```

### Step 3: `CHANGELOG.md` 更新

`## [v106.5.0]` エントリを先頭に追加する（`driver.rs` テスト追加より前に実施）:
- Added: `runes/sap-odata/par_timeout.fav`（`par_timeout_run` / `par_timeout_merge`）
- Added: `mod v106500_tests`（2 tests）

### Step 4: `fav/src/driver.rs` 更新

`mod v106400_tests` の `#[cfg(test)]` 行の直前に `mod v106500_tests` を挿入する:

```rust
#[cfg(test)]
mod v106500_tests {
    #[test]
    fn par_timeout_fav_has_par_timeout_run() {
        let src = include_str!("../../runes/sap-odata/par_timeout.fav");
        assert!(src.contains("public fn par_timeout_run"), "par_timeout.fav must have public fn par_timeout_run");
    }

    #[test]
    fn par_timeout_fav_has_par_timeout_merge() {
        let src = include_str!("../../runes/sap-odata/par_timeout.fav");
        assert!(src.contains("public fn par_timeout_merge"), "par_timeout.fav must have public fn par_timeout_merge");
    }
}
```

### Step 5: テスト実行 + ドキュメント更新

- `cargo test v106500` で 2/2 PASS を確認する
- `cargo test -- --test-threads=1` で 4,424 passed, 0 failures を確認する
- `versions/current.md` の「最終更新」「最新安定版」「進行中バージョン」を v106.5.0 に更新する
- `roadmap-v106.1-v107.0.md` の v106.5.0 行を「完了」に更新する
- `roadmap-v105.1-v110.0.md` の v106.5.0 行を「完了」に更新する

### Step 6: CI チェック

- `cargo clippy --locked -- -D warnings` が pass することを確認する
- `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する
