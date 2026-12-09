# Spec: v100.7.0 — SAP OData write 系 HTTP プリミティブ追加

## Background

`runes/sap-odata/client.fav` には現在 `odata_get` / `odata_list`（GET 系）しかない。
SAP OData v4 の CUD 操作（作成・更新・削除）を行うには以下の VM プリミティブが必要だが未実装:

- `Http.post_with_headers(url, body, headers)` — POST（エンティティ作成）
- `Http.patch_with_headers(url, body, headers)` — PATCH（エンティティ更新）
- `Http.delete_with_headers(url, headers)` — DELETE（エンティティ削除）

また `Http.get_with_headers`（v100.1.0 で vm.rs に追加済み）が `checker.rs` に未登録のため、
`fav check` でこれを呼ぶコードが型チェックエラーになる問題がある。v100.7.0 でまとめて補完する。

## Goals

1. `fav/src/backend/vm.rs` に `Http.post_with_headers` / `Http.patch_with_headers` / `Http.delete_with_headers` を追加する
2. `fav/src/middle/checker.rs` に 4 関数（`get_with_headers` 補完 + 3 新規）の型エントリを追加する
3. `runes/sap-odata/client.fav` に `odata_create` / `odata_update` / `odata_delete` を追加する
4. `fav/src/driver.rs` に確認テスト 2 件を追加する

## 新規 VM プリミティブ

### `Http.post_with_headers(url: String, body: String, headers: List<(String,String)>) -> Result<String, String>`

`Http.get_with_headers` と同じヘッダー処理（`List<(String,String)>` タプルリスト）を使用。
`ureq::post(&url)` でヘッダーを順に `.set(k, v)` し、`.send_string(body)` でリクエスト送信。
成功時はレスポンスボディ文字列を `ok_vm(VMValue::Str(body))` で返す。

### `Http.patch_with_headers(url: String, body: String, headers: List<(String,String)>) -> Result<String, String>`

`ureq::request("PATCH", &url)` を使用し、他は `post_with_headers` と同様。

### `Http.delete_with_headers(url: String, headers: List<(String,String)>) -> Result<String, String>`

body なし。`ureq::delete(&url)` を使用。ヘッダー処理は同様。
成功時はレスポンスボディ文字列（通常空）を `ok_vm(VMValue::Str(body))` で返す。

## checker.rs 型エントリ

```rust
| ("Http", "get_with_headers")
| ("Http", "post_with_headers")
| ("Http", "patch_with_headers")
| ("Http", "delete_with_headers") => {
    self.require_network_effect(span);
    Some(Type::Result(
        Box::new(Type::String),
        Box::new(Type::String),
    ))
}
```

## 新規 Rune 関数（`runes/sap-odata/client.fav` に追加）

```favnir
-- POST: エンティティ作成（OData v4 POST）
-- body は JSON 文字列を呼び出し側で用意する
public fn odata_create(cfg: SapConfig, entity_set: String, body: String) -> Result<String, String> {
    bind url <- Result.ok(String.concat([cfg.base_url, "/", entity_set]))
    Http.post_with_headers(url, body, [
        ("Authorization", basic_auth_header(cfg.username, cfg.password)),
        ("sap-client",    cfg.client),
        ("Content-Type",  "application/json"),
        ("Accept",        "application/json")
    ])
}

-- PATCH: エンティティ更新（OData v4 PATCH）
public fn odata_update(cfg: SapConfig, entity_set: String, key: String, body: String) -> Result<String, String> {
    bind url <- Result.ok(String.concat([cfg.base_url, "/", entity_set, "('", key, "')"]))
    Http.patch_with_headers(url, body, [
        ("Authorization", basic_auth_header(cfg.username, cfg.password)),
        ("sap-client",    cfg.client),
        ("Content-Type",  "application/json"),
        ("Accept",        "application/json")
    ])
}

-- DELETE: エンティティ削除（OData v4 DELETE）
public fn odata_delete(cfg: SapConfig, entity_set: String, key: String) -> Result<String, String> {
    bind url <- Result.ok(String.concat([cfg.base_url, "/", entity_set, "('", key, "')"]))
    Http.delete_with_headers(url, [
        ("Authorization", basic_auth_header(cfg.username, cfg.password)),
        ("sap-client",    cfg.client),
        ("Accept",        "application/json")
    ])
}
```

## テスト

| テスト名 | 内容 |
|---|---|
| `http_write_primitives_dispatch_exists` | vm.rs に `"Http.post_with_headers"` / `"Http.patch_with_headers"` / `"Http.delete_with_headers"` が含まれることを確認 |
| `odata_client_fav_has_write_functions` | `runes/sap-odata/client.fav` に `odata_create` / `odata_update` / `odata_delete` が含まれることを確認 |

期待テスト数: 4,293 + 2 = **4,295**

## Files to modify

| ファイル | 変更内容 |
|---|---|
| `fav/src/backend/vm.rs` | `Http.post_with_headers` / `Http.patch_with_headers` / `Http.delete_with_headers` ディスパッチ追加 |
| `fav/src/middle/checker.rs` | `Http.get_with_headers` 補完 + 3 新規の型エントリを追加 |
| `runes/sap-odata/client.fav` | `odata_create` / `odata_update` / `odata_delete` 追加 |
| `fav/src/driver.rs` | `mod v100700_tests` 追加（2 テスト）、バージョン文字列更新 |
| `fav/Cargo.toml` | version `100.6.0` → `100.7.0` |
| `CHANGELOG.md` | v100.7.0 エントリ追加 |

## Success Criteria

- `fav build` が成功する
- `http_write_primitives_dispatch_exists` pass: vm.rs に 3 プリミティブが存在する
- `odata_client_fav_has_write_functions` pass: client.fav に 3 関数が存在する
- `cargo test -j 1 -- --test-threads=1` で 4,295 tests, 0 failures
