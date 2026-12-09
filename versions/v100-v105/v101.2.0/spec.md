# Spec: v101.2.0 — OAuth2 Bearer トークン認証

## Background

`runes/sap-odata/btp_auth.fav` は v99.1.0 で型定義（`BtpCredential` / `BtpToken`）と
テスト用 `acquire_token_mock` のみが実装されている。

v101.2.0 では SAP BTP の OAuth2 `client_credentials` フローによる
**本番用トークン取得関数 `acquire_oauth2_token`** を追加する。
また Bearer トークンを SAP OData ヘッダーに付与するヘルパー `bearer_auth_header` も追加する。

VM プリミティブの追加は不要（既存の `Http.post_with_headers` / `Json.parse` /
`Json.get_string_req` / `Json.get_int` を組み合わせる）。

## Goals

1. `runes/sap-odata/btp_auth.fav` に以下を追加する:
   - `fn bearer_auth_header(token: String) -> String`（内部ヘルパー）
   - `public fn acquire_oauth2_token(cred: BtpCredential) -> Result<BtpToken, String>`（実 HTTP）
2. `runes/sap-odata/sap_odata.fav` に `acquire_oauth2_token` の re-export を追加する
3. `fav/src/driver.rs` に `mod v101200_tests`（2 件）を追加する
4. `fav/Cargo.toml` のバージョンを `101.2.0` に更新する
5. `CHANGELOG.md` に v101.2.0 エントリを追加する
6. `versions/current.md` を v101.2.0 に更新する

## API 仕様

### bearer_auth_header（内部ヘルパー）

```favnir
fn bearer_auth_header(token: String) -> String {
    String.concat(["Bearer ", token])
}
```

### acquire_oauth2_token（実 HTTP 実装）

```favnir
-- OAuth2 client_credentials フローでトークンを取得する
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

**注意**: ロードマップのコード例にある `Json.get_string(parsed, ...)` は `Option<String>` を返すため
`bind` チェーンで使用できない。`Json.get_string_req`（`Result<String, String>` を返す）を使用する。

## Success Criteria

- `cargo test -j 8 -- --test-threads=1` で 4,307 tests, 0 failures
- `runes/sap-odata/btp_auth.fav` に `public fn acquire_oauth2_token` が存在する
- `runes/sap-odata/sap_odata.fav` に `acquire_oauth2_token` の re-export が存在する

## Files to Modify

- `runes/sap-odata/btp_auth.fav` — `bearer_auth_header` / `acquire_oauth2_token` 追加
- `runes/sap-odata/sap_odata.fav` — `acquire_oauth2_token` の re-export 追加
- `fav/src/driver.rs` — `mod v101200_tests` 追加
- `fav/Cargo.toml` — バージョン更新（101.1.0 → 101.2.0）
- `CHANGELOG.md` — v101.2.0 エントリ追加
- `versions/current.md` — v101.2.0 に更新

## Notes

- `Json.get_string` は `Option<String>` を返すため bind 不可。`Json.get_string_req` を使う
- `bind parsed <- Result.ok(Json.parse(resp))` で parse 結果を変数に束縛し 2 回のパースを避ける
- VM プリミティブの追加なし、checker.rs の変更なし
- MILESTONE.md: 機能バージョンのため更新不要（宣言バージョン v102.0.0 で追加）
- site/ MDX: v101.8.0「SAP HTTP クライアント完全ガイド」で一括実施（本バージョンでは対象外）
