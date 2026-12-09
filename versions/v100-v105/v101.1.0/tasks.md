# Tasks: v101.1.0 — CSRF トークン取得・付与

Status: COMPLETE

---

## T0: 着手前確認

- [x] `fav/Cargo.toml` の version が `101.0.0` であることを確認する
- [x] `fav/src/driver.rs` に `mod v101000_tests` が存在することを確認する
- [x] `fav/src/backend/vm.rs` に `"Http.get_with_headers_raw"` が含まれないことを確認する（未実装を確認）
- [x] `runes/sap-odata/csrf.fav` が存在しないことを確認する

---

## T1: `fav/src/backend/vm.rs` — `Http.get_with_headers_raw` 追加

- [x] `"Http.get_with_headers"` ブロックの直後に `"Http.get_with_headers_raw"` を追加する
  - [x] `args.len() != 2` ガードを追加する（url: String, headers: List）
  - [x] `ureq::get(&url)` を構築しヘッダーリストをループで付与する
  - [x] `.call()` でレスポンスを取得する
  - [x] `Ok(resp)` — 成功: `{"status": <int>, "headers": {...}, "body": "..."}` を `ok_vm` で返す
    - [x] ヘッダーは `resp.headers_names()` でイテレートし `resp.header(name)` で取得する
  - [x] `Err(ureq::Error::Status(status, resp))` — HTTP 4xx/5xx: ステータス付き JSON を `ok_vm` で返す
    - [x] `{"status": <status>, "headers": {...}, "body": "<error_body>"}` の形式で返す
  - [x] `Err(ureq::Error::Transport(err))` — `"timed out"` を含む場合は `"timeout: "` プレフィックスで `err_vm` を返す
    - [x] その他: `Ok(err_vm(VMValue::Str(format!("http error: {}", err))))` を返す（ok_vm で二重ラップしない）

---

## T2: `fav/src/backend/vm.rs` — `Http.get_response_header` 追加

- [x] `"Http.get_with_headers_raw"` ブロックの直後に `"Http.get_response_header"` を追加する
  - [x] `args.len() != 2` ガードを追加する（raw_resp: String, key: String）
  - [x] `serde_json::from_str` で raw_resp をパースする
  - [x] パース失敗: `Ok(err_vm(VMValue::Str("invalid raw response: ...".into())))` を返す
  - [x] `headers` オブジェクトから `key` を検索する（大文字小文字区別なし）
  - [x] ヘッダーが存在する: `Ok(ok_vm(VMValue::Str(value)))` を返す
  - [x] ヘッダーが存在しない: `Ok(err_vm(VMValue::Str(format!("header not found: {}", key))))` を返す

---

## T3: `fav/src/middle/checker.rs` — 型エントリ追加

- [x] `("Http", "get_with_headers")` のマッチアームの後に 2 つのアームを追加する
  - [x] `("Http", "get_with_headers_raw")` — `require_network_effect(span)` を呼ぶ（通信あり）
    ```rust
    ("Http", "get_with_headers_raw") => {
        self.require_network_effect(span);
        Some(Type::Result(Box::new(Type::String), Box::new(Type::String)))
    }
    ```
  - [x] `("Http", "get_response_header")` — エフェクト不要（JSON ローカルパースのみ）
    ```rust
    ("Http", "get_response_header") => {
        Some(Type::Result(Box::new(Type::String), Box::new(Type::String)))
    }
    ```

---

## T4: `runes/sap-odata/csrf.fav` — 新規作成

- [x] `runes/sap-odata/csrf.fav` を新規作成する
  - [x] ファイル先頭に `-- SAP OData CSRF トークン管理（v101.1.0）` コメントを追加する
  - [x] `use sap_odata.types` を追加する
  - [x] `use sap_odata.client` を追加する（`basic_auth_header` を利用するため）
  - [x] `public fn fetch_csrf_token(cfg: SapConfig) -> Result<String, String>` を追加する
    - [x] `Http.get_with_headers_raw` で `X-CSRF-Token: Fetch` を送信する
    - [x] `Http.get_response_header(resp, "X-CSRF-Token")` でトークンを抽出する
  - [x] `public fn odata_post_with_csrf(cfg: SapConfig, entity_set: String, body: String) -> Result<String, String>` を追加する
    - [x] `fetch_csrf_token` でトークンを取得する
    - [x] `Http.post_with_headers` に `X-CSRF-Token` ヘッダーを追加して POST する

---

## T5: `versions/current.md` — 最新安定版を v101.1.0 に更新

- [x] 「最終更新」行を `2026-09-06 (v101.1.0)` に更新する
- [x] 「最新安定版」欄を `v101.1.0` に更新する

---

## T6: `CHANGELOG.md` — v101.1.0 エントリ追加

- [x] 最上部に v101.1.0 エントリを追加する
  - [x] `Http.get_with_headers_raw` / `Http.get_response_header` VM プリミティブ追加を記載する
  - [x] `runes/sap-odata/csrf.fav` 新規作成を記載する

---

## T7: `fav/Cargo.toml` — バージョン更新

- [x] `version = "101.0.0"` → `version = "101.1.0"` に変更する

---

## T8: `fav/src/driver.rs` — テストモジュール追加

- [x] `mod v101000_tests { ... }` の直後に `mod v101100_tests` を追加する
- [x] `http_raw_primitives_dispatch_exists` テストを追加する
  - [x] `include_str!("backend/vm.rs").contains("\"Http.get_with_headers_raw\"")` を確認する
  - [x] `include_str!("backend/vm.rs").contains("\"Http.get_response_header\"")` を確認する
- [x] `csrf_fav_has_fetch_and_post_functions` テストを追加する
  - [x] `include_str!("../../runes/sap-odata/csrf.fav")` で読み取る（コンパイル時解決）
  - [x] `"public fn fetch_csrf_token"` が含まれることを確認する
  - [x] `"public fn odata_post_with_csrf"` が含まれることを確認する
- [x] driver.rs 内の `contains("version = \"101.0.0\"")` を `contains("version = \"101.1.0\"")` に一括更新する
- [x] driver.rs 内の `contains("101.0.0")` を `contains("101.1.0")` に一括更新する

---

## T9: ビルド & テスト

- [x] `cargo build` が成功することを確認する
- [x] `cargo test -j 8 -- --test-threads=1` で 4,305 tests, 0 failures を確認する

---

## T10: 最終 CI チェック

- [x] `cargo clippy --locked -- -D warnings` が pass することを確認する（CI と同じフラグ）
- [x] `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- [x] `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する
