# Spec: v100.8.0 — SAP OData エラーレスポンスパース

## Background

SAP OData v4 がエラーを返す場合、以下の形式のレスポンスが返る:

```json
{
  "error": {
    "code": "SY/530",
    "message": { "lang": "en", "value": "Entity not found" }
  }
}
```

現状は `Http.get_with_headers` 等のエラー時に `"HTTP 404: {raw_body}"` という文字列が返るだけで、
`error.code` / `error.message.value` を個別に取得できない。

ネストした JSON オブジェクトを扱う新プリミティブ + SAP エラーパーサー関数を追加する。

## Goals

1. `fav/src/backend/vm.rs` に `Json.get_object` / `Json.get_string_req` を追加する
2. `fav/src/middle/checker.rs` に両プリミティブの型エントリを追加する
3. `runes/sap-odata/types.fav` に `SapApiError` 型を追加する
4. `runes/sap-odata/parser.fav` に `parse_sap_error` を追加する
5. `fav/src/driver.rs` に確認テスト 2 件を追加する

## 新規 VM プリミティブ

### `Json.get_object(json: Json, key: String) -> Result<String, String>`

checker 上の型は `Json → String → Result<String, String>`。

v100.6.0 の `Json.get_array` と同様のパターン:
- 第 1 引数は VM レベルで `Variant("some", json_value)` を受け取り unwrap する（`none` なら `err_vm`）
- `json_object` の Record から key でフィールドを取得する
- フィールドが `json_object` の場合: `vm_json_to_serde` + `serde_json::to_string` で JSON 文字列化して `ok_vm(VMValue::Str(s))` を返す
- フィールドなし / オブジェクトでない場合: `err_vm(VMValue::Str(...))` を返す

> ネストオブジェクトを JSON 文字列として返す理由: `Json.parse` で再パース可能にし、
> `Json.get_string_req` や `Json.get_object` の連鎖呼び出しを可能にするため。

### `Json.get_string_req(json: Json, key: String) -> Result<String, String>`

checker 上の型は `Json → String → Result<String, String>`。

既存の `Json.get_string`（`Option<String>` を返す）の `Result` バリアント:
- 第 1 引数は `Variant("some", json_value)` を unwrap する
- `json_string` フィールドを取得して `ok_vm(VMValue::Str(s))` を返す
- フィールドなし / 文字列でない場合: `err_vm(VMValue::Str(...))` を返す

> `Json.get_string` は既存 API（Option を返す）のため、`bind` チェーンには使えない。
> `Json.get_string_req` が Result を返す新 API として提供する。

## 新規型（`runes/sap-odata/types.fav`）

```favnir
-- SAP OData v4 生エラーレスポンス型（v100.8.0）
-- {"error": {"code": "...", "message": {"lang": "en", "value": "..."}}} の型付き表現
public type SapApiError = {
    code:    String,
    message: String
}
```

## 新規 Rune 関数（`runes/sap-odata/parser.fav` に追記）

```favnir
-- SAP OData v4 エラーレスポンスをパースして SapApiError を返す
-- レスポンス例: {"error": {"code": "SY/530", "message": {"lang": "en", "value": "Entity not found"}}}
public fn parse_sap_error(json: String) -> Result<SapApiError, String> {
    bind error_json <- Json.get_object(Json.parse(json), "error")
    bind code       <- Json.get_string_req(Json.parse(error_json), "code")
    bind msg_json   <- Json.get_object(Json.parse(error_json), "message")
    bind message    <- Json.get_string_req(Json.parse(msg_json), "value")
    Result.ok(SapApiError { code: code, message: message })
}
```

## checker.rs 型エントリ

```rust
| ("Json", "get_object") => Some(Type::Result(
    Box::new(Type::String),
    Box::new(Type::String),
)),
| ("Json", "get_string_req") => Some(Type::Result(
    Box::new(Type::String),
    Box::new(Type::String),
)),
```

（`("Json", "get_array")` / `("Json", "get_int")` の直後に追加する）

## テスト

| テスト名 | 内容 |
|---|---|
| `json_get_object_and_string_req_dispatch_exists` | vm.rs に `"Json.get_object"` と `"Json.get_string_req"` が含まれることを確認 |
| `odata_parser_fav_has_parse_sap_error` | `runes/sap-odata/parser.fav` に `parse_sap_error` が含まれることを確認 |

期待テスト数: 4,295 + 2 = **4,297**

## Files to modify

| ファイル | 変更内容 |
|---|---|
| `fav/src/backend/vm.rs` | `Json.get_object` / `Json.get_string_req` ディスパッチを追加 |
| `fav/src/middle/checker.rs` | 両プリミティブの型エントリを追加 |
| `runes/sap-odata/types.fav` | `SapApiError` 型を追加 |
| `runes/sap-odata/parser.fav` | `parse_sap_error` を追記 |
| `fav/src/driver.rs` | `mod v100800_tests` 追加（2 テスト）、バージョン文字列更新 |
| `fav/Cargo.toml` | version `100.7.0` → `100.8.0` |
| `CHANGELOG.md` | v100.8.0 エントリ追加 |

> ロードマップでは `Json.get_string` を使っているが、既存 `Json.get_string` は `Option<String>` を返すため
> `bind` チェーンが不可能。v100.8.0 では `Result<String, String>` を返す `Json.get_string_req` を新設する。
> ロードマップの修正ファイルに `vm.rs` / `checker.rs` / `types.fav` が明示されていないが、
> `parse_sap_error` の実現に必要なため追加する。

## Success Criteria

- `fav build` が成功する
- `json_get_object_and_string_req_dispatch_exists` pass: vm.rs に両プリミティブが存在する
- `odata_parser_fav_has_parse_sap_error` pass: parser.fav に `parse_sap_error` が存在する
- `cargo test -j 1 -- --test-threads=1` で 4,297 tests, 0 failures
