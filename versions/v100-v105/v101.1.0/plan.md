# Plan: v101.1.0 — CSRF トークン取得・付与

## 実装順序

### Step 1: `fav/src/backend/vm.rs` — `Http.get_with_headers_raw` 追加

`Http.get_with_headers`（既存）の直後に追加する。

- `args.len() != 2` ガード（url: String, headers: List）
- `ureq::get(&url)` を構築し、ヘッダーリストをループで付与する
- `.call()` でレスポンスを取得する（3 分岐でハンドリング）:
  - `Ok(resp)` — 成功: ステータスコード・ヘッダーマップ・body を JSON に組み立てて `ok_vm` を返す
    - JSON 形式: `{"status": <int>, "headers": {"<key>": "<value>", ...}, "body": "<body_string>"}`
    - ヘッダーは `resp.headers_names()` でイテレートし `resp.header(name)` で値を取得する
  - `Err(ureq::Error::Status(status, resp))` — HTTP 4xx/5xx: ステータス付き JSON を `ok_vm` で返す
    - `{"status": <status>, "headers": {...}, "body": "<error_body>"}` の形式で返す
    - 呼び出し側（csrf.fav 等）が status フィールドを確認してエラー判断を行う設計
  - `Err(ureq::Error::Transport(err))` — トランスポートエラー:
    - `"timed out"` を含む場合: `Ok(err_vm(VMValue::Str(format!("timeout: {}", err))))`
    - その他: `Ok(err_vm(VMValue::Str(format!("http error: {}", err))))` （`ok_vm` で二重ラップしない）

### Step 2: `fav/src/backend/vm.rs` — `Http.get_response_header` 追加

`Http.get_with_headers_raw` の直後に追加する。

- `args.len() != 2` ガード（raw_resp: String, key: String）
- `raw_resp` を `serde_json::from_str` でパースする
- パース失敗: `Ok(err_vm(VMValue::Str("invalid raw response: ...".into())))`
- `headers` オブジェクトから `key`（大文字小文字区別なし）を検索する
- ヘッダーが存在する: `Ok(ok_vm(VMValue::Str(value)))`
- ヘッダーが存在しない: `Ok(err_vm(VMValue::Str(format!("header not found: {}", key))))`

### Step 3: `fav/src/middle/checker.rs` — 型エントリ追加

`("Http", "get_with_headers")` の後に 2 つのアームを追加する:

```rust
// get_with_headers_raw はネットワーク通信あり → !Http エフェクト必須
("Http", "get_with_headers_raw") => {
    self.require_network_effect(span);
    Some(Type::Result(Box::new(Type::String), Box::new(Type::String)))
}
// get_response_header は JSON ローカルパースのみ → エフェクト不要
("Http", "get_response_header") => {
    Some(Type::Result(Box::new(Type::String), Box::new(Type::String)))
}
```

### Step 4: `runes/sap-odata/csrf.fav` — 新規作成

```favnir
-- SAP OData CSRF トークン管理（v101.1.0）
use sap_odata.types
use sap_odata.client

public fn fetch_csrf_token(cfg: SapConfig) -> Result<String, String> {
    bind resp <- Http.get_with_headers_raw(
        String.concat([cfg.base_url, "/"]),
        [
            ("Authorization", basic_auth_header(cfg.username, cfg.password)),
            ("X-CSRF-Token", "Fetch"),
            ("sap-client",   cfg.client)
        ]
    )
    Http.get_response_header(resp, "X-CSRF-Token")
}

public fn odata_post_with_csrf(cfg: SapConfig, entity_set: String, body: String) -> Result<String, String> {
    bind token <- fetch_csrf_token(cfg)
    Http.post_with_headers(
        String.concat([cfg.base_url, "/", entity_set]),
        body,
        [
            ("Authorization", basic_auth_header(cfg.username, cfg.password)),
            ("X-CSRF-Token",  token),
            ("Content-Type",  "application/json"),
            ("Accept",        "application/json")
        ]
    )
}
```

### Step 5: `CHANGELOG.md` — v101.1.0 エントリ追加

最上部に追加する。

### Step 6: `fav/Cargo.toml` — バージョン更新

`version = "101.0.0"` → `version = "101.1.0"` に変更する。

### Step 7: `fav/src/driver.rs` — テストモジュール追加

`mod v101000_tests { ... }` の直後に `mod v101100_tests` を追加する。
driver.rs 内の全 `101.0.0` 文字列を `101.1.0` に一括置換する（`replace_all: true`）。

- テスト 1: `http_raw_primitives_dispatch_exists`
  - `include_str!("backend/vm.rs").contains("\"Http.get_with_headers_raw\"")`
  - `include_str!("backend/vm.rs").contains("\"Http.get_response_header\"")`
- テスト 2: `csrf_fav_has_fetch_and_post_functions`
  - `include_str!("../../runes/sap-odata/csrf.fav")`
  - `.contains("public fn fetch_csrf_token")`
  - `.contains("public fn odata_post_with_csrf")`
  - ※ `include_str!` パス基準は `fav/src/`（`../../` = リポジトリルート）

### Step 8: `cargo test` — 全テスト通過確認

`cargo test -j 8 -- --test-threads=1` で 4,305 tests, 0 failures を確認する。

### Step 9: CI チェック
- `cargo clippy --locked -- -D warnings` が pass することを確認する
- `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する
