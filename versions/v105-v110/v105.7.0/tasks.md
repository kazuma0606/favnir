# v105.7.0 Tasks — SAP エラーリカバリ基礎

Date: 2026-09-12
Status: COMPLETE

---

## T0: 事前確認

- [x] `fav/Cargo.toml` の version が `105.0.0` であることを確認する
- [x] `fav/src/driver.rs` に `mod v105600_tests` が存在することを確認する
- [x] `cargo test -- --test-threads=1` で現在のベース数が 4,404 であることを確認する
- [x] `versions/current.md` が v105.6.0 を指していることを確認する
- [x] `fav/tmp/hello.fav` が存在することを確認する
- [x] `runes/sap-odata/session.fav` が存在することを確認する（v105.6.0 完了済み）

## T1: `runes/sap-odata/retry.fav` 新規作成

- [x] `runes/sap-odata/retry.fav` を新規作成する
- [x] ファイルヘッダーコメントを付ける（SAP OData エラーリカバリ Rune、v105.7.0）
- [x] `public fn retry_with_backoff(path: String, max_attempts: Int, base_delay_ms: Int) -> Result<String, String>` を実装する
- [x] `retry_with_backoff` のスタブ本体は `Result.ok("retry_with_backoff: " ++ path ++ " (attempts=" ++ Int.to_string(max_attempts) ++ ")")` を返す
- [x] `retry_with_backoff` にスタブである旨の `-- NOTE:` コメントを付ける
- [x] `public fn retry_with_fallback(path: String, fallback: String) -> Result<String, String>` を実装する
- [x] `retry_with_fallback` のスタブ本体は `Result.ok("retry_with_fallback: " ++ path)` を返す
- [x] `retry_with_fallback` にスタブである旨の `-- NOTE:` コメントを付ける
- [x] 関数名に `retry_` プレフィックスを付ける（`batch_*` / `session_*` 規約と同様）

## T2: CHANGELOG + `versions/current.md` 更新

- [x] `CHANGELOG.md` の先頭に v105.7.0 エントリを追加する
- [x] Added: `runes/sap-odata/retry.fav` 新規作成（`retry_with_backoff` / `retry_with_fallback`）を含む
- [x] Added: テスト総数（4,406）を明記する
- [x] `versions/current.md` の進行中バージョン欄を v105.7.0 に更新する

## T3: `driver.rs` に `mod v105700_tests` 追加

- [x] `#[cfg(test)]` を 1 つだけ付与する（二重記述しないこと）
- [x] `mod v105600_tests` の `#[cfg(test)]` 行の直前に挿入する
- [x] `retry_fav_has_retry_with_backoff`: `include_str!("../../runes/sap-odata/retry.fav")` に `"public fn retry_with_backoff"` が含まれる
- [x] `retry_fav_has_retry_with_fallback`: `include_str!("../../runes/sap-odata/retry.fav")` に `"public fn retry_with_fallback"` が含まれる
- [x] `use super::*` は不要（`include_str!` のみ使用）

## T4: テスト実行・確認

- [x] `cargo test v105700` で 2/2 PASS を確認する
- [x] `cargo test -- --test-threads=1` で 4,406 passed, 0 failures を確認する
- [x] `cargo test -- --test-threads=8` で 4,406 passed, 0 failures を確認する（並列テスト対応確認）

## T5: 最終 CI チェック

- [x] `cargo clippy --locked -- -D warnings` が pass することを確認する（CI と同じフラグ）
- [x] `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- [x] `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する

---

## コードレビュー指摘と対応

- spec-reviewer [HIGH]: ロードマップの `with_backoff`/`with_fallback` が spec の `retry_with_backoff`/`retry_with_fallback` と不一致 → ロードマップ（コードサンプル・v105.9.0 確認条件・v106.0.0 完了条件）を修正
- spec-reviewer [HIGH]: `retry_with_fallback` の型昇格マイグレーション方針が未記載 → spec.md に v108.0 破壊的変更方針を追記
- spec-reviewer [MED]: spec.md 成功条件に `versions/current.md` 確認が未記載 → 追記
- code-reviewer [MED]: `retry_with_fallback` の `fallback` 引数が戻り値に未反映（`retry_with_backoff` の `max_attempts` と非対称）→ `" (fallback=" ++ fallback ++ ")"` を追記
- code-reviewer [MED]: `versions/current.md` の「最終更新」行が `2026-09-11 (v105.0.0)` のまま → `2026-09-12 (v105.7.0)` に修正

---

## 完了条件

- `cargo test v105700` が 2/2 PASS ✓
- `cargo test -- --test-threads=1` で 4,406 passed, 0 failures ✓
- `CHANGELOG.md` に v105.7.0 エントリが存在する ✓
- `runes/sap-odata/retry.fav` が存在し `public fn retry_with_backoff` と `public fn retry_with_fallback` を含む ✓
- `versions/current.md` が v105.7.0 を指していること ✓
