# Plan: v101.2.0 — OAuth2 Bearer トークン認証

## 実装順序

### Step 1: `runes/sap-odata/btp_auth.fav` — 追加実装

既存の型定義・`acquire_token_mock` の後に以下を追加する:

```favnir
-- Bearer トークンで Authorization ヘッダー値を生成する（内部ヘルパー）
fn bearer_auth_header(token: String) -> String {
    String.concat(["Bearer ", token])
}

-- OAuth2 client_credentials フローで SAP BTP アクセストークンを取得する（v101.2.0）
-- 既存の acquire_token_mock とは異なり実際の HTTP リクエストを送信する
public fn acquire_oauth2_token(cred: BtpCredential) -> Result<BtpToken, String> {
    bind form_body <- Result.ok(String.concat([
        "grant_type=client_credentials&client_id=", cred.client_id,
        "&client_secret=", cred.client_secret
    ]))
    bind resp   <- Http.post_with_headers(cred.token_url, form_body, [
        ("Content-Type", "application/x-www-form-urlencoded")
    ])
    bind parsed <- Result.ok(Json.parse(resp))
    bind token  <- Json.get_string_req(parsed, "access_token")
    bind exp    <- Json.get_int(parsed, "expires_in")
    Result.ok(BtpToken { access_token: token, expires_in: exp, token_type: "Bearer" })
}
```

### Step 2: `runes/sap-odata/sap_odata.fav` — re-export 追加

既存の `acquire_token_mock` re-export の直後に追加する:

```favnir
public fn acquire_oauth2_token(cred: btp_auth.BtpCredential) -> Result<BtpToken, String> {
    btp_auth.acquire_oauth2_token(cred)
}
```

### Step 3: `CHANGELOG.md` — v101.2.0 エントリ追加

最上部に追加する。

### Step 4: `fav/Cargo.toml` — バージョン更新

`version = "101.1.0"` → `version = "101.2.0"` に変更する。

### Step 5: `fav/src/driver.rs` — テストモジュール追加

`mod v101100_tests { ... }` の直後に `mod v101200_tests` を追加する。
driver.rs 内の全 `101.1.0` 文字列を `101.2.0` に一括置換する（`replace_all: true`）。

- テスト 1: `btp_auth_fav_has_acquire_oauth2_token`
  - `include_str!("../../runes/sap-odata/btp_auth.fav").contains("public fn acquire_oauth2_token")`
- テスト 2: `sap_odata_fav_reexports_acquire_oauth2_token`
  - `include_str!("../../runes/sap-odata/sap_odata.fav").contains("public fn acquire_oauth2_token")`

### Step 6: `versions/current.md` — v101.2.0 に更新

- 「最終更新」行を `2026-09-06 (v101.2.0)` に更新する
- 「最新安定版」を `v101.2.0` に更新する

### Step 7: `cargo test` — 全テスト通過確認

`cargo test -j 8 -- --test-threads=1` で 4,307 tests, 0 failures を確認する。

### Step 8: CI チェック

- `cargo clippy --locked -- -D warnings` が pass することを確認する
- `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する
