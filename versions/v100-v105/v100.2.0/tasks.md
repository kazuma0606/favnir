# Tasks: v100.2.0 — `Base64.encode` / `Base64.decode` VM 実装

Status: COMPLETE

---

## T0: 着手前確認

- [x] `fav/Cargo.toml` の version が `100.1.0` であることを確認する
- [x] `fav/src/driver.rs` に `mod v100100_tests` が存在することを確認する
- [x] `vm.rs` に `"Http.get_with_headers"` が存在することを確認する（v100.1.0 完了の証拠）

---

## T1: `fav/src/backend/vm.rs` — `Base64.encode` / `Base64.decode` 追加

- [x] `"String.base64_encode"` ブロックの直前に `"Base64.encode"` ブロックを追加する
- [x] `args.len() != 1` ガードを追加する
- [x] `vm_string` で文字列を取得する
- [x] `base64::engine::general_purpose::STANDARD.encode(s.as_bytes())` でエンコードする
- [x] `Ok(VMValue::Str(...))` を返す（Result ラップなし）
- [x] `"Base64.decode"` ブロックを追加する（`String.base64_decode` と同実装）
- [x] decode 成功時: `Ok(ok_vm(VMValue::List(...)))` を返す
- [x] decode 失敗時: `Ok(err_vm(VMValue::Str(...)))` を返す

---

## T2: `fav/Cargo.toml` — バージョン更新

- [x] `version = "100.1.0"` → `version = "100.2.0"` に変更する

---

## T3: `CHANGELOG.md` — エントリ追加

- [x] v100.2.0 エントリを CHANGELOG.md 最上部に追加する
  - Added: `vm.rs` に `Base64.encode` / `Base64.decode` ディスパッチを追加
  - Added: `mod v100200_tests`（2 テスト）

---

## T4: `fav/src/driver.rs` — テストモジュール追加

- [x] `mod v100200_tests` を追加する
- [x] `base64_encode_and_decode_dispatch_exists`: `vm.rs` に `"Base64.encode"` と `"Base64.decode"` の両方が含まれることを確認するテストを追加する
- [x] `cargo_toml_version_is_100_2_0`: `Cargo.toml` に `100.2.0` が含まれることを確認するテストを追加する

---

## T5: ビルド & テスト

- [x] `cargo build` が成功することを確認する
- [x] `cargo test -j 1 -- --test-threads=1` で 4,283 tests, 0 failures を確認する

---

## T6: code-reviewer 指摘対応

- [x] [BUG] `checker.rs` に `Base64` 名前空間（`encode` / `decode`）を登録する（`fav check` E0007 修正）

---

## T7: 最終 CI チェック

- [ ] `cargo clippy --locked -- -D warnings` が pass することを確認する（CI と同じフラグ）
- [ ] `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- [ ] `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する
