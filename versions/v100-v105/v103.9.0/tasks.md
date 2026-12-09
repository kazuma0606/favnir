# Tasks: v103.9.0 — 安定化・コードフリーズ

Status: COMPLETE

---

## T0: 着手前確認

- [x] `fav/Cargo.toml` の version が `103.8.0` であることを確認する
- [x] 現在のテスト数が 4,364 であることを確認する（v103.8.0 完了ベースライン）
- [x] `fav/src/driver.rs` に `mod v103800_tests` が存在することを確認する
- [x] `site/content/docs/guides/sap-data-products.mdx` が存在することを確認する（v103.8.0 完了済み）

---

## T1: `fav/Cargo.toml` — バージョン更新

- [x] `version = "103.8.0"` → `version = "103.9.0"` に変更する

---

## T2: `CHANGELOG.md` — v103.9.0 エントリ追加（T3 より先に実施）

> **注意**: `changelog_has_v103_9_0` テスト（T3 で追加）がビルド時に通るよう、CHANGELOG 更新を先に実施する。

- [x] 最上部に `## [v103.9.0]` ヘッダーでエントリを追加する
  - [x] 安定化・コードフリーズ（新機能なし）を記載する
  - [x] `mod v103900_tests`（2 tests）追加を記載する

---

## T3: `fav/src/driver.rs` — テストモジュール追加 + バージョン文字列更新

- [x] `mod v103800_tests` の直前に `mod v103900_tests` を追加する
  - [x] `cargo_toml_version_is_103_9_0` テスト（`version = "103.9.0"` を確認）
  - [x] `changelog_has_v103_9_0` テスト（`"103.9.0"` を確認）
- [x] driver.rs 内の `103.8.0` を `103.9.0` に一括更新する（`replace_all: true`）
- [x] `v103800_tests::changelog_has_v103_8_0` の `103.8.0` チェック行を復元する（`s.contains("103.8.0")`）
- [x] `v103800_tests::cargo_toml_version_is_103_8_0` のエラーメッセージを `"Cargo.toml must be 103.8.0"` に修正する

---

## T4: ロードマップ — ステータス更新

- [x] `versions/roadmap/roadmap-v100.1-v105.0.md`: v103.9.0 行を「完了 ✅」に更新する
- [x] `versions/roadmap/roadmap-v103.1-v104.0.md`: v103.9.0 を「完了 ✅」に更新する

---

## T5: `versions/current.md` — v103.9.0 に更新

- [x] 「最終更新」行を `2026-09-09 (v103.9.0)` に更新する
- [x] 「最新安定版」を `v103.9.0 — 安定化・コードフリーズ — 4,366 tests` に更新する
- [x] 「進行中バージョン」を `v104.0.0` に更新する

---

## T6: ビルド & テスト

- [x] `cargo build` が成功することを確認する
- [x] `cargo test -- --test-threads=1` で **4,366 tests, 0 failures** を確認する

---

## T7: 最終 CI チェック

- [x] `cargo clippy --locked -- -D warnings` が pass することを確認する（CI と同じフラグ）
- [x] `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- [x] `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する
