# Tasks: v103.0.0 — SAP API Exposure 1.0 宣言 ★クリーンアップ

Status: COMPLETE

---

## T0: 着手前確認

- [x] `fav/Cargo.toml` の version が `102.9.0` であることを確認する
- [x] 現在のテスト数が 4,344 であることを確認する（v102.9.0 完了ベースライン）
- [x] `fav/src/driver.rs` に `mod v102900_tests` が存在することを確認する
- [x] `site/content/docs/guides/sap-api-exposure.mdx` が存在することを確認する（v102.8.0 完了の証拠）
- [x] `infra/e2e-demo/sap-odata/api.fav` が存在することを確認する（v102.7.0 完了の証拠）

---

## T1: `fav/Cargo.toml` — バージョン更新

- [x] `version = "102.9.0"` → `version = "103.0.0"` に変更する

---

## T2: `CHANGELOG.md` — v103.0.0 エントリ追加（T3 より先に実施）

> **注意**: `changelog_has_v103_0_0` テスト（T3 で追加）がビルド時に通るよう、CHANGELOG 更新を先に実施する。

- [x] 最上部に `## [v103.0.0]` ヘッダーでエントリを追加する
  - [x] SAP API Exposure 1.0 宣言の内容を記載する
  - [x] `mod v103000_tests`（4 tests）の追加を記載する
  - [x] `cargo clean` クリーンアップ実施を記載する

---

## T3: `fav/src/driver.rs` — テストモジュール追加 + バージョン文字列更新

- [x] `mod v102900_tests` の直前に `mod v103000_tests` を追加する
  - [x] `cargo_toml_version_is_103_0_0` テスト（`version = \"103.0.0\"` を確認）
  - [x] `changelog_has_v103_0_0` テスト（`\"103.0.0\"` を確認）
  - [x] `sap_api_exposure_guide_exists` テスト（`site/content/docs/guides/sap-api-exposure.mdx` が `BusinessPartnerApi` を含む）
  - [x] `sap_e2e_api_fav_exists` テスト（`infra/e2e-demo/sap-odata/api.fav` が `BusinessPartnerApi` を含む）
- [x] driver.rs 内の `102.9.0` を `103.0.0` に一括更新する（`replace_all: true`）
- [x] `grep "102\.9" fav/src/driver.rs` で確認する（`v102900_tests` の `changelog_has_v102_9_0` の 1 件のみ残ること）
- [x] `v102900_tests::changelog_has_v102_9_0` の `102.9.0` チェック行が残っていることを確認する

---

## T4: `MILESTONE.md` — v103.0.0 エントリ追加

- [x] `MILESTONE.md` に v103.0.0（SAP API Exposure 1.0）エントリを追加する
  - [x] 宣言文を記載する
  - [x] 主要機能一覧（`api` 宣言 / `fav serve` / Lambda / OpenAPI / E2E デモ / ガイド）を記載する

---

## T5: ロードマップ — ステータス更新

- [x] `versions/roadmap/roadmap-v102.1-v103.0.md`: v103.0.0 行を「完了 ✅」に更新する
- [x] `versions/roadmap/roadmap-v102.1-v103.0.md`: Sprint ステータスを「完了 ✅」に更新する
- [x] `versions/roadmap/roadmap-v100.1-v105.0.md`: Sprint 3 テーブルの v103.0.0 行を「完了 ✅」に更新する
- [x] `versions/roadmap/roadmap-v100.1-v105.0.md`: Sprint 3 セクションに「✅ 完了」を追加する
- [x] `versions/roadmap/roadmap-v100.1-v105.0.md`: スプリント総括テーブルの Sprint 3 欄テスト数を `4,348` に修正する（spec-reviewer [MED]）
- [x] `versions/roadmap/roadmap-v100.1-v105.0.md`: Sprint 4 テーブルの v103.1.0 行のテスト数を実績ベース（`4348+2=4350`）に修正・カスケード更新する（spec-reviewer [LOW]）

---

## T6: `versions/current.md` — v103.0.0 に更新

- [x] 「最終更新」行を `2026-09-08 (v103.0.0)` に更新する
- [x] 「最新安定版」を `v103.0.0 — SAP API Exposure 1.0 宣言 — 4,348 tests` に更新する
- [x] 「進行中バージョン」を `v103.1.0` に更新する
- [x] マイルストーン進捗テーブルに `v103.0 — SAP API Exposure 1.0` を「完了」として追加する

---

## T7: ビルド & テスト（クリーンアップ前）

- [x] `cargo build` が成功することを確認する
- [x] `cargo test -p fav -- --test-threads=1` で **4,348 tests, 0 failures** を確認する

---

## T8: `cargo clean` クリーンアップ

- [x] `cargo clean` を実施する（35.8GiB 削除）

---

## T9: ビルド & テスト（クリーンアップ後）

- [x] `cargo build` が成功することを確認する（`cargo clean` 後の再ビルド）
- [x] `cargo test -p fav -- --test-threads=1` で **4,348 tests, 0 failures** を再確認する

---

## T10: 最終 CI チェック

- [x] `cargo clippy --locked -- -D warnings` が pass することを確認する（CI と同じフラグ）
- [x] `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- [x] `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する
