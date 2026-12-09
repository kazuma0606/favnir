# Tasks: v103.6.0 — カタログ JSON 出力（`fav catalog export`）

Status: COMPLETE

---

## T0: 着手前確認

- [x] `fav/Cargo.toml` の version が `103.5.0` であることを確認する
- [x] 現在のテスト数が 4,358 であることを確認する（v103.5.0 完了ベースライン）
- [x] `fav/src/driver.rs` に `mod v103500_tests` が存在することを確認する
- [x] `fav/src/driver.rs` に `parse_file_for_diff` 関数が存在することを確認する（流用するため）
- [x] `fav/src/driver.rs` に `type_expr_to_str` 関数が存在することを確認する（`build_schema_json` で流用するため）
- [x] `fav/src/main.rs` の `Some("catalog")` アームに `"diff"` ケースが存在することを確認する（`export` を統合するため）
- [x] `fav/Cargo.toml` に `serde_json` 依存が存在することを確認する

---

## T1: `fav/Cargo.toml` — バージョン更新

- [x] `version = "103.5.0"` → `version = "103.6.0"` に変更する

---

## T2: `CHANGELOG.md` — v103.6.0 エントリ追加（T5 より先に実施）

> **注意**: `changelog_has_v103_6_0` テスト（T5 で追加）がビルド時に通るよう、CHANGELOG 更新を先に実施する。

- [x] 最上部に `## [v103.6.0]` ヘッダーでエントリを追加する
  - [x] `cmd_catalog_export` 関数追加を記載する
  - [x] `build_schema_json` ヘルパー追加を記載する
  - [x] `catalog export` サブコマンド dispatch 追加を記載する
  - [x] `mod v103600_tests`（2 tests）の追加を記載する

---

## T3: `fav/src/driver.rs` — `build_schema_json` + `cmd_catalog_export` 実装

- [x] `cmd_catalog_diff` の直後に `build_schema_json` ヘルパーを追加する
  - [x] `schema_name: Option<&str>` が `None` の場合は `serde_json::Value::Null` を返す
  - [x] `TypeDef` が見つからない場合は `serde_json::Value::Null` を返す
  - [x] `TypeBody::Record` の場合: `type_expr_to_str` でフィールドの型を文字列化し JSON 配列を構築する
  - [x] `TypeBody::Record` 以外の場合は `serde_json::Value::Null` を返す
- [x] `build_schema_json` の直後に `cmd_catalog_export(file: &str, out_path: Option<&str>)` を追加する
  - [x] `parse_file_for_diff(file)` でプログラムをパースする
  - [x] `Item::DataProduct` を収集する
  - [x] 各 data_product に対して `serde_json::json!({...})` でエンティティを構築する
  - [x] `serde_json::json!({ "entities": [...] })` でルート JSON を生成する
  - [x] `serde_json::to_string_pretty` で整形する
  - [x] `out_path` が `None` の場合: `println!` で stdout 出力
  - [x] `out_path` が `Some(path)` の場合: `std::fs::write` でファイル書き込み + 完了メッセージ

---

## T4: `fav/src/main.rs` — `catalog export` dispatch 追加

- [x] 既存の `Some("catalog")` アームの `"diff"` ケースの直後に `"export"` ケースを追加する
  - [x] `args.iter().skip(3).find(|a| !a.starts_with('-'))` でファイル引数を取得する
  - [x] `args.windows(2).find(|w| w[0] == "--out")` で出力先を取得する
  - [x] `driver::cmd_catalog_export(file, out_path)` を呼ぶ

---

## T5: `fav/src/driver.rs` — テストモジュール追加 + バージョン文字列更新

- [x] `mod v103500_tests` の直前に `mod v103600_tests` を追加する
  - [x] `cargo_toml_version_is_103_6_0` テスト（`version = "103.6.0"` を確認）
  - [x] `changelog_has_v103_6_0` テスト（`"103.6.0"` を確認）
- [x] driver.rs 内の `103.5.0` を `103.6.0` に一括更新する（`replace_all: true`）
- [x] `v103500_tests::changelog_has_v103_5_0` の `103.5.0` チェック行を復元する
- [x] `v103500_tests::cargo_toml_version_is_103_5_0` のエラーメッセージを `"Cargo.toml must be 103.5.0"` に修正する

---

## T6: ロードマップ — ステータス更新

- [x] `versions/roadmap/roadmap-v100.1-v105.0.md`: v103.6.0 行を「完了 ✅」に更新する
- [x] `versions/roadmap/roadmap-v103.1-v104.0.md`: v103.6.0 を「完了 ✅」に更新する
- [x] `versions/roadmap/roadmap-v103.1-v104.0.md`: v103.6.0 のコマンド例をファイル入力形式（`<file.fav>` を引数）に修正する

---

## T7: `versions/current.md` — v103.6.0 に更新

- [x] 「最終更新」行を `2026-09-09 (v103.6.0)` に更新する
- [x] 「最新安定版」を `v103.6.0 — fav catalog export — 4,360 tests` に更新する
- [x] 「進行中バージョン」を `v103.7.0` に更新する

---

## T8: ビルド & テスト

- [x] `cargo build` が成功することを確認する
- [x] `cargo test -- --test-threads=1` で **4,360 tests, 0 failures** を確認する

---

## T9: 最終 CI チェック

- [x] `cargo clippy --locked -- -D warnings` が pass することを確認する（CI と同じフラグ）
- [x] `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- [x] `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する
