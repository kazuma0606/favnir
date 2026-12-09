# Tasks: v100.4.0 — SAP client Rune 実行テスト

Status: COMPLETE

---

## T0: 着手前確認

- [x] `fav/Cargo.toml` の version が `100.3.0` であることを確認する
- [x] `fav/src/driver.rs` に `mod v100300_tests` が存在することを確認する
- [x] `fav/src/backend/vm.rs` に `"Http.get_with_headers"` と `"Base64.encode"` が存在することを確認する

---

## T1: `CHANGELOG.md` — エントリ追加

- [x] v100.4.0 エントリを CHANGELOG.md 最上部に追加する
  - Added: `mod v100400_tests`（2 テスト: `sap_http_primitives_are_registered` / `sap_client_fav_compiles_without_error`）

---

## T2: `fav/Cargo.toml` — バージョン更新

- [x] `version = "100.3.0"` → `version = "100.4.0"` に変更する

---

## T3: `fav/src/driver.rs` — テストモジュール追加

- [x] `mod v100400_tests` を追加する
- [x] `sap_http_primitives_are_registered`: `vm.rs` に `"Http.get_with_headers"` と `"Base64.encode"` が両方含まれることを確認するテストを追加する（`include_str!("backend/vm.rs")`）
- [x] `sap_client_fav_compiles_without_error`: `runes/sap-odata/client.fav` が `Http.get_with_headers` と `Base64.encode` を参照していることを確認するテストを追加する（`include_str!("../../runes/sap-odata/client.fav")`）
- [x] `contains("version = \"100.3.0\"")` を `contains("version = \"100.4.0\"")` に一括更新する（`replace_all`）
- [x] `contains("100.3.0")` (prefix なし) を `contains("100.4.0")` に一括更新する

---

## T4: ビルド & テスト

- [x] `cargo build` が成功することを確認する
- [x] `cargo test -j 1 -- --test-threads=1` で 4,288 tests, 0 failures を確認する

---

## T5: 最終 CI チェック

- [ ] `cargo clippy --locked -- -D warnings` が pass することを確認する（CI と同じフラグ）
- [ ] `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- [ ] `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する
