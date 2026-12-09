# v105.3.0 Tasks — Change Set Rune

Date: 2026-09-12
Status: COMPLETE

---

## T0: 事前確認

- [x] `fav/Cargo.toml` の version が `105.0.0` であることを確認する
- [x] `fav/src/driver.rs` に `mod v105200_tests` が存在することを確認する
- [x] `cargo test -- --test-threads=1` で現在のベース数が 4,396 であることを確認する
- [x] `versions/current.md` が v105.2.0 を指していることを確認する
- [x] `fav/tmp/hello.fav` が存在することを確認する
- [x] `runes/sap-odata/batch.fav` に `public fn batch_execute` が存在することを確認する（v105.1.0 完了済み）

## T1: `runes/sap-odata/batch.fav` に `patch` / `change_set` 追加

- [x] 既存の `batch_execute` の後に `public fn patch(path: String, payload: String) -> String` を追加する
- [x] `patch` のスタブ本体は `"PATCH " ++ path` を返す
- [x] スタブである旨の `-- NOTE:` コメントを付ける
- [x] `public fn change_set(sap_client: String, requests: List<String>) -> Result<String, String>` を追加する
- [x] `change_set` のスタブ本体は `Result.ok("change_set: " ++ Int.to_string(List.length(requests)) ++ " operations")` を返す
- [x] スタブである旨の `-- NOTE:` コメントを付ける
- [x] 引数型には `List<String>` 形式（`[]` でなく `<>`）を使用する

## T2: CHANGELOG + `versions/current.md` 更新

- [x] `CHANGELOG.md` の先頭に v105.3.0 エントリを追加する
- [x] Added: `runes/sap-odata/batch.fav` に `public fn patch` / `public fn change_set` 追加を含む
- [x] Added: テスト総数（4,398）を明記する
- [x] `versions/current.md` の進行中バージョン欄を v105.3.0 に更新する

## T3: `driver.rs` に `mod v105300_tests` 追加

- [x] `#[cfg(test)]` を 1 つだけ付与する（二重記述しないこと）
- [x] `mod v105200_tests` の `#[cfg(test)]` 行の直前に挿入する
- [x] `batch_fav_has_change_set`: `include_str!("../../runes/sap-odata/batch.fav")` に `"public fn change_set"` が含まれる
- [x] `batch_fav_has_patch`: `include_str!("../../runes/sap-odata/batch.fav")` に `"public fn patch"` が含まれる
- [x] `use super::*` は不要（`include_str!` のみ使用）

## T4: テスト実行・確認

- [x] `cargo test v105300` で 2/2 PASS を確認する
- [x] `cargo test -- --test-threads=1` で 4,398 passed, 0 failures を確認する
- [x] `cargo test -- --test-threads=8` で 4,398 passed, 0 failures を確認する（並列テスト対応確認）

## T5: 最終 CI チェック

- [x] `cargo clippy --locked -- -D warnings` が pass することを確認する（CI と同じフラグ）
- [x] `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- [x] `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する

---

## コードレビュー指摘と対応

- [MED] `batch.fav`: `patch` → `batch_patch`、`change_set` → `batch_change_set` にリネーム（`batch_get` / `batch_execute` との `batch_` プレフィックス規約に統一）。driver.rs テストのアサーション文字列も連動して更新。

---

## 完了条件

- `cargo test v105300` が 2/2 PASS ✓
- `cargo test -- --test-threads=1` で 4,398 passed, 0 failures ✓
- `CHANGELOG.md` に v105.3.0 エントリが存在する ✓
- `runes/sap-odata/batch.fav` に `public fn change_set` と `public fn patch` が含まれる ✓
- `versions/current.md` が v105.3.0 を指していること ✓
