# Tasks: v101.2.0 — OAuth2 Bearer トークン認証

Status: COMPLETE

---

## T0: 着手前確認

- [x] `fav/Cargo.toml` の version が `101.1.0` であることを確認する
- [x] `fav/src/driver.rs` に `mod v101100_tests` が存在することを確認する
- [x] `runes/sap-odata/btp_auth.fav` に `acquire_token_mock` は存在するが `acquire_oauth2_token` は含まれないことを確認する（未実装を確認）

---

## T1: `runes/sap-odata/btp_auth.fav` — 追加実装

- [x] 既存コードの末尾に `bearer_auth_header` ヘルパーを追加する
  ```favnir
  fn bearer_auth_header(token: String) -> String {
      String.concat(["Bearer ", token])
  }
  ```
- [x] `public fn acquire_oauth2_token` を追加する
  - [x] `bind form_body <- Result.ok(String.concat([...]))` でフォームボディを構築する
  - [x] `bind resp <- Http.post_with_headers(cred.token_url, form_body, [...])` でトークンを取得する
  - [x] `bind parsed <- Result.ok(Json.parse(resp))` で一度だけパースする
  - [x] `bind token <- Json.get_string_req(parsed, "access_token")` でトークン文字列を取得する
    - [x] `Json.get_string` （Option を返す）ではなく `Json.get_string_req` （Result を返す）を使う
  - [x] `bind exp <- Json.get_int(parsed, "expires_in")` で有効期限を取得する
  - [x] `Result.ok(BtpToken { access_token: token, expires_in: exp, token_type: "Bearer" })` を返す

---

## T2: `runes/sap-odata/sap_odata.fav` — re-export 追加

- [x] `public fn acquire_token_mock(...)` re-export の直後に `acquire_oauth2_token` の re-export を追加する
  ```favnir
  public fn acquire_oauth2_token(cred: btp_auth.BtpCredential) -> Result<BtpToken, String> {
      btp_auth.acquire_oauth2_token(cred)
  }
  ```

---

## T3: `CHANGELOG.md` — v101.2.0 エントリ追加

- [x] 最上部に v101.2.0 エントリを追加する
  - [x] `btp_auth.fav` に `acquire_oauth2_token` 実装を追加したことを記載する
  - [x] `sap_odata.fav` に `acquire_oauth2_token` re-export を追加したことを記載する
- [x] MILESTONE.md: 本バージョンでは更新しない（v102.0.0 宣言バージョンで実施）
- [x] site/ MDX: 本バージョンでは対象外（v101.8.0「SAP HTTP クライアント完全ガイド」で一括実施）

---

## T4: `fav/Cargo.toml` — バージョン更新

- [x] `version = "101.1.0"` → `version = "101.2.0"` に変更する

---

## T5: `fav/src/driver.rs` — テストモジュール追加

- [x] `mod v101100_tests { ... }` の直後に `mod v101200_tests` を追加する
- [x] `btp_auth_fav_has_acquire_oauth2_token` テストを追加する
  - [x] `include_str!("../../runes/sap-odata/btp_auth.fav").contains("public fn acquire_oauth2_token")` を確認する
- [x] `sap_odata_fav_reexports_acquire_oauth2_token` テストを追加する
  - [x] `include_str!("../../runes/sap-odata/sap_odata.fav").contains("public fn acquire_oauth2_token")` を確認する
- [x] driver.rs 内の `contains("version = \"101.1.0\"")` を `contains("version = \"101.2.0\"")` に一括更新する
- [x] driver.rs 内の `contains("101.1.0")` を `contains("101.2.0")` に一括更新する

---

## T6: `versions/current.md` — v101.2.0 に更新

- [x] 「最終更新」行を `2026-09-06 (v101.2.0)` に更新する
- [x] 「最新安定版」を `v101.2.0` に更新する

---

## T7: ビルド & テスト

- [x] `cargo build` が成功することを確認する
- [x] `cargo test -j 8 -- --test-threads=1` で 4,307 tests, 0 failures を確認する

---

## T8: 最終 CI チェック

- [x] `cargo clippy --locked -- -D warnings` が pass することを確認する（CI と同じフラグ）
- [x] `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- [x] `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する
