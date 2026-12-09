# Tasks: v103.4.0 — SLA 違反検出（`fav mesh check-sla`）

Status: COMPLETE

---

## T0: 着手前確認

- [x] `fav/Cargo.toml` の version が `103.3.0` であることを確認する
- [x] 現在のテスト数が 4,354 であることを確認する（v103.3.0 完了ベースライン）
- [x] `fav/src/driver.rs` に `mod v103300_tests` が存在することを確認する
- [x] `fav/src/main.rs` の `Some("mesh")` アームに `"validate"` ケースが存在することを確認する（`check-sla` を統合するため）

---

## T1: `fav/Cargo.toml` — バージョン更新

- [x] `version = "103.3.0"` → `version = "103.4.0"` に変更する

---

## T2: `CHANGELOG.md` — v103.4.0 エントリ追加（T5 より先に実施）

> **注意**: `changelog_has_v103_4_0` テスト（T5 で追加）がビルド時に通るよう、CHANGELOG 更新を先に実施する。

- [x] 最上部に `## [v103.4.0]` ヘッダーでエントリを追加する
  - [x] `SlaViolation` 型・`cmd_mesh_check_sla` 関数追加を記載する
  - [x] `mesh check-sla` サブコマンド dispatch 追加を記載する
  - [x] `mod v103400_tests`（2 tests）の追加を記載する

---

## T3: `fav/src/driver.rs` — `SlaViolation` 型と `cmd_mesh_check_sla` 実装

- [x] `SlaViolation { product_name: String, reason: String }` 構造体を追加する
- [x] `cmd_mesh_check_sla(file: &str, product_filter: Option<&str>)` 関数を追加する（`cmd_mesh_validate` の直後）
  - [x] ファイル読み込み → lex → parse
  - [x] `data_product` を収集する
  - [x] `--product` フィルタが指定された場合: 該当製品の SLA を表示する
    - [x] 製品が見つからない場合: エラーを出力して exit(1)
    - [x] SLA 未宣言: `"VIOLATION — sla not declared"` を表示して exit(1)
    - [x] SLA 宣言済み: `"OK"` を表示して exit(0)
  - [x] 全件チェック: 各製品の SLA 宣言状況を表形式で出力する
    - [x] SLA 未宣言の製品を `SlaViolation` として収集する
    - [x] `"Result: N violation(s)"` を出力する
    - [x] 違反あり: exit(1)、なし: exit(0)

---

## T4: `fav/src/main.rs` — `mesh check-sla` dispatch 追加

- [x] 既存の `Some("mesh")` アームの `"validate"` ケースの直後に `"check-sla"` ケースを追加する
  - [x] `--product <Name>` フラグを解析する
  - [x] `driver::cmd_mesh_check_sla(file, product)` を呼ぶ

---

## T5: `fav/src/driver.rs` — テストモジュール追加 + バージョン文字列更新

- [x] `mod v103300_tests` の直前に `mod v103400_tests` を追加する
  - [x] `cargo_toml_version_is_103_4_0` テスト（`version = "103.4.0"` を確認）
  - [x] `changelog_has_v103_4_0` テスト（`"103.4.0"` を確認）
- [x] driver.rs 内の `103.3.0` を `103.4.0` に一括更新する（`replace_all: true`）
- [x] `v103300_tests::changelog_has_v103_3_0` の `103.3.0` チェック行を復元する
- [x] `v103300_tests::cargo_toml_version_is_103_3_0` のエラーメッセージを `"Cargo.toml must be 103.3.0"` に修正する

---

## T6: ロードマップ — ステータス更新

- [x] `versions/roadmap/roadmap-v100.1-v105.0.md`: v103.4.0 行を「完了 ✅」に更新する
- [x] `versions/roadmap/roadmap-v103.1-v104.0.md`: v103.3.0 と v103.4.0 を「完了 ✅」に更新する
  - [x] 注意: v103.3.0 が「未着手」のままになっている場合は「完了 ✅」に修正する（v103.3.0 実装済みのため）

---

## T7: `versions/current.md` — v103.4.0 に更新

- [x] 「最終更新」行を `2026-09-09 (v103.4.0)` に更新する
- [x] 「最新安定版」を `v103.4.0 — fav mesh check-sla — 4,356 tests` に更新する
- [x] 「進行中バージョン」を `v103.5.0` に更新する

---

## T8: ビルド & テスト

- [x] `cargo build` が成功することを確認する
- [x] `cargo test -- --test-threads=1` で **4,356 tests, 0 failures** を確認する

---

## T9: 最終 CI チェック

- [x] `cargo clippy --locked -- -D warnings` が pass することを確認する（CI と同じフラグ）
- [x] `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- [x] `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する
