# v105.9.0 Tasks — コードフリーズ・最終確認

Date: 2026-09-13
Status: COMPLETE

---

## T0: 事前確認

- [x] `fav/Cargo.toml` の version が `105.0.0` であることを確認する
- [x] `fav/src/driver.rs` に `mod v105800_tests` が存在することを確認する
- [x] `cargo test -- --test-threads=1` で現在のベース数が 4,408 であることを確認する
- [x] `versions/current.md` が v105.8.0 を指していることを確認する
- [x] `fav/tmp/hello.fav` が存在することを確認する
- [x] `runes/sap-odata/metrics.fav` が存在することを確認する（v105.8.0 完了済み）
- [x] `runes/sap-odata/batch.fav` が存在することを確認する
- [x] `runes/sap-odata/deep_insert.fav` が存在することを確認する
- [x] `runes/sap-odata/session.fav` が存在することを確認する
- [x] `runes/sap-odata/retry.fav` が存在することを確認する

## T1: ロードマップ更新

- [x] `roadmap-v105.1-v106.0.md` のバージョン一覧表で v105.1〜v105.8 の状態を「完了」に更新する
- [x] v105.9.0 確認項目の `create` → `session_create` に修正する
- [x] v105.9.0 確認項目の `execute` → `batch_execute` に修正する
- [x] v105.9.0 確認項目の `change_set` → `batch_change_set` に修正する
- [x] v106.0.0 完了条件の `execute`・`change_set` → `batch_execute`・`batch_change_set` に修正する（spec-reviewer [HIGH]）
- [x] v106.0.0 完了条件の `create` → `session_create` に修正する（spec-reviewer [HIGH]）

## T2: CHANGELOG + `versions/current.md` 更新

- [x] `CHANGELOG.md` の先頭に v105.9.0 エントリを追加する（**T3 より前に実施**）
- [x] Added: `mod v105900_tests`（2 tests）を含む
- [x] Added: テスト総数（4,410）を明記する
- [x] Changed: ロードマップ Status 更新と関数名修正を含む
- [x] `versions/current.md` の進行中バージョン欄を v105.9.0 に更新する

## T3: `driver.rs` に `mod v105900_tests` 追加

- [x] `#[cfg(test)]` を 1 つだけ付与する（二重記述しないこと）
- [x] `mod v105800_tests` の `#[cfg(test)]` 行の直前に挿入する
- [x] `sprint1_all_sap_runes_complete`: 5 つの Rune ファイルから include_str! して各関数名を確認
  - batch.fav: `"public fn batch_execute"` / `"public fn batch_change_set"`
  - deep_insert.fav: `"public fn post"`
  - session.fav: `"public fn session_create"`
  - retry.fav: `"public fn retry_with_backoff"` / `"public fn retry_with_fallback"`
  - metrics.fav: `"public fn metrics_tracked"` / `"public fn metrics_observe_summary"`
- [x] `sprint1_changelog_has_all_sprint1_versions`: CHANGELOG に `"v105.9.0"` / `"v105.8.0"` / `"v105.7.0"` / `"v105.1.0"` が含まれる
- [x] `use super::*` は不要（`include_str!` のみ使用）

## T4: テスト実行・確認

- [x] `cargo test v105900` で 2/2 PASS を確認する
- [x] `cargo test -- --test-threads=1` で 4,410 passed, 0 failures を確認する
- [x] `cargo test -- --test-threads=8` で 4,410 passed, 0 failures を確認する（並列テスト対応確認）

## T5: 最終 CI チェック

- [x] `cargo clippy --locked -- -D warnings` が pass することを確認する（CI と同じフラグ）
- [x] `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- [x] `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する

---

## コードレビュー指摘と対応

- spec-reviewer [HIGH]: v106.0.0 完了条件の旧関数名（`execute`/`change_set`/`create`）がロードマップ修正対象から漏れ → T1 に追加し修正済み
- spec-reviewer [MED]: `retry_with_fallback` の検証アサートが欠落 → spec/plan/tasks に追加
- spec-reviewer [MED]: `metrics_observe_summary` の検証が欠落 → spec/plan/tasks に追加
- spec-reviewer [MED]: `#[cfg(test)]` 確認がテスト化されていない → テスト化しない理由を spec.md に明記（テスト数 4410 を維持）
- code-reviewer [MED]: `versions/current.md` 「次に切る版」が `v102.0.0` のまま → `v106.0.0` に更新
- code-reviewer [MED]: ロードマップヘッダーの `Status: 計画中` が未更新 → `Status: 進行中（v105.9.0 コードフリーズ）` に変更
- code-reviewer [LOW]: `sprint1_changelog_has_all_sprint1_versions` が v105.2.0〜v105.6.0 を未検証 → 全 9 バージョン（v105.1〜v105.9）のアサートに拡充
- code-reviewer [LOW]: `sprint1_all_sap_runes_complete` で `session_get` が未確認 → アサート追加

---

## 完了条件

- `cargo test v105900` が 2/2 PASS ✓
- `cargo test -- --test-threads=1` で 4,410 passed, 0 failures ✓
- `CHANGELOG.md` に v105.9.0 エントリが存在する ✓
- `versions/current.md` が v105.9.0 を指していること ✓
