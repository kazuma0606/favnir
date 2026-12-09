# v105.5.0 Plan — マルチテナント対応

---

## 実装ステップ

### Step 1: 事前確認

- `fav/Cargo.toml` の version が `105.0.0` であることを確認する
- `fav/src/driver.rs` に `mod v105400_tests` が存在することを確認する
- `cargo test -- --test-threads=1` で 4,400 tests pass（0 failures）を確認する
- `runes/sap-odata/sap_odata.fav` に `public fn sap_system` が存在することを確認する（v105.4.0 完了済み）

### Step 2: `runes/sap-odata/sap_odata.fav` に `sap_tenant_client_code` / `sap_with_client` を追加

`sap_system` 関数の後に以下を追記する。

```favnir
-- テナント ID から SAP クライアントコードを解決する
-- tenant_id: テナント識別子（例: "TENANT_001"）
-- NOTE: v105.5.0 はスタブ実装。後続バージョンで fav.toml または環境変数からテナントマップを読み込む実装に昇格予定。
public fn sap_tenant_client_code(tenant_id: String) -> String {
    "100"
}

-- SAP クライアントコードを差し替えた接続識別子を返す
-- sap_client: ベース SAP 接続
-- client_code: テナント固有の SAP クライアントコード（例: "100"）
-- NOTE: v105.5.0 はスタブ実装。後続バージョンで sap-client ヘッダーを注入する実 HTTP 接続に昇格予定。
public fn sap_with_client(sap_client: String, client_code: String) -> String {
    sap_client ++ "?sap-client=" ++ client_code
}
```

### Step 3: CHANGELOG + `versions/current.md` 更新

`CHANGELOG.md` の先頭（v105.4.0 エントリの直前）に v105.5.0 エントリを追加する。

```markdown
## [v105.5.0] — 2026-09-12 — マルチテナント対応

### Added
- `runes/sap-odata/sap_odata.fav`: `public fn sap_tenant_client_code` / `public fn sap_with_client` 追加（マルチテナント接続スタブ）
- `fav/src/driver.rs`: `mod v105500_tests`（2 tests: `sap_odata_fav_has_sap_with_client` / `sap_odata_fav_has_tenant_client_code`）追加（total: 4,402 tests）
```

`versions/current.md` の進行中バージョン欄を v105.5.0 に更新する。

### Step 4: `driver.rs` に `mod v105500_tests` 追加

`mod v105400_tests` の `#[cfg(test)]` 行の直前に以下を挿入する。

```rust
#[cfg(test)]
mod v105500_tests {
    // use super::* は不要（include_str! のみ使用）
    #[test]
    fn sap_odata_fav_has_sap_with_client() {
        let src = include_str!("../../runes/sap-odata/sap_odata.fav");
        assert!(
            src.contains("public fn sap_with_client"),
            "sap_odata.fav must have public fn sap_with_client"
        );
    }

    #[test]
    fn sap_odata_fav_has_tenant_client_code() {
        let src = include_str!("../../runes/sap-odata/sap_odata.fav");
        assert!(
            src.contains("public fn sap_tenant_client_code"),
            "sap_odata.fav must have public fn sap_tenant_client_code"
        );
    }
}
```

### Step 5: テスト実行

```bash
cargo test v105500 -- --test-threads=1   # 2/2 PASS 確認
cargo test -- --test-threads=1           # 4402 passed, 0 failures 確認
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
Step 2（sap_odata.fav に sap_tenant_client_code / sap_with_client 追加）
  ↓
Step 3（CHANGELOG + current.md 更新）
  ↓
Step 4（driver.rs テスト追加）
  ↓
Step 5（テスト実行）
  ↓
Step 6（CI チェック）
```

---

## 後続バージョンへの引き継ぎ事項

- `sap_tenant_client_code` / `sap_with_client` は v105.5.0 ではスタブ実装。
  後続バージョンで `ctx.sap.tenant_client_code(tenant_id)` / `ctx.sap.with_client(client_code).get(...)`
  メソッドチェーン形式（ロードマップ記述形式）への昇格が必要。
