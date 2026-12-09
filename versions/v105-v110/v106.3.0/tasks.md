# v106.3.0 Tasks — SAP エンティティバリデーター

Date: 2026-09-13
Status: COMPLETE

---

## T0: 事前確認

- [x] `fav/Cargo.toml` の version が `106.0.0` であることを確認する（v106.x スプリント中は v107.0.0 宣言まで更新しないため `106.0.0` のままが正しい）
- [x] `cargo test -- --test-threads=1` で現在のベース数が 4,418 であることを確認する
- [x] `versions/current.md` が v106.2.0 を指していることを確認する
- [x] `fav/tmp/hello.fav` が存在することを確認する

## T1: `runes/sap-odata/validator.fav` 新規作成

- [x] ファイルヘッダーコメント（`-- SAP OData エンティティバリデーター Rune（v106.3.0）`）を含める
- [x] `public fn validator_check_field(field: String, value: String) -> Result<String, String>` を実装する
  - [x] スタブ NOTE コメントを付与する
  - [x] 戻り値: `Result.ok("validated: " ++ field ++ "=" ++ value)`
- [x] `public fn validator_check_category(category: String) -> Result<String, String>` を実装する
  - [x] スタブ NOTE コメントを付与する
  - [x] 戻り値: `Result.ok("category_ok: " ++ category)`

## T2: `CHANGELOG.md` 更新（T3 より前に実施）

- [x] `CHANGELOG.md` の先頭に v106.3.0 エントリを追加する
- [x] Added: `runes/sap-odata/validator.fav`（`validator_check_field` / `validator_check_category`）を含む
- [x] Added: `mod v106300_tests`（2 tests）を含む

## T3: `fav/src/driver.rs` 更新

- [x] `mod v106300_tests` を `mod v106200_tests` の `#[cfg(test)]` 行の直前に挿入する
- [x] `#[cfg(test)]` を 1 つだけ付与する
- [x] `validator_fav_has_validator_check_field`: `validator.fav` に `"public fn validator_check_field"` が含まれる
- [x] `validator_fav_has_validator_check_category`: `validator.fav` に `"public fn validator_check_category"` が含まれる
- [x] `use super::*` は不要（`include_str!` のみ使用）

## T4: テスト実行・確認

- [x] `cargo test v106300` で 2/2 PASS を確認する
- [x] `cargo test -- --test-threads=1` で 4,420 passed, 0 failures を確認する
- [x] `versions/current.md` の「最終更新」「最新安定版」「進行中バージョン」を v106.3.0 に更新する
- [x] `roadmap-v106.1-v107.0.md` の v106.3.0 行を「完了」に更新する
- [x] `roadmap-v105.1-v110.0.md` の v106.3.0 行を「完了」に更新する

## T5: CI チェック

- [x] `cargo clippy --locked -- -D warnings` が pass することを確認する（CI と同じフラグ）
- [x] `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- [x] `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する

---

## コードレビュー指摘と対応

- code-reviewer [MED]: `v106300_tests` が `v102100_tests` の直後で「分断」されているとの指摘 → 実際には `v106300_tests`（73793行）は `v106200_tests`（73808行）の直前に正しく配置されており誤読のため対応不要
- code-reviewer [LOW]: `versions/current.md` の「進行中バージョン」が v106.3.0 のまま → v106.4.0 に更新

---

## 完了条件

- `cargo test v106300` が 2/2 PASS
- `cargo test -- --test-threads=1` で 4,420 passed, 0 failures
- `runes/sap-odata/validator.fav` に `public fn validator_check_field` が存在する
- `runes/sap-odata/validator.fav` に `public fn validator_check_category` が存在する
- `CHANGELOG.md` に v106.3.0 エントリが存在する
- `versions/current.md` が v106.3.0 を指していること
- `roadmap-v106.1-v107.0.md` の v106.3.0 行が「完了」であること
- `cargo clippy --locked -- -D warnings` が pass する
- `./target/debug/fav fmt --check self/compiler.fav` が pass する
- `./target/debug/fav fmt --check self/checker.fav` が pass する
