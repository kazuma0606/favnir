# Tasks: v101.9.0 — 安定化・コードフリーズ

Status: COMPLETE

---

## T0: 着手前確認

- [x] `fav/Cargo.toml` の version が `101.8.0` であることを確認する
- [x] 現在のテスト数が 4,319 であることを確認する（v101.8.0 完了ベースライン）
- [x] `fav/src/driver.rs` に `mod v101800_tests` が存在することを確認する

---

## T1: `fav/Cargo.toml` — バージョン更新（最初に実施）

- [x] `version = "101.8.0"` → `version = "101.9.0"` に変更する

---

## T2: `fav/src/driver.rs` — テストモジュール追加

- [x] `mod v101800_tests` の直後に `mod v101900_tests` を追加する
- [x] `cargo_toml_version_is_101_9_0` テストを追加する
  - [x] `include_str!("../Cargo.toml")` に `"version = \"101.9.0\""` が含まれることを確認する
- [x] `changelog_has_v101_9_0` テストを追加する
  - [x] `include_str!("../../CHANGELOG.md")` に `"101.9.0"` が含まれることを確認する
- [x] driver.rs 内の `contains("version = \"101.8.0\"")` を `contains("version = \"101.9.0\"")` に一括更新する
- [x] driver.rs 内の `contains("101.8.0")` を `contains("101.9.0")` に一括更新する（ベアパターン）
- [x] `grep "101\.8" fav/src/driver.rs` で旧バージョン文字列が残っていないことを確認する（コメント内履歴表記は除く）

---

## T3: `CHANGELOG.md` — v101.9.0 エントリ追加

- [x] 最上部に `## [v101.9.0]` ヘッダーでエントリを追加する
  - [x] バージョン更新・テストモジュール追加・CI 確認を記載する

---

## T4: `versions/current.md` — v101.9.0 に更新

- [x] 「最終更新」行を `2026-09-06 (v101.9.0)` に更新する
- [x] 「最新安定版」を `v101.9.0 — 安定化・コードフリーズ — 4,321 tests` に更新する
- [x] 「次に切る版」を `v102.0.0` と明記する

---

## T5: ロードマップ — ステータス更新

### `versions/roadmap/roadmap-v101.1-v102.0.md`
- [x] v101.8.0 行: `未着手` → `完了 ✅` に更新する
- [x] v101.9.0 行: `未着手` → `完了 ✅` に更新する

### `versions/roadmap/roadmap-v100.1-v105.0.md`
- [x] v101.9.0 行: `未着手` → `完了 ✅` に更新する

> **注意**: `MILESTONE.md` / `README.md` の更新は本バージョンでは対象外。宣言は v102.0.0 で実施する。

---

## T6: ビルド & テスト

- [x] `cargo build` が成功することを確認する
- [x] `cargo test -j 8 -- --test-threads=8` で 4,321 tests, 0 failures を確認する

---

## T7: 最終 CI チェック

- [x] `cargo clippy --locked -- -D warnings` が pass することを確認する（CI と同じフラグ）
- [x] `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- [x] `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する
