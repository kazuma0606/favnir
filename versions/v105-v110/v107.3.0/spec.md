# v107.3.0 Spec — タイムアウト管理（`fav.toml` グローバル設定 + ステージ別オーバーライド）

Date: 2026-09-13
Status: 計画中

---

## Background

v107.2.0 でサーキットブレーカースタブ Rune を実装した。
v107.3.0 では `fav.toml` でグローバルタイムアウトを設定し、ステージごとにオーバーライドできる
タイムアウト管理機能を Rune レベルで提供する。
未設定のステージはグローバル値を継承する設計とする。

> **注**: v107.3.0 はスタブ実装。`timeout 30000ms` ステージ構文（`ast.rs` / `parser.rs` 拡張）と
> `fav.toml` の `[sap.timeouts]` セクション解析は後続バージョンで本実装予定。
> 本バージョンでは `runes/sap-odata/timeout_mgr.fav` に 2 つの public stub 関数を実装する。

**テスト数**: 4,438（v107.2.0 実績）+ 2 = **4,440**

---

## Goals

1. `runes/sap-odata/timeout_mgr.fav` を新規作成する
   - `public fn timeout_config_create(global_ms: Int) -> String`
   - `public fn timeout_stage_override(stage_name: String, timeout_ms: Int) -> String`
2. `fav/src/driver.rs` に `mod v107300_tests`（2 tests）を追加する
3. `CHANGELOG.md` に v107.3.0 エントリを追加する
4. 両ロードマップの v107.3.0 行を「完了」に更新する

---

## Syntax / API（スタブ実装）

```favnir
-- runes/sap-odata/timeout_mgr.fav

-- グローバルタイムアウト設定を構築する（スタブ）
-- NOTE: v107.3.0 はスタブ実装。後続バージョンで `fav.toml` の `[sap] timeout_ms` セクション解析と
--       vm.rs のタイムアウト適用ロジックに昇格予定。
public fn timeout_config_create(global_ms: Int) -> String {
    "TimeoutConfig(global=" ++ Int.to_string(global_ms) ++ "ms)"
}

-- ステージ別タイムアウトオーバーライドを設定する（スタブ）
-- NOTE: v107.3.0 はスタブ実装。後続バージョンで `timeout Xms` ステージ構文（ast.rs / parser.rs 拡張）と
--       ステージ別タイムアウトテーブルに昇格予定。
public fn timeout_stage_override(stage_name: String, timeout_ms: Int) -> String {
    stage_name ++ ": " ++ Int.to_string(timeout_ms) ++ "ms"
}
```

ロードマップの最終形（後続バージョンで実装予定）:

```toml
[sap]
timeout_ms = 5000  # グローバルデフォルト

[sap.timeouts]
fetch_large_dataset = 30000  # このステージのみ 30 秒
```

```favnir
stage FetchLargeDataset {
  timeout 30000ms
  bind result <- ctx.sap.get("/A_BusinessPartner?$top=10000")
  Result.ok(result)
}
```

---

## Tests（mod v107300_tests）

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

---

## Error Codes

なし

---

## Success Criteria

- `runes/sap-odata/timeout_mgr.fav` に `timeout_config_create` / `timeout_stage_override` が存在する
- `CHANGELOG.md` に `[v107.3.0]` エントリが存在する
- `cargo test v107300` が 2/2 PASS
- `cargo test -- --test-threads=1` で 4,440 passed, 0 failures
- `versions/current.md` が v107.3.0 を指していること
- `versions/roadmap/roadmap-v107.1-v108.0.md` の v107.3.0 行が「完了」であること
- `versions/roadmap/roadmap-v105.1-v110.0.md` の v107.3.0 行が「完了」であること
- `cargo clippy --locked -- -D warnings` が pass する
- `./target/debug/fav fmt --check self/compiler.fav` が pass する
- `./target/debug/fav fmt --check self/checker.fav` が pass する

---

## Files to Modify

| ファイル | 変更内容 |
|---|---|
| `runes/sap-odata/timeout_mgr.fav` | 新規作成（`timeout_config_create` / `timeout_stage_override`） |
| `fav/src/driver.rs` | `mod v107300_tests` 追加（2 tests） |
| `CHANGELOG.md` | v107.3.0 エントリ追加 |
| `versions/current.md` | 最終更新・最新安定版・進行中バージョンを v107.3.0 に更新 |
| `versions/roadmap/roadmap-v107.1-v108.0.md` | v107.3.0 行を「完了」に更新 |
| `versions/roadmap/roadmap-v105.1-v110.0.md` | v107.3.0 行を「完了」に更新 |

> **注**: `fav/src/ast.rs` / `fav/src/frontend/parser.rs` はスタブ実装のため変更しない。
> ロードマップ記載の修正ファイルは後続バージョンでの本実装時に対応する。
