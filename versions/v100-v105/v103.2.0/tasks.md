# Tasks: v103.2.0 — `fav catalog list`

Status: COMPLETE

---

## T0: 着手前確認

- [x] `fav/Cargo.toml` の version が `103.1.0` であることを確認する
- [x] 現在のテスト数が 4,350 であることを確認する（v103.1.0 完了ベースライン）
- [x] `fav/src/driver.rs` に `mod v103100_tests` が存在することを確認する

---

## T1: `fav/Cargo.toml` — バージョン更新

- [x] `version = "103.1.0"` → `version = "103.2.0"` に変更する

---

## T2: `CHANGELOG.md` — v103.2.0 エントリ追加（T5 より先に実施）

- [x] 最上部に `## [v103.2.0]` ヘッダーでエントリを追加する
  - [x] `cmd_catalog_list` 関数追加を記載する
  - [x] `catalog list` サブコマンド dispatch 追加を記載する
  - [x] `mod v103200_tests`（2 tests）の追加を記載する

---

## T3: `fav/src/driver.rs` — `cmd_catalog_list` 実装

- [x] `cmd_catalog_list(file: &str)` 関数を追加する
  - [x] ファイル読み込み → lex → parse（`cmd_api_spec` と同じパターン）
  - [x] `Item::DataProduct` を収集する
  - [x] 0 件の場合 `"(no data products found)"` を出力する
  - [x] ヘッダー行 `NAME OWNER SLA SCHEMA` を出力する
  - [x] 各製品を行として出力する（`None` フィールドは `"-"` で表示）

---

## T4: `fav/src/main.rs` — `catalog list` dispatch 追加

- [x] 既存の `Some("catalog")` match に `Some("list")` アームを追加し `driver::cmd_catalog_list(file)` を呼ぶ
  （新規アームを追加すると unreachable_patterns エラー → 既存 catalog match に統合して解決）

---

## T5: `fav/src/driver.rs` — テストモジュール追加 + バージョン文字列更新

- [x] `mod v103100_tests` の直前に `mod v103200_tests` を追加する
  - [x] `cargo_toml_version_is_103_2_0` テスト（`version = "103.2.0"` を確認）
  - [x] `changelog_has_v103_2_0` テスト（`"103.2.0"` を確認）
- [x] driver.rs 内の `103.1.0` を `103.2.0` に一括更新する（`replace_all: true`）
- [x] `v103100_tests::changelog_has_v103_1_0` の `103.1.0` チェック行を復元する
- [x] `v103100_tests::cargo_toml_version_is_103_1_0` のエラーメッセージを `"Cargo.toml must be 103.1.0"` に修正する

---

## T6: `versions/current.md` — v103.2.0 に更新

- [x] 「最終更新」行を `2026-09-08 (v103.2.0)` に更新する
- [x] 「最新安定版」を `v103.2.0 — fav catalog list — 4,352 tests` に更新する
- [x] 「進行中バージョン」を `v103.3.0` に更新する

---

## T7: ロードマップ — ステータス更新

- [x] `versions/roadmap/roadmap-v100.1-v105.0.md`: v103.2.0 行を「完了 ✅」に更新する

---

## T8: ビルド & テスト

- [x] `cargo build` が成功することを確認する
- [x] `cargo test -- --test-threads=1` で **4,352 tests, 0 failures** を確認する

---

## T9: 最終 CI チェック

- [x] `cargo clippy --locked -- -D warnings` が pass することを確認する（CI と同じフラグ）
  - unreachable_patterns エラー修正: 重複 `Some("catalog")` アームを削除し既存 catalog match に `list` を統合
- [x] `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- [x] `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する
