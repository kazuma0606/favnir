# Tasks: v103.8.0 — サイトドキュメント（Data Products ガイド）

Status: COMPLETE

---

## T0: 着手前確認

- [x] `fav/Cargo.toml` の version が `103.7.0` であることを確認する
- [x] 現在のテスト数が 4,362 であることを確認する（v103.7.0 完了ベースライン）
- [x] `fav/src/driver.rs` に `mod v103700_tests` が存在することを確認する
- [x] `infra/e2e-demo/sap-odata/products/products.fav` が存在することを確認する（v103.7.0 完了済み）
- [x] `site/content/docs/guides/` ディレクトリが存在することを確認する

---

## T1: `fav/Cargo.toml` — バージョン更新

- [x] `version = "103.7.0"` → `version = "103.8.0"` に変更する

---

## T2: `CHANGELOG.md` — v103.8.0 エントリ追加（T4 より先に実施）

> **注意**: `changelog_has_v103_8_0` テスト（T4 で追加）がビルド時に通るよう、CHANGELOG 更新を先に実施する。

- [x] 最上部に `## [v103.8.0]` ヘッダーでエントリを追加する
  - [x] `site/content/docs/guides/sap-data-products.mdx` 作成を記載する
  - [x] `mod v103800_tests`（2 tests）追加を記載する

---

## T3: `site/content/docs/guides/sap-data-products.mdx` 作成

- [x] frontmatter を設定する（title / order: 14 / category / description）
- [x] 全体像テーブルを追加する（`data_product` → catalog list → mesh validate → mesh check-sla → catalog diff → catalog export）
- [x] `data_product` 宣言構文セクションを追加する（BusinessPartner 例）
- [x] `fav catalog list <file>` セクションを追加する（コマンド例 + 期待出力）
- [x] `fav mesh validate <file>` セクションを追加する（コマンド例 + 期待出力）
- [x] `fav mesh check-sla <file>` セクションを追加する（コマンド例 + 期待出力）
- [x] `fav catalog diff` セクションを追加する（コマンド例 + 差分出力）
- [x] `fav catalog export` セクションを追加する（コマンド例 + JSON 出力）
- [x] E2E デモ手順セクションを追加する（Step 1〜4 の通し手順）

---

## T4: `fav/src/driver.rs` — テストモジュール追加 + バージョン文字列更新

- [x] `mod v103700_tests` の直前に `mod v103800_tests` を追加する
  - [x] `cargo_toml_version_is_103_8_0` テスト（`version = "103.8.0"` を確認）
  - [x] `changelog_has_v103_8_0` テスト（`"103.8.0"` を確認）
- [x] driver.rs 内の `103.7.0` を `103.8.0` に一括更新する（`replace_all: true`）
- [x] `v103700_tests::changelog_has_v103_7_0` の `103.7.0` チェック行を復元する（`s.contains("103.7.0")`）
- [x] `v103700_tests::cargo_toml_version_is_103_7_0` のエラーメッセージを `"Cargo.toml must be 103.7.0"` に修正する

---

## T5: ロードマップ — ステータス更新

- [x] `versions/roadmap/roadmap-v100.1-v105.0.md`: v103.8.0 行を「完了 ✅」に更新する
- [x] `versions/roadmap/roadmap-v103.1-v104.0.md`: v103.8.0 を「完了 ✅」に更新する

---

## T6: `versions/current.md` — v103.8.0 に更新

- [x] 「最終更新」行を `2026-09-09 (v103.8.0)` に更新する
- [x] 「最新安定版」を `v103.8.0 — SAP Data Products ガイド — 4,364 tests` に更新する
- [x] 「進行中バージョン」を `v103.9.0` に更新する

---

## T7: ビルド & テスト

- [x] `cargo build` が成功することを確認する
- [x] `cargo test -- --test-threads=1` で **4,364 tests, 0 failures** を確認する

---

## T8: 最終 CI チェック

- [x] `cargo clippy --locked -- -D warnings` が pass することを確認する（CI と同じフラグ）
- [x] `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- [x] `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する
