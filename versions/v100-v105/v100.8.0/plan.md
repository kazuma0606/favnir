# Plan: v100.8.0 — SAP OData エラーレスポンスパース

## 実装ステップ（依存順）

### Step 1: `fav/src/backend/vm.rs` — `Json.get_object` / `Json.get_string_req` 追加

`Json.get_int` ブロックの直後（`Json.get_array` / `Json.get_int` のグループ末尾）に追加する。

**`Json.get_object`** — `(json_opt, key) -> Result<String, String>`:
1. `args.len() != 2` ガードを追加する
2. 第 1 引数を `Variant("some", inner)` でアンラップする（`none` なら `err_vm` を返す）
3. `inner` が `Variant("json_object", Some(record))` なら Record を取り出す
4. `record.get(&key)` で値を取得する
5. 値が `Variant("json_object", ...)` なら `vm_json_to_serde` + `serde_json::to_string` で JSON 文字列化して `ok_vm(VMValue::Str(s))` を返す
6. フィールドなし / オブジェクトでない場合: `err_vm(VMValue::Str(...))` を返す

> `Json.get_array` と同じ構造。`json_array` → `json_object` に置換するだけ。

**`Json.get_string_req`** — `(json_opt, key) -> Result<String, String>`:
1. `args.len() != 2` ガードを追加する
2. 第 1 引数を `Variant("some", inner)` でアンラップする（`none` なら `err_vm` を返す）
3. `inner` が `Variant("json_object", Some(record))` なら Record を取り出す
4. `record.get(&key)` で値を取得する
5. 値が `Variant("json_string", Some(VMValue::Str(s)))` なら `ok_vm(VMValue::Str(s))` を返す
6. フィールドなし / 文字列でない場合: `err_vm(VMValue::Str(...))` を返す

> `Json.get_int` の `json_int` → `json_string` 置換バージョン。

### Step 2: `fav/src/middle/checker.rs` — 型エントリ追加

`("Json", "get_int")` のブロック直後（`("Json", _)` catch-all の前）に追加する:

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

### Step 3: `runes/sap-odata/types.fav` — `SapApiError` 型追加

ファイル末尾に追加する:

```favnir
-- SAP OData v4 生エラーレスポンス型（v100.8.0）
-- {"error": {"code": "...", "message": {"lang": "en", "value": "..."}}} の型付き表現
public type SapApiError = {
    code:    String,
    message: String
}
```

### Step 4: `runes/sap-odata/parser.fav` — `parse_sap_error` 追記

既存関数の後に追加する:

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

### Step 5: `CHANGELOG.md` 更新

v100.8.0 エントリを最上部に追加する。

### Step 6: `fav/Cargo.toml` バージョン更新

`version = "100.7.0"` → `version = "100.8.0"`

### Step 7: `fav/src/driver.rs` — テストモジュール追加

```rust
mod v100800_tests {
    // use super::* は不要（外部シンボル未使用）
    #[test]
    fn json_get_object_and_string_req_dispatch_exists() {
        let vm = include_str!("backend/vm.rs");
        assert!(vm.contains("\"Json.get_object\""), "vm.rs should have Json.get_object dispatch");
        assert!(vm.contains("\"Json.get_string_req\""), "vm.rs should have Json.get_string_req dispatch");
    }

    #[test]
    fn odata_parser_fav_has_parse_sap_error() {
        let src = std::fs::read_to_string("../runes/sap-odata/parser.fav")
            .expect("runes/sap-odata/parser.fav should be readable");
        assert!(src.contains("parse_sap_error"), "parser.fav should have parse_sap_error");
    }
}
```

### Step 8: バージョン文字列の一括更新

- `contains("version = \"100.7.0\"")` → `contains("version = \"100.8.0\"")` を `replace_all`
- `contains("100.7.0")` (prefix なし) → `contains("100.8.0")` を `replace_all`

### Step 9: ビルド & テスト

`cargo test -j 8 -- --test-threads=1` で 4,297 tests, 0 failures を確認する。
