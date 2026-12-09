# v105.2.0 Tasks — Deep Insert Rune

Date: 2026-09-12
Status: COMPLETE

---

## T0: 事前確認

- [x] `fav/Cargo.toml` の version が `105.0.0` であることを確認する
- [x] `fav/src/driver.rs` に `mod v105100_tests` が存在することを確認する
- [x] `cargo test -- --test-threads=1` で現在のベース数が 4,394 であることを確認する
- [x] `versions/current.md` が v105.0.0 を指していることを確認する
- [x] `fav/tmp/hello.fav` が存在することを確認する
- [x] `runes/sap-odata/batch.fav` に `public fn batch_execute` が存在することを確認する（v105.1.0 で `execute` から `batch_execute` に改名済み）

## T1: `runes/sap-odata/deep_insert.fav` 作成

- [x] `runes/sap-odata/deep_insert.fav` を新規作成する
- [x] `public fn post(sap_client: String, entity_set: String, payload: String) -> Result<String, String>` を実装する
- [x] スタブである旨の `-- NOTE:` コメントを付ける（v105.2.0 はスタブ、v105.3.0 で実 HTTP POST に昇格予定）
- [x] 引数型には `List<T>` 形式（`[]` でなく `<>`）を使用する

## T2: CHANGELOG + `versions/current.md` 更新

- [x] `CHANGELOG.md` の先頭に v105.2.0 エントリを追加する
- [x] Added: `runes/sap-odata/deep_insert.fav` 新規作成（`public fn post`）を含む
- [x] Added: テスト総数（4,396）を明記する
- [x] `versions/current.md` の「前バージョン」欄を v105.1.0 に更新する

## T3: `driver.rs` に `mod v105200_tests` 追加

- [x] `#[cfg(test)]` を 1 つだけ付与する（二重記述しないこと）
- [x] `mod v105100_tests` の `#[cfg(test)]` 行の直前に挿入する
- [x] `deep_insert_fav_exists`: `include_str!("../../runes/sap-odata/deep_insert.fav")` に `"deep_insert"` が含まれる
- [x] `deep_insert_fav_has_post`: `include_str!("../../runes/sap-odata/deep_insert.fav")` に `"public fn post"` が含まれる
- [x] `use super::*` は不要（`include_str!` のみ使用）

## T4: テスト実行・確認

- [x] `cargo test v105200` で 2/2 PASS を確認する
- [x] `cargo test -- --test-threads=1` で 4,396 passed, 0 failures を確認する
- [x] `cargo test -- --test-threads=8` で 4,396 passed, 0 failures を確認する（並列テスト対応確認）

## T5: 最終 CI チェック

- [x] `cargo clippy --locked -- -D warnings` が pass することを確認する（CI と同じフラグ）
- [x] `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- [x] `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する

---

## コードレビュー指摘と対応

- [LOW] `deep_insert.fav`: line 4 のコメント（`-- ネストしたエンティティを 1 回の POST で作成する`）が line 2 と内容重複 → 削除して解消

---

## 完了条件

- `cargo test v105200` が 2/2 PASS ✓
- `cargo test -- --test-threads=1` で 4,396 passed, 0 failures ✓
- `CHANGELOG.md` に v105.2.0 エントリが存在する ✓
- `runes/sap-odata/deep_insert.fav` が存在し `public fn post` を含む ✓
