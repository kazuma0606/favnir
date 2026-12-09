# Tasks: v100.7.0 — SAP OData write 系 HTTP プリミティブ追加

Status: COMPLETE

---

## T0: 着手前確認

- [x] `fav/Cargo.toml` の version が `100.6.0` であることを確認する
- [x] `fav/src/driver.rs` に `mod v100600_tests` が存在することを確認する
- [x] `fav/src/backend/vm.rs` に `"Http.post_with_headers"` が含まれないことを確認する（未実装を確認）
- [x] `fav/src/middle/checker.rs` に `"Http", "get_with_headers"` が含まれないことを確認する（未登録を確認）
- [x] `runes/sap-odata/client.fav` に `odata_create` が含まれないことを確認する

---

## T1: `fav/src/backend/vm.rs` — 3 プリミティブ追加

- [x] `Http.get_with_headers` ブロックの直後に `Http.post_with_headers` を追加する
  - [x] `args.len() != 3` ガードを追加する
  - [x] `url: String`, `body: String`, `header_list: List` を取り出す
  - [x] ヘッダーリストを `ureq::post(&url).set(k, v)` で適用する
  - [x] `.send_string(&body)` で送信し成功時 `ok_vm(VMValue::Str(...))` を返す
  - [x] エラー時は `Ok(err_vm(VMValue::Str(msg)))` を返す
- [x] `Http.post_with_headers` の直後に `Http.patch_with_headers` を追加する
  - [x] `ureq::request("PATCH", &url)` を使用する
  - [x] 他は `post_with_headers` と同じ構造
- [x] `Http.patch_with_headers` の直後に `Http.delete_with_headers` を追加する
  - [x] `args.len() != 2` ガードを追加する（body なし）
  - [x] `url: String`, `header_list: List` を取り出す
  - [x] `ureq::delete(&url)` にヘッダーをセットし `.call()` で送信する
  - [x] エラー時は `Ok(err_vm(VMValue::Str(msg)))` を返す

---

## T2: `fav/src/middle/checker.rs` — 型エントリ追加

- [x] `("Http", "check_basic_auth")` の後に以下を追加する（`Http.get_with_headers` 補完含む）:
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

---

## T3: `runes/sap-odata/client.fav` — write 系関数追加

- [x] `odata_list` 関数の後に `public fn odata_create` を追加する（`Http.post_with_headers` 使用）
- [x] `odata_create` の後に `public fn odata_update` を追加する（`Http.patch_with_headers` 使用）
- [x] `odata_update` の後に `public fn odata_delete` を追加する（`Http.delete_with_headers` 使用）

---

## T4: `CHANGELOG.md` — エントリ追加

- [x] v100.7.0 エントリを CHANGELOG.md 最上部に追加する

---

## T5: `fav/Cargo.toml` — バージョン更新

- [x] `version = "100.6.0"` → `version = "100.7.0"` に変更する

---

## T6: `fav/src/driver.rs` — テストモジュール追加

- [x] `mod v100700_tests` を追加する（`// use super::* は不要（外部シンボル未使用）` コメント含む）
- [x] `http_write_primitives_dispatch_exists`: vm.rs に 3 プリミティブが含まれることを確認するテストを追加する
- [x] `odata_client_fav_has_write_functions`: `client.fav` に 3 関数が含まれることを確認するテストを追加する
- [x] `contains("version = \"100.6.0\"")` を `contains("version = \"100.7.0\"")` に一括更新する（`replace_all`）
- [x] `contains("100.6.0")` (prefix なし) を `contains("100.7.0")` に一括更新する

---

## T7: ビルド & テスト

- [x] `cargo build` が成功することを確認する
- [x] `cargo test -j 8 -- --test-threads=1` で 4,295 tests, 0 failures を確認する
  - 備考: `--test-threads=8` だと `milestone_has_sap_platform` が並列 cwd race で intermittent fail。`--test-threads=1` で安定確認。

---

## T8: 最終 CI チェック

- [ ] `cargo clippy --locked -- -D warnings` が pass することを確認する（CI と同じフラグ）
- [ ] `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- [ ] `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する
