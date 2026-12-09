# Tasks: v101.7.0 — `Http.post_with_headers` / `Http.patch_with_headers` / `Http.delete_with_headers`

Status: COMPLETE

---

## T0: 着手前確認

- [x] `fav/Cargo.toml` の version が `101.6.0` であることを確認する
- [x] 現在のテスト数が 4,315 であることを確認する（v101.6.0 完了ベースライン）
- [x] `fav/src/driver.rs` に `mod v101600_tests` が存在することを確認する
- [x] `fav/src/backend/vm.rs` に `"Http.post_with_headers"` / `"Http.patch_with_headers"` / `"Http.delete_with_headers"` ディスパッチが存在することを確認する（実装済み確認）
- [x] `fav/src/middle/checker.rs` に 3 プリミティブの型エントリが存在することを確認する（実装済み確認）
- [x] `runes/sap-odata/client.fav` に `odata_create` / `odata_update` / `odata_delete` が存在することを確認する（実装済み確認）

---

## T1: `fav/Cargo.toml` — バージョン更新（最初に実施）

- [x] `version = "101.6.0"` → `version = "101.7.0"` に変更する

---

## T2: `fav/src/driver.rs` — テストモジュール追加

- [x] `mod v101600_tests` の直後に `mod v101700_tests` を追加する
- [x] `checker_rs_registers_http_write_primitives` テストを追加する
  - [x] `include_str!("middle/checker.rs").contains("\"post_with_headers\"")` を確認する
  - [x] `include_str!("middle/checker.rs").contains("\"patch_with_headers\"")` を確認する
  - [x] `include_str!("middle/checker.rs").contains("\"delete_with_headers\"")` を確認する
- [x] `client_fav_write_functions_use_http_primitives` テストを追加する
  - [x] `client.fav` が `Http.post_with_headers` を使用していることを確認する
  - [x] `client.fav` が `Http.patch_with_headers` を使用していることを確認する
  - [x] `client.fav` が `Http.delete_with_headers` を使用していることを確認する
- [x] driver.rs 内の `contains("version = \"101.6.0\"")` を `contains("version = \"101.7.0\"")` に一括更新する
- [x] driver.rs 内の `contains("101.6.0")` を `contains("101.7.0")` に一括更新する（ベアパターン）
- [x] `grep "101\.6" fav/src/driver.rs` で旧バージョン文字列が残っていないことを確認する

---

## T3: `CHANGELOG.md` — v101.7.0 エントリ追加

- [x] 最上部に `## [v101.7.0]` ヘッダーでエントリを追加する
  - [x] `Http.post_with_headers` / `Http.patch_with_headers` / `Http.delete_with_headers` が v100.7.0 で実装済みであること、本バージョンで正式宣言することを記載する
  - [x] `mod v101700_tests` の追加（2 テスト）を記載する
- [x] MILESTONE.md: 本バージョンでは更新しない（v102.0.0 宣言バージョンで実施）
- [x] site/ MDX: 本バージョンでは対象外（v101.8.0「SAP HTTP クライアント完全ガイド」で一括実施）

---

## T4: `versions/current.md` — v101.7.0 に更新

- [x] 「最終更新」行を `2026-09-06 (v101.7.0)` に更新する
- [x] 「最新安定版」を `v101.7.0` に更新する

---

## T5: ビルド & テスト

- [x] `cargo build` が成功することを確認する
- [x] `cargo test -j 8 -- --test-threads=1` で 4,317 tests, 0 failures を確認する

---

## T6: ロードマップ更新

- [x] `versions/roadmap/roadmap-v101.1-v102.0.md` のバージョン一覧表で v101.7.0 行の「状態」を「完了」に更新する

---

## T7: 最終 CI チェック

- [x] `cargo clippy --locked -- -D warnings` が pass することを確認する（CI と同じフラグ）
- [x] `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- [x] `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する
