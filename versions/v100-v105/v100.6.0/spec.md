# Spec: v100.6.0 — OData v4 JSON レスポンスパース

## Background

SAP OData v4 のレスポンスは以下の形式で返る:

```json
{
  "@odata.context": "$metadata#BusinessPartnerCollection",
  "@odata.count": 10,
  "value": [{ ... }, { ... }, ...]
}
```

現状 `Http.get_with_headers` は生 JSON 文字列を返すだけで、`value` 配列の抽出も
`@odata.count` の取得もできない。パースヘルパーを追加する。

## Goals

1. `fav/src/backend/vm.rs` に `Json.get_array` / `Json.get_int` を追加する
2. `fav/src/middle/checker.rs` に型エントリを追加する
3. `runes/sap-odata/parser.fav` を新規作成する（`odata_extract_value` / `odata_parse_count`）
4. driver.rs に確認テスト 2 件を追加する

## 新規 VM プリミティブ

### `Json.get_array(json: Json, key: String) -> Result<String, String>`

checker 上の型は `Json → String → Result<String, String>`。

VM 実行時の注意: `Json.parse(s)` は VM レベルで `Variant("some", json_value)` または
`Variant("none", _)` を返す（既存の checker/VM 型の乖離）。そのため vm.rs 実装では
第1引数として `Variant("some", ...)` を受け取り unwrap する。`none` の場合は `err_vm` を返す。

`json_object` 内の配列フィールドを `vm_json_to_serde` + `serde_json::to_string` で
JSON 文字列として再シリアライズして返す（`List<Json>` ではなく `String` を返す理由:
次ステージへの文字列受け渡しが目的であり、OData の `value` 配列をそのまま次の
パイプラインステージに渡せるようにするため）。

### `Json.get_int(json: Json, key: String) -> Result<Int, String>`

checker 上の型は `Json → String → Result<Int, String>`。

VM 実行時は `Json.get_array` と同様に `Variant("some", ...)` を unwrap する。
`json_float` も `i64` に切り捨てて受け入れる（OData の `@odata.count` は
JSON Number として届くため）。

## 新規 Rune ファイル

**`runes/sap-odata/parser.fav`**（新規）:

```favnir
-- SAP OData v4 JSON レスポンスパーサー（v100.6.0）
-- OData v4 レスポンスから value 配列・count フィールドを抽出するヘルパー

-- OData v4 の "value" 配列を JSON 文字列として抽出する
-- レスポンス例: { "@odata.context": "...", "value": [...] }
public fn odata_extract_value(json: String) -> Result<String, String> {
    Json.get_array(Json.parse(json), "value")
}

-- OData v4 の "@odata.count" フィールドを取得する
-- $count=true を指定した場合に含まれる総件数
public fn odata_parse_count(json: String) -> Result<Int, String> {
    Json.get_int(Json.parse(json), "@odata.count")
}
```

## checker.rs 型エントリ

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

## テスト

| テスト名 | 内容 |
|---|---|
| `json_get_array_and_int_dispatch_exists` | vm.rs に `"Json.get_array"` と `"Json.get_int"` が含まれることを確認 |
| `odata_parser_fav_exists` | `runes/sap-odata/parser.fav` が存在することを確認 |

期待テスト数: 4,291 + 2 = **4,293**

## Files to modify

| ファイル | 変更内容 |
|---|---|
| `fav/src/backend/vm.rs` | `Json.get_array` / `Json.get_int` ディスパッチを追加 |
| `fav/src/middle/checker.rs` | `("Json", "get_array")` / `("Json", "get_int")` 型エントリを追加 |
| `runes/sap-odata/parser.fav` | 新規作成（`odata_extract_value` / `odata_parse_count`） |
| `fav/src/driver.rs` | `mod v100600_tests` 追加（2 テスト） |
| `fav/Cargo.toml` | version `100.5.0` → `100.6.0` |
| `CHANGELOG.md` | v100.6.0 エントリ追加 |

> ロードマップの「修正ファイル」に vm.rs / checker.rs の記載はないが、
> `Json.get_array` / `Json.get_int` が未実装のため本バージョンで追加する。

## Success Criteria

- `fav build` が成功する
- `json_get_array_and_int_dispatch_exists` pass: vm.rs に両プリミティブが存在する
- `odata_parser_fav_exists` pass: parser.fav が `../runes/sap-odata/` に存在する
- `cargo test -j 1 -- --test-threads=1` で 4,293 tests, 0 failures
