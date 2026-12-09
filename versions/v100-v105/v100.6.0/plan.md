# Plan: v100.6.0 — OData v4 JSON レスポンスパース

## 実装ステップ（依存順）

### Step 1: `fav/src/backend/vm.rs` — `Json.get_array` / `Json.get_int` 追加

`Json.get_float_map` の直後（または `Json.get_string` ブロック群の末尾）に追加する。

**`Json.get_array`** — `Option<Json>` + key → `Result<String, String>`:
1. `args.len() != 2` ガードを追加する
2. 第 1 引数が `Variant("some", Some(inner))` なら `inner` を取り出す（`none` なら `err_vm` を返す）
3. `inner` が `Variant("json_object", Some(record))` なら `Record` を取り出す
4. `record.get(&key)` で値を取得する
5. 値が `Variant("json_array", ...)` なら `vm_json_to_serde` + `serde_json::to_string` で JSON 文字列に変換して `ok_vm(VMValue::Str(s))` を返す
6. 値が存在しない / 配列でない場合は `err_vm(VMValue::Str(...))` を返す

**`Json.get_int`** — `Option<Json>` + key → `Result<Int, String>`:
1. `args.len() != 2` ガードを追加する
2. 第 1 引数の `some` アンラップ
3. `json_object` の `Record` から key でフィールドを取得する
4. フィールドが `Variant("json_int", Some(VMValue::Int(i)))` → `ok_vm(VMValue::Int(i))` を返す
5. フィールドが `Variant("json_float", Some(VMValue::Float(f)))` → `ok_vm(VMValue::Int(f as i64))` を返す（OData count は Number として届く可能性がある）
6. 存在しない / 型不一致の場合は `err_vm(VMValue::Str(...))` を返す

### Step 2: `fav/src/middle/checker.rs` — 型エントリ追加

`("Json", "get_string")` などが定義されている箇所の近くに追加する:

```rust
| ("Json", "get_array") => Some(Type::Result(
    Box::new(Type::String),
    Box::new(Type::String),
)),
| ("Json", "get_int") => Some(Type::Result(
    Box::new(Type::Int),
    Box::new(Type::String),
)),
```

### Step 3: `runes/sap-odata/parser.fav` — 新規作成

```favnir
-- SAP OData v4 JSON レスポンスパーサー（v100.6.0）

public fn odata_extract_value(json: String) -> Result<String, String> {
    Json.get_array(Json.parse(json), "value")
}

public fn odata_parse_count(json: String) -> Result<Int, String> {
    Json.get_int(Json.parse(json), "@odata.count")
}
```

### Step 4: `CHANGELOG.md` 更新

v100.6.0 エントリを最上部に追加する。

### Step 5: `fav/Cargo.toml` バージョン更新

`version = "100.5.0"` → `version = "100.6.0"`

### Step 6: `fav/src/driver.rs` — テストモジュール追加

```rust
mod v100600_tests {
    // use super::* は不要（外部シンボル未使用）
    #[test]
    fn json_get_array_and_int_dispatch_exists() {
        let vm = include_str!("backend/vm.rs");
        assert!(vm.contains("\"Json.get_array\""), "vm.rs should have Json.get_array dispatch");
        assert!(vm.contains("\"Json.get_int\""), "vm.rs should have Json.get_int dispatch");
    }

    #[test]
    fn odata_parser_fav_exists() {
        assert!(
            std::path::Path::new("../runes/sap-odata/parser.fav").exists(),
            "runes/sap-odata/parser.fav should exist"
        );
    }
}
```

> `../../runes/sap-odata/parser.fav` のパスは `fav/src/driver.rs` から 2 段上がり、
> `favnir/runes/sap-odata/parser.fav` に解決される（cwd = `fav/`）。

### Step 7: バージョン文字列の一括更新

- `contains("version = \"100.5.0\"")` → `contains("version = \"100.6.0\"")` を `replace_all`
- `contains("100.5.0")` (prefix なし) → `contains("100.6.0")` を `replace_all`

### Step 8: ビルド & テスト

`cargo test -j 1 -- --test-threads=1` で 4,293 tests, 0 failures を確認する。
