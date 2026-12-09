# Tasks: v100.8.0 — SAP OData エラーレスポンスパース

Status: COMPLETE

---

## T0: 着手前確認

- [x] `fav/Cargo.toml` の version が `100.7.0` であることを確認する
- [x] `fav/src/driver.rs` に `mod v100700_tests` が存在することを確認する
- [x] `fav/src/backend/vm.rs` に `"Json.get_object"` が含まれないことを確認する（未実装を確認）
- [x] `runes/sap-odata/parser.fav` に `parse_sap_error` が含まれないことを確認する
- [x] `runes/sap-odata/types.fav` に `SapApiError` が含まれないことを確認する

---

## T1: `fav/src/backend/vm.rs` — `Json.get_object` / `Json.get_string_req` 追加

- [x] `Json.get_int` ブロックの直後に `Json.get_object` を追加する
  - [x] `args.len() != 2` ガードを追加する
  - [x] 第 1 引数を `Variant("some", ...)` でアンラップする（`none` なら `err_vm` を返す）
  - [x] `json_object` の Record から key でフィールドを取得する
  - [x] フィールドが `json_object` なら `vm_json_to_serde` + `serde_json::to_string` で JSON 文字列化して `ok_vm(VMValue::Str(s))` を返す
  - [x] フィールドなし / オブジェクトでない場合: `err_vm(VMValue::Str(...))` を返す
- [x] `Json.get_object` の直後に `Json.get_string_req` を追加する
  - [x] `args.len() != 2` ガードを追加する
  - [x] 第 1 引数を `Variant("some", ...)` でアンラップする
  - [x] `json_string` フィールドを取得して `ok_vm(VMValue::Str(s))` を返す
  - [x] フィールドなし / 文字列でない場合: `err_vm(VMValue::Str(...))` を返す

---

## T2: `fav/src/middle/checker.rs` — 型エントリ追加

- [x] `("Json", "get_int")` の後に `("Json", "get_object")` → `Some(Type::Result(String, String))` を追加する
- [x] `("Json", "get_object")` の後に `("Json", "get_string_req")` → `Some(Type::Result(String, String))` を追加する

---

## T3: `runes/sap-odata/types.fav` — `SapApiError` 型追加

- [x] ファイル末尾に `public type SapApiError = { code: String, message: String }` を追加する

---

## T4: `runes/sap-odata/parser.fav` — `parse_sap_error` 追記

- [x] 既存関数の後に `public fn parse_sap_error` を追加する
  - [x] `Json.get_object(Json.parse(json), "error")` で error オブジェクト JSON を取得する
  - [x] `Json.get_string_req(Json.parse(error_json), "code")` で code を取得する
  - [x] `Json.get_object(Json.parse(error_json), "message")` で message オブジェクト JSON を取得する
  - [x] `Json.get_string_req(Json.parse(msg_json), "value")` で message 文字列を取得する
  - [x] `Result.ok(SapApiError { code: code, message: message })` を返す

---

## T5: `CHANGELOG.md` — エントリ追加

- [x] v100.8.0 エントリを CHANGELOG.md 最上部に追加する

---

## T6: `fav/Cargo.toml` — バージョン更新

- [x] `version = "100.7.0"` → `version = "100.8.0"` に変更する

---

## T7: `fav/src/driver.rs` — テストモジュール追加

- [x] `mod v100800_tests` を追加する（`// use super::* は不要（外部シンボル未使用）` コメント含む）
- [x] `json_get_object_and_string_req_dispatch_exists`: vm.rs に両プリミティブが含まれることを確認するテストを追加する
- [x] `odata_parser_fav_has_parse_sap_error`: `parser.fav` に `parse_sap_error` が含まれることを確認するテストを追加する
- [x] `contains("version = \"100.7.0\"")` を `contains("version = \"100.8.0\"")` に一括更新する（`replace_all`）
- [x] `contains("100.7.0")` (prefix なし) を `contains("100.8.0")` に一括更新する

---

## T8: ビルド & テスト

- [x] `cargo build` が成功することを確認する
- [x] `cargo test -j 8 -- --test-threads=1` で 4,297 tests, 0 failures を確認する

---

## T9: 最終 CI チェック

- [ ] `cargo clippy --locked -- -D warnings` が pass することを確認する（CI と同じフラグ）
- [ ] `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- [ ] `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する
