# Tasks: v103.3.0 — データ製品間スキーマ契約チェック（`fav mesh validate`）

Status: COMPLETE

---

## T0: 着手前確認

- [x] `fav/Cargo.toml` の version が `103.2.0` であることを確認する
- [x] 現在のテスト数が 4,352 であることを確認する（v103.2.0 完了ベースライン）
- [x] `fav/src/driver.rs` に `mod v103200_tests` が存在することを確認する
- [x] `fav/src/main.rs` に `Some("mesh")` アームが既に存在するか確認する（存在する場合は既存 match に統合、なければ新規追加 — v103.2.0 の `catalog` で発生した `unreachable_patterns` 問題の再発防止）

---

## T1: `fav/Cargo.toml` — バージョン更新

- [x] `version = "103.2.0"` → `version = "103.3.0"` に変更する

---

## T2: `CHANGELOG.md` — v103.3.0 エントリ追加（T5 より先に実施）

> **注意**: `changelog_has_v103_3_0` テスト（T5 で追加）がビルド時に通るよう、CHANGELOG 更新を先に実施する。

- [x] 最上部に `## [v103.3.0]` ヘッダーでエントリを追加する
  - [x] `cmd_mesh_validate` 関数追加を記載する
  - [x] `mesh validate` サブコマンド dispatch 追加を記載する
  - [x] `mod v103300_tests`（2 tests）の追加を記載する

---

## T3: `fav/src/driver.rs` — `cmd_mesh_validate` 実装

- [x] `cmd_mesh_validate(file: &str)` 関数を追加する（`cmd_catalog_list` の直後）
  - [x] ファイル読み込み → lex → parse
  - [x] `Item::TypeDef` から定義済み型名を `HashSet<String>` に収集する
  - [x] `Item::DataProduct` を順に走査し `schema` フィールドが `Some(name)` なら型名セットで検証する
  - [x] 違反があれば `"error: data_product '<Name>': schema '<TypeName>' is not defined"` を stderr に出力し exit(1)
  - [x] 全件 OK なら `"OK: N data product(s) validated"` を stdout に出力する

---

## T4: `fav/src/main.rs` — `mesh validate` dispatch 追加

- [x] `Some("mesh")` アームが既に存在するか確認する
  - 存在する場合: 既存 match に `"validate"` アームを追加する
  - 存在しない場合: `Some("mesh")` アームを新規追加する
- [x] `driver::cmd_mesh_validate(file)` を呼ぶ

---

## T5: `fav/src/driver.rs` — テストモジュール追加 + バージョン文字列更新

- [x] `mod v103200_tests` の直前に `mod v103300_tests` を追加する
  - [x] `cargo_toml_version_is_103_3_0` テスト（`version = "103.3.0"` を確認）
  - [x] `changelog_has_v103_3_0` テスト（`"103.3.0"` を確認）
- [x] driver.rs 内の `103.2.0` を `103.3.0` に一括更新する（`replace_all: true`）
- [x] `v103200_tests::changelog_has_v103_2_0` の `103.2.0` チェック行を復元する
- [x] `v103200_tests::cargo_toml_version_is_103_2_0` のエラーメッセージを `"Cargo.toml must be 103.2.0"` に修正する

---

## T6: `versions/current.md` — v103.3.0 に更新

- [x] 「最終更新」行を `2026-09-08 (v103.3.0)` に更新する
- [x] 「最新安定版」を `v103.3.0 — fav mesh validate — 4,354 tests` に更新する
- [x] 「進行中バージョン」を `v103.4.0` に更新する

---

## T7: ロードマップ — ステータス更新

- [x] `versions/roadmap/roadmap-v100.1-v105.0.md`: v103.3.0 行を「完了 ✅」に更新する

---

## T8: ビルド & テスト

- [x] `cargo build` が成功することを確認する
- [x] `cargo test -- --test-threads=1` で **4,354 tests, 0 failures** を確認する

---

## T9: 最終 CI チェック

- [x] `cargo clippy --locked -- -D warnings` が pass することを確認する（CI と同じフラグ）
- [x] `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- [x] `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する
