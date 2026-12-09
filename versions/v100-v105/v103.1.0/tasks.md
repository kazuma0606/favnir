# Tasks: v103.1.0 — `data_product` キーワード定義

Status: COMPLETE

---

## T0: 着手前確認

- [x] `fav/Cargo.toml` の version が `103.0.0` であることを確認する
- [x] 現在のテスト数が 4,348 であることを確認する（v103.0.0 完了ベースライン）
- [x] `fav/src/driver.rs` に `mod v103000_tests` が存在することを確認する

---

## T1: `fav/Cargo.toml` — バージョン更新

- [x] `version = "103.0.0"` → `version = "103.1.0"` に変更する

---

## T2: `CHANGELOG.md` — v103.1.0 エントリ追加（T6 より先に実施）

> **注意**: `changelog_has_v103_1_0` テスト（T6 で追加）がビルド時に通るよう、CHANGELOG 更新を先に実施する。

- [x] 最上部に `## [v103.1.0]` ヘッダーでエントリを追加する
  - [x] `TkDataProduct` トークン追加を記載する
  - [x] `parse_data_product_decl` 追加を記載する
  - [x] `DataProductDecl` ノード追加を記載する
  - [x] `mod v103100_tests`（2 tests）の追加を記載する

---

## T3: `fav/src/ast.rs` — `DataProductDecl` ノード追加

- [x] `DataProductDecl` 構造体を追加する（`name` / `owner` / `sla` / `schema` フィールド）
- [x] `TopLevelDecl` enum に `DataProduct(DataProductDecl)` バリアントを追加する

---

## T4: `fav/src/frontend/lexer.rs` — `TkDataProduct` トークン追加

- [x] `TkDataProduct` トークンを enum に追加する
- [x] キーワードマッチに `"data_product" => TkDataProduct` を追加する

---

## T5: `fav/src/frontend/parser.rs` — `parse_data_product_decl` 追加

- [x] `parse_data_product_decl` 関数を実装する（`owner` / `sla` / `schema` フィールドパース）
- [x] `parse_top_level` に `TkDataProduct` ケースを追加する

---

## T6: `fav/src/driver.rs` — テストモジュール追加 + バージョン文字列更新

- [x] `mod v103000_tests` の直前に `mod v103100_tests` を追加する
  - [x] `cargo_toml_version_is_103_1_0` テスト（`version = "103.1.0"` を確認）
  - [x] `changelog_has_v103_1_0` テスト（`"103.1.0"` を確認）
- [x] driver.rs 内の `103.0.0` を `103.1.0` に一括更新する（`replace_all: true`）
- [x] `v103000_tests::changelog_has_v103_0_0` の `103.0.0` チェック行が残っていることを確認する

---

## T7: `versions/current.md` — v103.1.0 に更新

- [x] 「最終更新」行を `2026-09-08 (v103.1.0)` に更新する
- [x] 「最新安定版」を `v103.1.0 — data_product キーワード定義 — 4,350 tests` に更新する
- [x] 「進行中バージョン」を `v103.2.0` に更新する

---

## T8: ロードマップ — ステータス更新

- [x] `versions/roadmap/roadmap-v100.1-v105.0.md`: v103.1.0 行を「完了 ✅」に更新する
- [x] スプリント総括テーブル（Sprint 4 欄）のテスト累計数が Sprint 4 詳細テーブルと整合しているか確認する（spec-reviewer [HIGH]）

---

## T9: ビルド & テスト

- [x] `cargo build` が成功することを確認する
- [x] `cargo test -p fav -- --test-threads=1` で **4,350 tests, 0 failures** を確認する

---

## T10: 最終 CI チェック

- [x] `cargo clippy --locked -- -D warnings` が pass することを確認する（CI と同じフラグ）
  - clippy 指摘: `&format!(...)` → `format!(...)` 修正済み
- [x] `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- [x] `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する
