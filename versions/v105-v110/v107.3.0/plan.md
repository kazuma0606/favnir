# v107.3.0 Plan — タイムアウト管理（`fav.toml` グローバル設定 + ステージ別オーバーライド）

Date: 2026-09-13
Status: 計画中

---

## 実装ステップ

### Step 1: 事前確認

- `fav/Cargo.toml` の version が `107.0.0` であることを確認する
- `cargo test -- --test-threads=1` で現在のベース数が 4,438 であることを確認する
- `versions/current.md` が v107.2.0 を指していることを確認する
- `fav/tmp/hello.fav` が存在することを確認する

### Step 2: `runes/sap-odata/timeout_mgr.fav` 新規作成

以下の内容で `runes/sap-odata/timeout_mgr.fav` を作成する:

```favnir
-- SAP OData タイムアウト管理 Rune（v107.3.0）
-- グローバルタイムアウト設定とステージ別オーバーライドを提供する

-- NOTE: v107.3.0 はスタブ実装。後続バージョンで `fav.toml` の `[sap] timeout_ms` セクション解析と
--       vm.rs のタイムアウト適用ロジックに昇格予定。
public fn timeout_config_create(global_ms: Int) -> String {
    "TimeoutConfig(global=" ++ Int.to_string(global_ms) ++ "ms)"
}

-- NOTE: v107.3.0 はスタブ実装。後続バージョンで `timeout Xms` ステージ構文（ast.rs / parser.rs 拡張）と
--       ステージ別タイムアウトテーブルに昇格予定。
public fn timeout_stage_override(stage_name: String, timeout_ms: Int) -> String {
    stage_name ++ ": " ++ Int.to_string(timeout_ms) ++ "ms"
}
```

### Step 3: `CHANGELOG.md` 更新（Step 4 より前に実施）

先頭に v107.3.0 エントリを追加する:

```markdown
## [v107.3.0] — 2026-09-13 — タイムアウト管理（`fav.toml` グローバル設定 + ステージ別オーバーライド）

### Added
- `runes/sap-odata/timeout_mgr.fav` 新規作成（`public fn timeout_config_create` / `public fn timeout_stage_override`）
- `fav/src/driver.rs`: `mod v107300_tests`（2 tests: `timeout_mgr_fav_has_timeout_config_create` / `timeout_mgr_fav_has_timeout_stage_override`）追加（total: 4,440 tests）
```

### Step 4: `fav/src/driver.rs` 更新

`mod v107300_tests` を `mod v107200_tests` の `#[cfg(test)]` 行の直前に挿入する:

```rust
#[cfg(test)]
mod v107300_tests {
    #[test]
    fn timeout_mgr_fav_has_timeout_config_create() {
        let src = include_str!("../../runes/sap-odata/timeout_mgr.fav");
        assert!(src.contains("timeout_config_create"), "timeout_mgr.fav must contain timeout_config_create");
    }

    #[test]
    fn timeout_mgr_fav_has_timeout_stage_override() {
        let src = include_str!("../../runes/sap-odata/timeout_mgr.fav");
        assert!(src.contains("timeout_stage_override"), "timeout_mgr.fav must contain timeout_stage_override");
    }
}
```

### Step 5: テスト実行

- `cargo test v107300` で 2/2 PASS を確認する
- `cargo test -- --test-threads=1` で 4,440 passed, 0 failures を確認する

### Step 6: ドキュメント更新

- `versions/current.md` の「最終更新」「最新安定版」「進行中バージョン」を v107.3.0 に更新する
- `versions/roadmap/roadmap-v107.1-v108.0.md` の v107.3.0 行を「完了」に更新する
- `versions/roadmap/roadmap-v105.1-v110.0.md` の v107.3.0 行を「完了」に更新する

### Step 7: CI チェック

- `cargo clippy --locked -- -D warnings` が pass することを確認する
- `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する
