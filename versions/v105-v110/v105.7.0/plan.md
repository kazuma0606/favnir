# v105.7.0 Plan — SAP エラーリカバリ基礎

---

## 実装ステップ

### Step 1: 事前確認

- `fav/Cargo.toml` の version が `105.0.0` であることを確認する
- `fav/src/driver.rs` に `mod v105600_tests` が存在することを確認する
- `cargo test -- --test-threads=1` で 4,404 tests pass（0 failures）を確認する
- `runes/sap-odata/session.fav` が存在することを確認する（v105.6.0 完了済み）

### Step 2: `runes/sap-odata/retry.fav` 新規作成

以下の内容で新規作成する。

```favnir
-- SAP OData エラーリカバリ Rune（v105.7.0）
-- 指数バックオフ付きリトライとフォールバック処理を提供する

-- 指数バックオフ付きリトライで OData パスに GET リクエストを送る
-- path: OData エンティティパス（例: "/A_BusinessPartner?$top=10"）
-- max_attempts: 最大試行回数
-- base_delay_ms: 初回リトライ待機時間（ミリ秒）
-- NOTE: v105.7.0 はスタブ実装。後続バージョンでクロージャ引数を受け取る実リトライロジックに昇格予定。
public fn retry_with_backoff(path: String, max_attempts: Int, base_delay_ms: Int) -> Result<String, String> {
    Result.ok("retry_with_backoff: " ++ path ++ " (attempts=" ++ Int.to_string(max_attempts) ++ ")")
}

-- フォールバック付きで OData パスに GET リクエストを送る（失敗時は fallback を返す）
-- path: OData エンティティパス
-- fallback: 失敗時に返すデフォルト値（JSON 文字列等）
-- NOTE: v105.7.0 はスタブ実装。後続バージョンでクロージャ引数を受け取る実フォールバックロジックに昇格予定。
public fn retry_with_fallback(path: String, fallback: String) -> Result<String, String> {
    Result.ok("retry_with_fallback: " ++ path)
}
```

### Step 3: CHANGELOG + `versions/current.md` 更新

`CHANGELOG.md` の先頭（v105.6.0 エントリの直前）に v105.7.0 エントリを追加する。

```markdown
## [v105.7.0] — 2026-09-12 — SAP エラーリカバリ基礎

### Added
- `runes/sap-odata/retry.fav` 新規作成（`public fn retry_with_backoff` / `public fn retry_with_fallback`）
- `fav/src/driver.rs`: `mod v105700_tests`（2 tests: `retry_fav_has_retry_with_backoff` / `retry_fav_has_retry_with_fallback`）追加（total: 4,406 tests）
```

`versions/current.md` の進行中バージョン欄を v105.7.0 に更新する。

### Step 4: `driver.rs` に `mod v105700_tests` 追加

`mod v105600_tests` の `#[cfg(test)]` 行の直前に以下を挿入する。

```rust
#[cfg(test)]
mod v105700_tests {
    // use super::* は不要（include_str! のみ使用）
    #[test]
    fn retry_fav_has_retry_with_backoff() {
        let src = include_str!("../../runes/sap-odata/retry.fav");
        assert!(
            src.contains("public fn retry_with_backoff"),
            "retry.fav must have public fn retry_with_backoff"
        );
    }

    #[test]
    fn retry_fav_has_retry_with_fallback() {
        let src = include_str!("../../runes/sap-odata/retry.fav");
        assert!(
            src.contains("public fn retry_with_fallback"),
            "retry.fav must have public fn retry_with_fallback"
        );
    }
}
```

### Step 5: テスト実行

```bash
cargo test v105700 -- --test-threads=1   # 2/2 PASS 確認
cargo test -- --test-threads=1           # 4406 passed, 0 failures 確認
cargo test -- --test-threads=8           # 並列テスト対応確認
```

### Step 6: CI チェック

```bash
cargo clippy --locked -- -D warnings
./target/debug/fav fmt --check self/compiler.fav
./target/debug/fav fmt --check self/checker.fav
```

---

## 依存関係図

```
Step 1（事前確認）
  ↓
Step 2（retry.fav 新規作成）
  ↓
Step 3（CHANGELOG + current.md 更新）
  ↓
Step 4（driver.rs テスト追加）  ← retry.fav が存在する必要がある
  ↓
Step 5（テスト実行）
  ↓
Step 6（CI チェック）
```
