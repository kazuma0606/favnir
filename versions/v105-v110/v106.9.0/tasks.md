# v106.9.0 Tasks — コードフリーズ・最終確認

Date: 2026-09-13
Status: COMPLETE

---

## T0: 事前確認

- [x] `fav/Cargo.toml` の version が `106.0.0` であることを確認する
- [x] `cargo test -- --test-threads=1` で現在のベース数が 4,428 であることを確認する
- [x] `versions/current.md` が v106.8.0 を指していることを確認する
- [x] `fav/tmp/hello.fav` が存在することを確認する
- [x] `runes/sap-odata/par_timeout.fav` に `par_timeout_run` / `par_timeout_merge` が存在する
- [x] `runes/sap-odata/derive.fav` に `derive_generate` / `derive_traits` が存在する
- [x] `runes/sap-odata/const_def.fav` に `const_define` / `const_resolve` が存在する
- [x] `migrate` キーワードが `fav/src/frontend/parser.rs` に存在する

## T1: `CHANGELOG.md` 更新（T2 より前に実施）

- [x] `CHANGELOG.md` の先頭に v106.9.0 エントリを追加する
- [x] Added: `mod v106900_tests`（2 tests: `driver_has_all_v106_sprint_test_mods` / `changelog_has_all_v106_sprint_entries`）を含む

## T2: `fav/src/driver.rs` 更新

- [x] `mod v106900_tests` を `mod v106800_tests` の `#[cfg(test)]` 行の直前に挿入する
- [x] `#[cfg(test)]` を 1 つだけ付与する
- [x] `driver_has_all_v106_sprint_test_mods`: driver.rs 内に v106.1〜v106.8 全スプリントモジュールが存在する（v106.6.0 スキップのため `v106600_tests` は除外）
- [x] `changelog_has_all_v106_sprint_entries`: CHANGELOG に v106.1〜v106.8 全エントリが存在する（v106.6.0 スキップのため除外）
- [x] `use super::*` は不要（`include_str!` のみ使用）
- [x] v106.1〜v106.8 の全 `mod vXXXXX_tests` ブロックに `#[cfg(test)]` が付与されていることを目視確認する（v106600_tests は存在しない=OK）

## T3: テスト実行・ドキュメント更新

- [x] `cargo test v106900` で 2/2 PASS を確認する
- [x] `cargo test -- --test-threads=1` で 4,430 passed, 0 failures を確認する
- [x] `versions/current.md` の「最終更新」「最新安定版」「進行中バージョン」を v106.9.0 に更新する
- [x] `roadmap-v106.1-v107.0.md` のファイル先頭の Status を「完了」に更新する
- [x] `roadmap-v106.1-v107.0.md` の v106.9.0 行を「完了」に更新する
- [x] `roadmap-v105.1-v110.0.md` の v106.9.0 行を「完了」に更新する
- [x] 両ロードマップの v106.9.0 テスト数が `4428+2=4430` に修正済みであることを確認する

## T4: CI チェック

- [x] `cargo clippy --locked -- -D warnings` が pass することを確認する（CI と同じフラグ）
- [x] `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- [x] `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する

---

## コードレビュー指摘と対応

- code-reviewer [MED]: `current.md` 行 57「次に切る版」が "SAP Advanced Integration 2.0 宣言" → "Language Power 2.0 宣言" に修正
- code-reviewer [MED]: `roadmap-v106.1-v107.0.md` v106.9.0 確認項目のテスト数 "4,432" → "4,430（v106.6.0 スキップにより繰り上がり）" に修正

---

## 完了条件

- `cargo test v106900` が 2/2 PASS
- `cargo test -- --test-threads=1` で 4,430 passed, 0 failures
- `CHANGELOG.md` に v106.9.0 エントリが存在する
- `versions/current.md` が v106.9.0 を指していること
- `roadmap-v106.1-v107.0.md` の Status が「完了」であること
- `roadmap-v106.1-v107.0.md` の v106.9.0 行が「完了」であること
- `roadmap-v105.1-v110.0.md` の v106.9.0 行が「完了」であること
- `cargo clippy --locked -- -D warnings` が pass する
- `./target/debug/fav fmt --check self/compiler.fav` が pass する
- `./target/debug/fav fmt --check self/checker.fav` が pass する
