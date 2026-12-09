# Tasks: v104.0.0 — SAP Data Products 1.0 宣言 ★クリーンアップ

Status: COMPLETE

---

## T0: 着手前確認

- [x] `fav/Cargo.toml` の version が `103.9.0` であることを確認する
- [x] 現在のテスト数が 4,366 であることを確認する（v103.9.0 完了ベースライン）
- [x] `fav/src/driver.rs` に `mod v103900_tests` が存在することを確認する
- [x] `site/content/docs/guides/sap-data-products.mdx` が存在することを確認する（v103.8.0 完了済み）
- [x] `infra/e2e-demo/sap-odata/products/products.fav` が存在することを確認する（v103.7.0 完了済み）

---

## T1: `fav/Cargo.toml` — バージョン更新

- [x] `version = "103.9.0"` → `version = "104.0.0"` に変更する

---

## T2: `CHANGELOG.md` — v104.0.0 エントリ追加（T3 より先に実施）

> **注意**: `changelog_has_v104_0_0` テスト（T3 で追加）がビルド時に通るよう、CHANGELOG 更新を先に実施する。

- [x] 最上部に `## [v104.0.0]` ヘッダーでエントリを追加する
  - [x] SAP Data Products 1.0 宣言を記載する
  - [x] `mod v104000_tests`（4 tests: `cargo_toml` / `changelog` / `sap_data_products_guide_exists` / `sap_products_dir_exists`）追加を記載する

---

## T3: `fav/src/driver.rs` — テストモジュール追加 + バージョン文字列更新

- [x] `mod v103900_tests` の直前に `mod v104000_tests` を追加する（**4 テスト**）
  - [x] `cargo_toml_version_is_104_0_0` テスト（`version = "104.0.0"` を確認）
  - [x] `changelog_has_v104_0_0` テスト（`"104.0.0"` を確認）
  - [x] `sap_data_products_guide_exists` テスト（`include_str!("../../site/content/docs/guides/sap-data-products.mdx")` で確認）
  - [x] `sap_products_dir_exists` テスト（`include_str!("../../infra/e2e-demo/sap-odata/products/products.fav")` で確認）
- [x] driver.rs 内の `103.9.0` を `104.0.0` に一括更新する（`replace_all: true`）
- [x] `v103900_tests::changelog_has_v103_9_0` の `103.9.0` チェック行を復元する（`s.contains("103.9.0")`）
- [x] `v103900_tests::cargo_toml_version_is_103_9_0` のエラーメッセージを `"Cargo.toml must be 103.9.0"` に修正する

---

## T4: `MILESTONE.md` — v104.0.0 エントリ追加

- [x] `MILESTONE.md` の先頭（既存エントリの上）に v104.0.0 エントリを追加する
  - [x] 宣言文を記載する（「SAP データが、製品になった。...」）
  - [x] テスト数 `4,370 tests, 0 failures` を記載する
  - [x] 達成内容（v103.1.0〜v103.9.0 の 8 項目）を記載する

---

## T5: ロードマップ — ステータス更新

- [x] `versions/roadmap/roadmap-v100.1-v105.0.md`: v104.0.0 行を「完了 ✅」に更新する
- [x] `versions/roadmap/roadmap-v103.1-v104.0.md`: v104.0.0 を「完了 ✅」に更新する
- [x] `versions/roadmap/roadmap-v103.1-v104.0.md`: スプリント終了チェックリストの全項目を `[x]` に更新する

---

## T6: `versions/current.md` — v104.0.0 に更新

- [x] 「最終更新」行を `2026-09-09 (v104.0.0)` に更新する
- [x] 「最新安定版」を `v104.0.0 — SAP Data Products 1.0 — 4,370 tests` に更新する
- [x] 「進行中バージョン」を `v104.1.0` に更新する
- [x] マイルストーン進捗テーブルに `v104.0 — SAP Data Products 1.0 | 完了 | ...` を追加する

---

## T7: ビルド & テスト（クリーンビルド前）

- [x] `cargo build` が成功することを確認する
- [x] `cargo test -- --test-threads=1` で **4,370 tests, 0 failures** を確認する

---

## T8: cargo clean + クリーンビルド & テスト ★クリーンアップ

- [x] `cargo clean` を実施する
- [x] `cargo build` で `./target/debug/fav` を再生成する
- [x] `cargo test -- --test-threads=1` で **4,370 tests, 0 failures** を再確認する（cargo clean 後）

---

## T9: 最終 CI チェック

- [x] `cargo clippy --locked -- -D warnings` が pass することを確認する（CI と同じフラグ）
- [x] `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- [x] `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する
