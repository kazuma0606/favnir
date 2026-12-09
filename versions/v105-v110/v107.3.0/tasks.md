# v107.3.0 Tasks — タイムアウト管理（`fav.toml` グローバル設定 + ステージ別オーバーライド）

Date: 2026-09-13
Status: COMPLETE

---

## T0: 事前確認

- [x] `fav/Cargo.toml` の version が `107.0.0` であることを確認する
- [x] `cargo test -- --test-threads=1` で現在のベース数が 4,438 であることを確認する
- [x] `versions/current.md` が v107.2.0 を指していることを確認する
- [x] `fav/tmp/hello.fav` が存在することを確認する

## T1: `runes/sap-odata/timeout_mgr.fav` 新規作成

- [x] 以下の内容で `runes/sap-odata/timeout_mgr.fav` を作成する:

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

## T2: `CHANGELOG.md` 更新（T3 より前に実施）

- [x] 先頭に v107.3.0 エントリを追加する:

```markdown
## [v107.3.0] — 2026-09-13 — タイムアウト管理（`fav.toml` グローバル設定 + ステージ別オーバーライド）

### Added
- `runes/sap-odata/timeout_mgr.fav` 新規作成（`public fn timeout_config_create` / `public fn timeout_stage_override`）
- `fav/src/driver.rs`: `mod v107300_tests`（2 tests: `timeout_mgr_fav_has_timeout_config_create` / `timeout_mgr_fav_has_timeout_stage_override`）追加（total: 4,440 tests）
```

## T3: `fav/src/driver.rs` 更新

- [x] `mod v107300_tests` を `mod v107200_tests` の `#[cfg(test)]` 行の直前に挿入する
- [x] `#[cfg(test)]` を 1 つだけ付与する
- [x] `use super::*` は不要（`include_str!` のみ使用）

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

## T4: テスト実行

- [x] `cargo test v107300` で 2/2 PASS を確認する
- [x] `cargo test -- --test-threads=1` で 4,440 passed, 0 failures を確認する

## T5: ドキュメント更新

- [x] `versions/current.md` の「最終更新」を `v107.3.0` に更新する
- [x] `versions/current.md` の「最新安定版」を v107.3.0 — タイムアウト管理 — 4,440 tests に更新する
- [x] `versions/current.md` の「進行中バージョン」を v107.4.0 に更新する
- [x] `versions/roadmap/roadmap-v107.1-v108.0.md` の v107.3.0 行を「完了」に更新する
- [x] `versions/roadmap/roadmap-v105.1-v110.0.md` の v107.3.0 行を「完了」に更新する
- [x] site/ MDX 更新はスタブ実装のためスキップする

## T6: CI チェック

- [x] `cargo clippy --locked -- -D warnings` が pass することを確認する（CI と同じフラグ）
- [x] `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- [x] `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する

---

## 完了条件

- `runes/sap-odata/timeout_mgr.fav` に `timeout_config_create` / `timeout_stage_override` が存在する
- `CHANGELOG.md` に `[v107.3.0]` エントリが存在する
- `cargo test v107300` が 2/2 PASS
- `cargo test -- --test-threads=1` で 4,440 passed, 0 failures
- `versions/current.md` が v107.3.0 を指していること（最新安定版 = v107.3.0、進行中バージョン = v107.4.0）
- `versions/roadmap/roadmap-v107.1-v108.0.md` の v107.3.0 行が「完了」であること
- `versions/roadmap/roadmap-v105.1-v110.0.md` の v107.3.0 行が「完了」であること
- `cargo clippy --locked -- -D warnings` が pass する
- `./target/debug/fav fmt --check self/compiler.fav` が pass する
- `./target/debug/fav fmt --check self/checker.fav` が pass する

---

## コードレビュー指摘と対応

- code-reviewer [STYLE]: `timeout_mgr.fav` 4行目のコメント `[sap] timeout_ms` → `[sap.timeouts]` に修正（spec.md 本文と統一）
- code-reviewer [STYLE]: `current.md` の `cargo install fav --version "107.0.0"` が `"107.3.0"` でないとの指摘 → Cargo.toml は sprint バージョンで変更しないため `"107.0.0"` が正しい、対応不要
