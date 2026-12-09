# v105.6.0 Plan — SAP セッション管理

---

## 実装ステップ

### Step 1: 事前確認

- `fav/Cargo.toml` の version が `105.0.0` であることを確認する
- `fav/src/driver.rs` に `mod v105500_tests` が存在することを確認する
- `cargo test -- --test-threads=1` で 4,402 tests pass（0 failures）を確認する
- `runes/sap-odata/sap_odata.fav` に `public fn sap_with_client` が存在することを確認する（v105.5.0 完了済み）

### Step 2: `runes/sap-odata/session.fav` 新規作成

以下の内容で新規作成する。

```favnir
-- SAP OData セッション管理 Rune（v105.6.0）
-- Bearer トークンキャッシュと SAP セッション再利用を提供する

-- SAP セッション識別子を生成する（TTL 付きトークンキャッシュのスタブ）
-- sap_client: SAP 接続ベース URL
-- ttl_seconds: セッション有効期間（秒）
-- NOTE: v105.6.0 はスタブ実装。後続バージョンで Bearer トークンキャッシュを実装した SapSession 型に昇格予定。
public fn session_create(sap_client: String, ttl_seconds: Int) -> String {
    sap_client ++ "?session&ttl=" ++ Int.to_string(ttl_seconds)
}

-- セッション経由で OData GET リクエストを実行する
-- session: session_create で生成したセッション識別子
-- path: OData エンティティパス（例: "/A_BusinessPartner?$top=100"）
-- NOTE: v105.6.0 はスタブ実装。後続バージョンでキャッシュ済みトークンを使用した実 HTTP GET に昇格予定。
public fn session_get(session: String, path: String) -> Result<String, String> {
    Result.ok("session_get: " ++ path)
}
```

### Step 3: CHANGELOG + `versions/current.md` 更新

`CHANGELOG.md` の先頭（v105.5.0 エントリの直前）に v105.6.0 エントリを追加する。

```markdown
## [v105.6.0] — 2026-09-12 — SAP セッション管理

### Added
- `runes/sap-odata/session.fav` 新規作成（`public fn session_create` / `public fn session_get`）
- `fav/src/driver.rs`: `mod v105600_tests`（2 tests: `session_fav_has_session_create` / `session_fav_has_session_get`）追加（total: 4,404 tests）
```

`versions/current.md` の進行中バージョン欄を v105.6.0 に更新する。

### Step 4: `driver.rs` に `mod v105600_tests` 追加

`mod v105500_tests` の `#[cfg(test)]` 行の直前に以下を挿入する。

```rust
#[cfg(test)]
mod v105600_tests {
    // use super::* は不要（include_str! のみ使用）
    #[test]
    fn session_fav_has_session_create() {
        let src = include_str!("../../runes/sap-odata/session.fav");
        assert!(
            src.contains("public fn session_create"),
            "session.fav must have public fn session_create"
        );
    }

    #[test]
    fn session_fav_has_session_get() {
        let src = include_str!("../../runes/sap-odata/session.fav");
        assert!(
            src.contains("public fn session_get"),
            "session.fav must have public fn session_get"
        );
    }
}
```

### Step 5: テスト実行

```bash
cargo test v105600 -- --test-threads=1   # 2/2 PASS 確認
cargo test -- --test-threads=1           # 4404 passed, 0 failures 確認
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
Step 2（session.fav 新規作成）
  ↓
Step 3（CHANGELOG + current.md 更新）
  ↓
Step 4（driver.rs テスト追加）  ← session.fav が存在する必要がある
  ↓
Step 5（テスト実行）
  ↓
Step 6（CI チェック）
```
