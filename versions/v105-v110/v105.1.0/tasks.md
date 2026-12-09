# v105.1.0 Tasks — driver.rs 技術的負債解消 + `$batch` リクエスト Rune

Date: 2026-09-11
Status: COMPLETE

---

## T0: 事前確認

- [x] `fav/Cargo.toml` の version が `105.0.0` であることを確認する
- [x] `fav/src/driver.rs` に `mod v105000_tests` が存在することを確認する
- [x] `cargo test -- --test-threads=1` で現在のベース数が 4,392 であることを確認する
- [x] `versions/current.md` が v105.0.0 を指していることを確認する
- [x] `fav/tmp/hello.fav` が存在することを確認する

## T1: 技術的負債解消確認（v105.0.0 コードレビュー対応済み）

- [x] `driver.rs` の以下 15 モジュールに `#[cfg(test)]` が付与されていることを確認する
  - `mod v100100_tests` / `mod v100200_tests` / `mod v100300_tests` / `mod v100400_tests`
  - `mod v100500_tests` / `mod v100600_tests` / `mod v100700_tests` / `mod v100800_tests`
  - `mod v100900_tests` / `mod v101000_tests` / `mod v101100_tests` / `mod v101200_tests`
  - `mod v101300_tests` / `mod v101400_tests` / `mod v104000_tests`
- [x] `cargo_toml_version_is_XXX` テストのアサーションメッセージが全件 `"Cargo.toml must be 105.0.0"` であることを確認する（旧バージョン番号が残っていないこと）
- [x] `v100000_tests` の `changelog_has_v100_0_0` / `milestone_has_sap_platform` / `readme_mentions_sap_platform` が `include_str!("../../CHANGELOG.md")` / `include_str!("../../MILESTONE.md")` / `include_str!("../../README.md")` を使用していることを確認する（`fav/src/` 起点の `../../` パスであること）
- [x] `cargo test -- --test-threads=8` で 4,392 passed, 0 failures を確認する（並列テスト対応確認）

## T2: `runes/sap-odata/batch.fav` 作成

- [x] `runes/sap-odata/batch.fav` を新規作成する
- [x] `public fn batch_get(path: String) -> String` を実装する
- [x] `public fn execute(sap_client: String, requests: List[String]) -> Result<String, String>` を実装する

## T3: CHANGELOG 更新

- [x] `CHANGELOG.md` の先頭に v105.1.0 エントリを追加する
- [x] Added: `runes/sap-odata/batch.fav` 新規作成（`batch_get` / `execute`）を含む
- [x] Fixed: 技術的負債解消（`#[cfg(test)]` 追加・アサーションメッセージ統一・`include_str!` 変換）を含む

## T4: `driver.rs` に `mod v105100_tests` 追加

- [x] `#[cfg(test)]` を 1 つだけ付与する（二重記述しないこと）
- [x] `mod v105000_tests` の `#[cfg(test)]` 行の直前に挿入する
- [x] `batch_fav_has_execute`: `include_str!("../../runes/sap-odata/batch.fav")` に `"public fn execute"` が含まれる
- [x] `batch_fav_has_batch_get`: `include_str!("../../runes/sap-odata/batch.fav")` に `"public fn batch_get"` が含まれる
- [x] `use super::*` は不要（`include_str!` のみ使用）

## T5: テスト実行・確認

- [x] `cargo test v105100` で 2/2 PASS を確認する
- [x] `cargo test -- --test-threads=1` で 4,394 passed, 0 failures を確認する
- [x] `cargo test -- --test-threads=8` で 4,394 passed, 0 failures を確認する（並列テスト対応確認）

## T6: 最終 CI チェック

- [x] `cargo clippy --locked -- -D warnings` が pass することを確認する（CI と同じフラグ）
- [x] `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- [x] `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する

---

## コードレビュー指摘と対応

- [HIGH] `batch.fav`: `List[String]` → `List<String>` に修正（Favnir 標準構文）
- [MED] `batch.fav`: `execute` → `batch_execute` に改名（`batch_` プレフィックス規約に統一）、driver.rs テストアサーションも更新
- [LOW] `batch.fav`: `batch_get` / `batch_execute` にスタブである旨の `-- NOTE:` コメントを追加
- [LOW] `CHANGELOG.md`: Added セクションにテスト総数（4,394）を明記

---

## 完了条件

- `cargo test v105100` が 2/2 PASS ✓
- `cargo test -- --test-threads=1` で 4,394 passed, 0 failures ✓
- `CHANGELOG.md` に v105.1.0 エントリが存在する ✓
- `runes/sap-odata/batch.fav` が存在し `public fn execute` と `public fn batch_get` を含む ✓
- `driver.rs` の全 test モジュールに `#[cfg(test)]` が付与されている ✓
