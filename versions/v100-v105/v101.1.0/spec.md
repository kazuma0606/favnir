# Spec: v101.1.0 — CSRF トークン取得・付与

## Background

SAP OData では POST / PUT / PATCH / DELETE の前に CSRF トークンを取得する必要がある。
`X-CSRF-Token: Fetch` ヘッダーで GET リクエストを送り、レスポンスヘッダーの
`X-CSRF-Token` 値を後続の write リクエストに付与する。

これを実現するために以下が必要:
1. レスポンスヘッダーを含む「生レスポンス」を返す VM プリミティブ `Http.get_with_headers_raw`
2. 生レスポンスから特定ヘッダーを抽出する VM プリミティブ `Http.get_response_header`
3. これらを組み合わせた Favnir 実装 `runes/sap-odata/csrf.fav`

## Goals

1. `Http.get_with_headers_raw` VM プリミティブを追加する
   - シグネチャ: `(url: String, headers: List<(String,String)>) -> Result<String, String>`
   - 戻り値の String は JSON エンコードされた生レスポンス: `{"status": 200, "headers": {...}, "body": "..."}`
2. `Http.get_response_header` VM プリミティブを追加する
   - シグネチャ: `(raw_resp: String, key: String) -> Result<String, String>`
   - `raw_resp` の JSON をパースしてヘッダー値を返す
3. `fav/src/middle/checker.rs` に型エントリを追加する
4. `runes/sap-odata/csrf.fav` を新規作成する（`fetch_csrf_token` / `odata_post_with_csrf`）
5. `fav/src/driver.rs` に `mod v101100_tests` を追加する（2 件）

## API 仕様

### Http.get_with_headers_raw（VM プリミティブ）

```
// 入力
url:     String
headers: List<(String, String)>

// 出力（成功）
Result.ok(json_string)
// json_string = {"status": <int>, "headers": {<key>: <value>,...}, "body": "<string>"}

// 出力（失敗）
Result.err("http error: <message>")  // タイムアウトは "timeout: <message>"
```

### Http.get_response_header（VM プリミティブ）

```
// 入力
raw_resp: String  -- Http.get_with_headers_raw の成功値
key:      String  -- ヘッダー名（大文字小文字区別なし）

// 出力
Result.ok(<header_value>)  // ヘッダーが存在する場合
Result.err("header not found: <key>")  // ヘッダーが存在しない場合
Result.err("invalid raw response: ...")  // JSON パース失敗
```

**エフェクト設計**: `Http.get_response_header` は JSON 文字列をローカルでパースするだけでネットワーク通信を行わない。
そのため `!Http` エフェクトは不要とし、checker.rs のアームは `get_with_headers_raw` と分離する。
- `Http.get_with_headers_raw` → `require_network_effect(span)` あり
- `Http.get_response_header` → エフェクト不要（`!Http` なしの関数から呼び出し可能）

### Http.get_with_headers_raw のエラー処理

```
// Transport エラー（タイムアウト等）
Result.err("timeout: <message>")    // "timed out" を含む場合
Result.err("http error: <message>") // その他トランスポートエラー

// HTTP Status エラー（4xx/5xx）
// 生レスポンスとして ok_vm で返す（ステータスコード付き JSON）
// {"status": 403, "headers": {...}, "body": "<error_body>"}
// 呼び出し側が status コードを確認してエラー判断を行う設計
```

### csrf.fav — Favnir 実装

```favnir
-- CSRF トークン取得（runes/sap-odata/csrf.fav）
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

-- CSRF トークンを付与した POST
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

## Success Criteria

- `cargo test -j 8 -- --test-threads=1` で 4,305 tests, 0 failures
- `vm.rs` に `"Http.get_with_headers_raw"` / `"Http.get_response_header"` のディスパッチが存在する
- `runes/sap-odata/csrf.fav` に `public fn fetch_csrf_token` / `public fn odata_post_with_csrf` が存在する

## Files to Modify

- `fav/src/backend/vm.rs` — `Http.get_with_headers_raw` / `Http.get_response_header` 追加
- `fav/src/middle/checker.rs` — 型エントリ追加（`get_with_headers_raw` は `!Http` エフェクトあり、`get_response_header` はエフェクトなし）
- `runes/sap-odata/csrf.fav` — 新規作成
- `fav/src/driver.rs` — `mod v101100_tests` 追加
- `fav/Cargo.toml` — バージョン更新（101.0.0 → 101.1.0）
- `CHANGELOG.md` — v101.1.0 エントリ追加
- `versions/current.md` — 最新安定版を v101.1.0 に更新

## Notes

- **MILESTONE.md**: 機能バージョンのため更新不要（宣言バージョン v102.0.0 で追加）
- **site/ MDX**: `site/content/docs/runes/sap-odata.mdx` の更新は v101.8.0「SAP HTTP クライアント完全ガイド」で一括実施（v101.1.0 では対象外）
