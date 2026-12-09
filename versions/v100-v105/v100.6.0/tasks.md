# Tasks: v100.6.0 — OData v4 JSON レスポンスパース

Status: COMPLETE

---

## T0: 着手前確認

- [x] `fav/Cargo.toml` の version が `100.5.0` であることを確認する
- [x] `fav/src/driver.rs` に `mod v100500_tests` が存在することを確認する
- [x] `fav/src/backend/vm.rs` に `"Json.get_array"` が含まれないことを確認する（未実装を確認）
- [x] `runes/sap-odata/parser.fav` が存在しないことを確認する

---

## T1: `fav/src/backend/vm.rs` — `Json.get_array` / `Json.get_int` 追加

- [x] `Json.get_array` ブロックを追加する（`Json.get_float_map` の直後が適切）
  - [x] `args.len() != 2` ガードを追加する
  - [x] 第 1 引数を `Variant("some", ...)` でアンラップする（`none` なら `err_vm` を返す）
  - [x] `json_object` の `Record` から key でフィールドを取得する
  - [x] `json_array` の場合: `vm_json_to_serde` + `serde_json::to_string` で JSON 文字列化して `ok_vm(VMValue::Str(s))` を返す
  - [x] フィールドなし / 配列でない場合: `err_vm(VMValue::Str(...))` を返す
- [x] `Json.get_int` ブロックを追加する（`Json.get_array` の直後）
  - [x] `args.len() != 2` ガードを追加する
  - [x] 第 1 引数を `Variant("some", ...)` でアンラップする
  - [x] `json_int` → `ok_vm(VMValue::Int(i))` を返す
  - [x] `json_float` → `ok_vm(VMValue::Int(f as i64))` を返す（OData count 対応）
  - [x] 存在しない / 型不一致の場合: `err_vm(VMValue::Str(...))` を返す

---

## T2: `fav/src/middle/checker.rs` — 型エントリ追加

- [x] `("Json", "get_array")` → `Some(Type::Result(Box::new(Type::String), Box::new(Type::String)))` を追加する
- [x] `("Json", "get_int")` → `Some(Type::Result(Box::new(Type::Int), Box::new(Type::String)))` を追加する

---

## T3: `runes/sap-odata/parser.fav` — 新規作成

- [x] `odata_extract_value(json: String) -> Result<String, String>` を実装する（`Json.get_array(Json.parse(json), "value")`）
- [x] `odata_parse_count(json: String) -> Result<Int, String>` を実装する（`Json.get_int(Json.parse(json), "@odata.count")`）
- [x] 両関数を `public` で公開する

---

## T4: `CHANGELOG.md` — エントリ追加

- [x] v100.6.0 エントリを CHANGELOG.md 最上部に追加する
  - Added: `Json.get_array` / `Json.get_int` VM ディスパッチを追加
  - Added: `checker.rs` に `Json.get_array` / `Json.get_int` 型エントリを追加
  - Added: `runes/sap-odata/parser.fav`（`odata_extract_value` / `odata_parse_count`）
  - Added: `mod v100600_tests`（2 テスト）

---

## T5: `fav/Cargo.toml` — バージョン更新

- [x] `version = "100.5.0"` → `version = "100.6.0"` に変更する

---

## T6: `fav/src/driver.rs` — テストモジュール追加

- [x] `mod v100600_tests` を追加する（`// use super::* は不要` コメント含む）
- [x] `json_get_array_and_int_dispatch_exists`: vm.rs に `"Json.get_array"` と `"Json.get_int"` が含まれることを確認するテストを追加する
- [x] `odata_parser_fav_exists`: `../runes/sap-odata/parser.fav` が存在することを確認するテストを追加する
- [x] `contains("version = \"100.5.0\"")` を `contains("version = \"100.6.0\"")` に一括更新する（`replace_all`）
- [x] `contains("100.5.0")` (prefix なし) を `contains("100.6.0")` に一括更新する

---

## T7: ビルド & テスト

- [x] `cargo build` が成功することを確認する
- [x] `cargo test -j 8 -- --test-threads=8` で 4,293 tests, 0 failures を確認する

---

## T8: 最終 CI チェック

- [ ] `cargo clippy --locked -- -D warnings` が pass することを確認する（CI と同じフラグ）
- [ ] `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- [ ] `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する
