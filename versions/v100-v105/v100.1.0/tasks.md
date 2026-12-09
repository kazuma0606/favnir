# Tasks: v100.1.0 — `Http.get_with_headers` VM 実装

Status: 未着手

---

## T0: 着手前確認

- [ ] `fav/Cargo.toml` の version が `100.0.0` であることを確認する
- [ ] `fav/src/driver.rs` に `mod v100000_tests` が存在することを確認する
- [ ] `infra/e2e-demo/sap-odata/mock/BusinessPartnerCollection.json` が存在することを確認する

---

## T1: `fav/src/backend/vm.rs` — `Http.get_with_headers` 追加

- [ ] `"Http.get_raw_headers"` ブロックの直後に `"Http.get_with_headers"` ブロックを追加する
- [ ] `args.len() != 2` ガードを追加する
- [ ] `args[0]` から URL を `vm_string` で取得する
- [ ] `args[1]` を `VMValue::List` として受け取り、エラー時は型エラーを返す
- [ ] 各リスト要素を `VMValue::Record` として展開し `_0`/`_1` からキー・値を取得する
- [ ] `ureq::get(&url)` にヘッダーを設定して `.call()` する
- [ ] 成功時: `Ok(ok_vm(VMValue::Str(body)))` を返す
- [ ] HTTP エラー時: `Ok(err_vm(VMValue::Str(...)))` を返す
- [ ] Transport エラー時: `Ok(err_vm(VMValue::Str(...)))` を返す

---

## T2: `fav/Cargo.toml` — バージョン更新

- [ ] `version = "100.0.0"` → `version = "100.1.0"` に変更する

---

## T3: `CHANGELOG.md` — エントリ追加

- [ ] v100.1.0 エントリを CHANGELOG.md 最上部に追加する
  - Added: `vm.rs` に `Http.get_with_headers` ディスパッチを追加
  - Added: `mod v100100_tests`（2 テスト）

---

## T4: `fav/src/driver.rs` — テストモジュール追加

- [ ] `mod v100100_tests` を追加する
- [ ] `http_get_with_headers_dispatch_exists`: `vm.rs` に文字列 `"Http.get_with_headers"` が含まれることを確認するテストを追加する
- [ ] `cargo_toml_version_is_100_1_0`: `Cargo.toml` に `version = "100.1.0"` が含まれることを確認するテストを追加する

---

## T5: ビルド & テスト

- [ ] `cargo build` が成功することを確認する
- [ ] `cargo test -j 8 -- --test-threads=8` で 4,281 tests, 0 failures を確認する

---

## T6: 最終 CI チェック

- [ ] `cargo clippy --locked -- -D warnings` が pass することを確認する（CI と同じフラグ）
- [ ] `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- [ ] `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する
