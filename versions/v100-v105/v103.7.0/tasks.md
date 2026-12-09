# Tasks: v103.7.0 — E2E デモ（SAP Data Products）

Status: COMPLETE

---

## T0: 着手前確認

- [x] `fav/Cargo.toml` の version が `103.6.0` であることを確認する
- [x] 現在のテスト数が 4,360 であることを確認する（v103.6.0 完了ベースライン）
- [x] `fav/src/driver.rs` に `mod v103600_tests` が存在することを確認する
- [x] `fav/src/driver.rs` に `cmd_catalog_export` 関数が存在することを確認する（v103.6.0 完了済み）
- [x] `infra/e2e-demo/sap-odata/` ディレクトリが存在することを確認する

---

## T1: `fav/Cargo.toml` — バージョン更新

- [x] `version = "103.6.0"` → `version = "103.7.0"` に変更する

---

## T2: `CHANGELOG.md` — v103.7.0 エントリ追加（T4 より先に実施）

> **注意**: `changelog_has_v103_7_0` テスト（T4 で追加）がビルド時に通るよう、CHANGELOG 更新を先に実施する。

- [x] 最上部に `## [v103.7.0]` ヘッダーでエントリを追加する
  - [x] `infra/e2e-demo/sap-odata/products/products.fav` 作成を記載する
  - [x] `infra/e2e-demo/sap-odata/products/README.md` 作成を記載する
  - [x] `mod v103700_tests`（2 tests）追加を記載する

---

## T3: E2E デモファイル作成

- [x] `infra/e2e-demo/sap-odata/products/products.fav` を作成する
  - [x] `type BusinessPartner` レコード型定義（5 フィールド: partner_id, company_name, country, email?, category）
  - [x] `data_product BusinessPartnerProduct` 宣言（owner, version, description, sla, schema）
  - [x] `type SalesOrder` レコード型定義（5 フィールド: order_id, partner_id, amount, currency, status）
  - [x] `data_product SalesOrderProduct` 宣言（owner, version, description, sla, schema）
- [x] `infra/e2e-demo/sap-odata/products/README.md` を作成する
  - [x] デモ概要（SAP Data Products E2E デモ）を記載する
  - [x] `fav catalog list` コマンド例と期待出力を記載する
  - [x] `fav mesh validate` コマンド例と期待出力を記載する
  - [x] `fav mesh check-sla` コマンド例と期待出力を記載する
  - [x] `fav catalog export --out catalog.json` コマンド例と期待出力を記載する

---

## T4: `fav/src/driver.rs` — テストモジュール追加 + バージョン文字列更新

- [x] `mod v103600_tests` の直前に `mod v103700_tests` を追加する
  - [x] `cargo_toml_version_is_103_7_0` テスト（`version = "103.7.0"` を確認）
  - [x] `changelog_has_v103_7_0` テスト（`"103.7.0"` を確認）
- [x] driver.rs 内の `103.6.0` を `103.7.0` に一括更新する（`replace_all: true`）
- [x] `v103600_tests::changelog_has_v103_6_0` の `103.6.0` チェック行を復元する
- [x] `v103600_tests::cargo_toml_version_is_103_6_0` のエラーメッセージを `"Cargo.toml must be 103.6.0"` に修正する

---

## T5: ロードマップ — ステータス更新

- [x] `versions/roadmap/roadmap-v100.1-v105.0.md`: v103.7.0 行を「完了 ✅」に更新する
- [x] `versions/roadmap/roadmap-v103.1-v104.0.md`: v103.7.0 を「完了 ✅」に更新する
- [x] `versions/roadmap/roadmap-v103.1-v104.0.md`: v103.7.0 詳細セクションの「新規作成」ファイルリストを
      ディレクトリ入力（個別ファイル）から単一ファイル入力（`products.fav`）に修正する
      （`business_partner_product.fav` / `sales_order_product.fav` → `products/products.fav`）

---

## T6: `versions/current.md` — v103.7.0 に更新

- [x] 「最終更新」行を `2026-09-09 (v103.7.0)` に更新する
- [x] 「最新安定版」を `v103.7.0 — SAP E2E デモ — 4,362 tests` に更新する
- [x] 「進行中バージョン」を `v103.8.0` に更新する

---

## T7: ビルド & テスト

- [x] `cargo build` が成功することを確認する
- [x] `cargo test -- --test-threads=1` で **4,362 tests, 0 failures** を確認する

---

## T8: 最終 CI チェック

- [x] `cargo clippy --locked -- -D warnings` が pass することを確認する（CI と同じフラグ）
- [x] `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- [x] `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する
