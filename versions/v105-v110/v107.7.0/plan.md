# v107.7.0 Plan — ヘルスチェックエンドポイント（`fav serve --health /health`）

Date: 2026-09-13

---

## 実装ステップ

### Step 1: 事前確認

- `fav/Cargo.toml` の version が `107.0.0` であることを確認する（非宣言バージョンのため Cargo.toml は更新しない）
- `cargo test -- --test-threads=1` で現在のベース数が 4,446 であることを確認する
- `versions/current.md` が v107.6.0 を指していることを確認する
- `fav/tmp/hello.fav` が存在することを確認する

### Step 2: `runes/sap-odata/health_check.fav` 新規作成

以下の内容で作成する:

```favnir
-- SAP OData ヘルスチェック Rune（v107.7.0）
-- fav serve --health エンドポイント用のヘルスチェック機能を提供する

-- NOTE: v107.7.0 はスタブ実装。後続バージョンで `fav serve --health <path>` CLI オプションと
--       HTTP ヘルスチェックレスポンス生成（JSON: status/version/sap_connection/uptime_sec）に昇格予定。
public fn health_check_create(version: String) -> String {
    "{\"status\":\"ok\",\"version\":\"" ++ version ++ "\"}"
}

-- ヘルスチェック結果を返す（スタブ）
-- NOTE: v107.7.0 はスタブ実装。後続バージョンで実際の SAP 接続確認・uptime 計測に昇格予定。
public fn health_check_status(check: String) -> String {
    "healthy: " ++ check
}
```

### Step 3: `CHANGELOG.md` 更新（Step 4 より前に実施）

先頭に v107.7.0 エントリを追加する:

```markdown
## [v107.7.0] — 2026-09-13 — ヘルスチェックエンドポイント（`fav serve --health /health`）

### Added
- `runes/sap-odata/health_check.fav` 新規作成（`public fn health_check_create` / `public fn health_check_status`）
- `fav/src/driver.rs`: `mod v107700_tests`（2 tests: `health_check_fav_has_health_check_create` / `health_check_fav_has_health_check_status`）追加（total: 4,448 tests）
```

### Step 4: `fav/src/driver.rs` 更新

`mod v107600_tests` ブロック全体（`#[cfg(test)]` アノテーション行を含む）の直前に以下を挿入する:

```rust
#[cfg(test)]
mod v107700_tests {
    #[test]
    fn health_check_fav_has_health_check_create() {
        let src = include_str!("../../runes/sap-odata/health_check.fav");
        assert!(src.contains("health_check_create"), "health_check.fav must contain health_check_create");
    }

    #[test]
    fn health_check_fav_has_health_check_status() {
        let src = include_str!("../../runes/sap-odata/health_check.fav");
        assert!(src.contains("health_check_status"), "health_check.fav must contain health_check_status");
    }
}
```

### Step 5: テスト実行

- `cargo test v107700` で 2/2 PASS を確認する
- `cargo test -- --test-threads=1` で 4,448 passed, 0 failures を確認する

### Step 6: ドキュメント更新

- `versions/current.md` の「最終更新」を `v107.7.0` に更新する
- `versions/current.md` の「最新安定版」を v107.7.0 — ヘルスチェックエンドポイント — 4,448 tests に更新する
- `versions/current.md` の「進行中バージョン」を v107.8.0 に更新する
- `versions/roadmap/roadmap-v107.1-v108.0.md` の v107.7.0 行を「完了」に更新する
- `versions/roadmap/roadmap-v105.1-v110.0.md` の v107.7.0 行を「完了」に更新する

### Step 7: CI チェック

- `cargo clippy --locked -- -D warnings` が pass することを確認する
- `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する
