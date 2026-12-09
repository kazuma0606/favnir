# Tasks: v102.0.0 — SAP HTTP Layer 1.0 宣言 ★クリーンアップ

Status: COMPLETE

---

## T0: 着手前確認

- [x] `fav/Cargo.toml` の version が `101.9.0` であることを確認する
- [x] 現在のテスト数が 4,321 であることを確認する（v101.9.0 完了ベースライン）
- [x] `fav/src/driver.rs` に `mod v101900_tests` が存在することを確認する
- [x] `runes/sap-odata/csrf.fav` が存在することを確認する（v101.1.0 完了済みの証拠）
- [x] `runes/sap-odata/pagination.fav` が存在することを確認する（v101.3.0 完了済みの証拠）
- [x] `site/content/docs/guides/sap-http-client.mdx` が存在することを確認する（v101.8.0 完了済みの証拠）

---

## T1: `cargo clean`（最初に実施）

- [x] `cargo clean` を実施する

---

## T2: `fav/Cargo.toml` — バージョン更新

- [x] `version = "101.9.0"` → `version = "102.0.0"` に変更する

---

## T3: `CHANGELOG.md` — v102.0.0 エントリ追加（T4 より先に実施）

> **注意**: `changelog_has_v102_0_0` テスト（T4 で追加）がビルド時に通るよう、CHANGELOG 更新を先に実施する。

- [x] 最上部に `## [v102.0.0]` ヘッダーでエントリを追加する
  - [x] バージョン更新・4 テスト追加・MILESTONE.md 追加・cargo clean 実施を記載する

---

## T4: `fav/src/driver.rs` — テストモジュール追加

- [x] `mod v101900_tests` の直後に `mod v102000_tests` を追加する（+4 tests）
- [x] `cargo_toml_version_is_102_0_0` テストを追加する
  - [x] `include_str!("../Cargo.toml")` に `"version = \"102.0.0\""` が含まれることを確認する
- [x] `changelog_has_v102_0_0` テストを追加する
  - [x] `include_str!("../../CHANGELOG.md")` に `"102.0.0"` が含まれることを確認する
- [x] `sap_http_client_guide_exists` テストを追加する
  - [x] `../site/content/docs/guides/sap-http-client.mdx` が存在することを確認する
- [x] `sap_pagination_fav_exists` テストを追加する
  - [x] `../runes/sap-odata/pagination.fav` が存在することを確認する
- [x] driver.rs 内の `contains("version = \"101.9.0\"")` を `contains("version = \"102.0.0\"")` に一括更新する
- [x] driver.rs 内の `contains("101.9.0")` を `contains("102.0.0")` に一括更新する（ベアパターン）
- [x] `grep "101\.9" fav/src/driver.rs` で旧バージョン文字列が残っていないことを確認する（コメント内履歴表記は除く）

---

## T5: `MILESTONE.md` — v102.0.0 エントリ追加

- [x] v102.0.0 エントリを追加する
  - [x] 宣言文を記載する
  - [x] 達成内容一覧（v101.1.0〜v101.9.0 の成果）を記載する
  - [x] テスト数（4,325）を記載する

---

## T6: `README.md` — バージョン表記更新

- [x] 最新バージョン表記を v102.0.0 に更新する

---

## T7: `versions/current.md` — v102.0.0 に更新

- [x] 「最終更新」行を `2026-09-07 (v102.0.0)` に更新する
- [x] 「最新安定版」を `v102.0.0 — SAP HTTP Layer 1.0 宣言 — 4,325 tests` に更新する
- [x] 「次に切る版」を `v102.1.0`（Sprint 3: SAP API Exposure 開始）に更新する

---

## T8: ロードマップ — ステータス更新

### `versions/roadmap/roadmap-v101.1-v102.0.md`
- [x] v102.0.0 行: `未着手` → `完了 ✅` に更新する

### `versions/roadmap/roadmap-v100.1-v105.0.md`
- [x] v102.0.0 行: `未着手` → `完了 ✅` に更新する
- [x] Sprint 2 ヘッダー行の状態を「完了 ✅」と明記する

---

## T9: ビルド & テスト（cargo clean 後のクリーンビルド）

- [x] `cargo build` が成功することを確認する
- [x] `cargo test -- --test-threads=1` で 4,325 tests, 0 failures を確認する

---

## T10: 最終 CI チェック

- [x] `cargo clippy --locked -- -D warnings` が pass することを確認する（CI と同じフラグ）
- [x] `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- [x] `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する

---

## code-reviewer 指摘対応（実装後）

| 指摘 | 優先度 | 対応 |
|---|---|---|
| `v101900_tests` のアサーションがバージョン一括置換で `102.0.0` に書き換えられていた | MED | `cargo_toml_version_is_101_9_0` はプロジェクトパターン通り現行バージョン文字列をチェック、`changelog_has_v101_9_0` は `"101.9.0"` を検索するよう修正 ✅ |
| ロードマップのベーステスト数が 4,301 → 実績は 4,303 | LOW | `roadmap-v101.1-v102.0.md` の前提欄と目標値を修正（4,303 / 4,325）✅ |
| `sap_http_client_guide_exists` が v102000_tests と v101800_tests に重複 | STYLE/LOW | ロードマップ仕様で明示的に要求されているため保持（意図的な重複）|
| `#[cfg(test)]` 欠落（v100100〜v101400 の一部モジュール） | MED | v102.0.0 で導入した問題ではなく pre-existing。記録に留め対象外 |
| アサーションのエラーメッセージが旧バージョン名のまま | LOW | pre-existing。次スプリント以降で随時修正 |
