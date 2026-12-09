# v106.0.0 Tasks — SAP Advanced Integration 1.0 宣言

Date: 2026-09-13
Status: COMPLETE

---

## T0: 事前確認

- [x] `fav/Cargo.toml` の version が `105.0.0` であることを確認する
- [x] `fav/src/driver.rs` に `mod v105900_tests` が存在することを確認する
- [x] `cargo test -- --test-threads=1` で現在のベース数が 4,410 であることを確認する
- [x] `versions/current.md` が v105.9.0 を指していることを確認する
- [x] `fav/tmp/hello.fav` が存在することを確認する
- [x] Sprint 1 全 Rune ファイルが存在することを確認する（batch / deep_insert / session / retry / metrics）
- [x] `driver.rs` 内の全 `cargo_toml_version_is_XXX` アサーションメッセージが `"Cargo.toml must be 105.0.0"` に統一されていることを確認する（spec-reviewer [HIGH]）
- [x] `runes/sap-odata/batch.fav` に `public fn batch_change_set` が存在することを確認する

## T1: `fav/Cargo.toml` バージョン更新

- [x] `version = "105.0.0"` → `version = "106.0.0"` に変更する

## T2: `MILESTONE.md` 更新

- [x] v106.0.0 エントリを先頭に追加する
- [x] 宣言文（SAP Advanced Integration 1.0）を含める
- [x] 実装 Rune 一覧と tests: 4,414 を明記する

## T3: `CHANGELOG.md` 更新（T4 より前に実施）

- [x] `CHANGELOG.md` の先頭に v106.0.0 エントリを追加する
- [x] Added: `mod v106000_tests`（4 tests）を含む
- [x] Added: `MILESTONE.md` エントリ追加を含む
- [x] Changed: Cargo.toml version 変更を含む
- [x] Changed: `cargo_toml_version_is_XXX` 期待値更新を含む

## T4: `driver.rs` 更新

- [x] `mod v106000_tests` を `mod v105900_tests` の `#[cfg(test)]` 行の直前に挿入する
- [x] `#[cfg(test)]` を 1 つだけ付与する
- [x] `cargo_toml_version_is_106_0_0`: `include_str!("../Cargo.toml")` に `"version = \"106.0.0\""` が含まれる
- [x] `changelog_has_v106_0_0`: `include_str!("../../CHANGELOG.md")` に `"v106.0.0"` が含まれる
- [x] `milestone_has_sap_advanced_integration`: `include_str!("../../MILESTONE.md")` に `"SAP Advanced Integration"` が含まれる
- [x] `sap_batch_rune_exists`: `batch_execute` + `batch_change_set` の両方を確認
- [x] `use super::*` は不要（`include_str!` のみ使用）
- [x] 既存の `version = \"105.0.0\"` を `version = \"106.0.0\"` に一括変換（`replace_all: true`）
- [x] 既存の `content.contains("105.0.0")` を `content.contains("106.0.0")` に一括変換（5 件）
- [x] 既存の `"Cargo.toml must be 105.0.0"` を `"Cargo.toml must be 106.0.0"` に一括変換

## T5: ロードマップ・`versions/current.md` 更新

- [x] `roadmap-v105.1-v106.0.md` の Status を「完了」に更新する
- [x] `roadmap-v105.1-v110.0.md` の v106.0.0 行を「完了」に更新する
- [x] `versions/current.md` の最新安定版を v106.0.0 に更新する
- [x] `versions/current.md` の進行中バージョン欄を v106.0.0 に更新する
- [x] `versions/current.md` の最終更新日を `2026-09-13 (v106.0.0)` に更新する

## T6: `cargo clean` + テスト実行

- [x] `cargo clean` を実行する（8.1GiB 削除）
- [x] `cargo test v106000` で 4/4 PASS を確認する
- [x] `cargo test -- --test-threads=1` で 4,414 passed, 0 failures を確認する（クリーンビルド）
- [x] `cargo test -- --test-threads=8` で 4,414 passed, 0 failures を確認する

## T7: 最終 CI チェック

- [x] `cargo clippy --locked -- -D warnings` が pass することを確認する（CI と同じフラグ）
- [x] `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- [x] `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する

---

## コードレビュー指摘と対応

- spec-reviewer [HIGH]: T0 に assertion message 統一確認が欠落 → tasks.md T0・plan.md Step 1 に追記
- spec-reviewer [MED]: spec.md Success Criteria に CI チェック 3 件が未記載 → 追加
- spec-reviewer [MED]: `sap_batch_rune_exists` が `batch_change_set` を未検証 → spec/plan/tasks のテストコードに追加
- 実装時: `content.contains("105.0.0")` パターン（5 件）が replace_all の対象外で残存 → 別途 replace_all で修正
- code-reviewer [HIGH]: `driver.rs` L65787 のアサーションメッセージが `"Cargo.toml must be bumped to 80.0.0"` と旧番号のまま → `"Cargo.toml must be 106.0.0"` に修正
- code-reviewer [MED]: `current.md` L43 の `cargo install fav --version "105.0.0"` が古い → `"106.0.0"` に更新
- code-reviewer [MED]: `roadmap-v105.1-v110.0.md` の v105.1〜v105.9 行が「未着手」のまま → 全行「完了」に更新
- code-reviewer [LOW]: `current.md` の「進行中バージョン」が v106.0.0 のまま → v106.1.0 に、「次に切る版」も v107.0.0 に更新

---

## 完了条件

- `cargo test v106000` が 4/4 PASS ✓
- `cargo test -- --test-threads=1` で 4,414 passed, 0 failures（cargo clean 後）✓
- `fav/Cargo.toml` の version が `106.0.0` ✓
- `CHANGELOG.md` に v106.0.0 エントリが存在する ✓
- `MILESTONE.md` に `SAP Advanced Integration` が存在する ✓
- `roadmap-v105.1-v106.0.md` の Status が「完了」✓
- `roadmap-v105.1-v110.0.md` の v106.0.0 行が「完了」✓
- `versions/current.md` が v106.0.0 を指していること ✓
