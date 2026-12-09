# v106.1.0 Tasks — 型安全 OData フィルター

Date: 2026-09-13
Status: COMPLETE

---

## T0: 事前確認

- [x] `fav/Cargo.toml` の version が `106.0.0` であることを確認する
- [x] `cargo test -- --test-threads=1` で現在のベース数が 4,414 であることを確認する
- [x] `versions/current.md` が v106.0.0 を指していることを確認する
- [x] `fav/tmp/hello.fav` が存在することを確認する

## T1: `runes/sap-odata/filter.fav` 新規作成

- [x] ファイルヘッダーコメント（`-- SAP OData 型安全フィルター Rune（v106.1.0）`）を含める
- [x] `public fn filter_typed(field: String, op: String, value: String) -> String` を実装する
  - [x] スタブ NOTE コメントを付与する
  - [x] 戻り値: `field ++ " " ++ op ++ " " ++ value`
- [x] `public fn filter_compile(expr: String) -> Result<String, String>` を実装する
  - [x] スタブ NOTE コメントを付与する
  - [x] 戻り値: `Result.ok("$filter=" ++ expr)`

## T2: `CHANGELOG.md` 更新（T3 より前に実施）

- [x] `CHANGELOG.md` の先頭に v106.1.0 エントリを追加する
- [x] Added: `runes/sap-odata/filter.fav`（`filter_typed` / `filter_compile`）を含む
- [x] Added: `mod v106100_tests`（2 tests）を含む

## T3: `fav/src/driver.rs` 更新

- [x] `mod v106100_tests` を `mod v106000_tests` の `#[cfg(test)]` 行の直前に挿入する
- [x] `#[cfg(test)]` を 1 つだけ付与する
- [x] `filter_fav_has_filter_typed`: `filter.fav` に `"public fn filter_typed"` が含まれる
- [x] `filter_fav_has_filter_compile`: `filter.fav` に `"public fn filter_compile"` が含まれる
- [x] `use super::*` は不要（`include_str!` のみ使用）

## T4: テスト実行・確認

- [x] `cargo test v106100` で 2/2 PASS を確認する
- [x] `cargo test -- --test-threads=1` で 4,416 passed, 0 failures を確認する

## T5: CI チェック

- [x] `cargo clippy --locked -- -D warnings` が pass することを確認する（CI と同じフラグ）
- [x] `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- [x] `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する

---

## コードレビュー指摘と対応

- code-reviewer [MED]: `versions/current.md` の「最終更新」が v106.0.0 のまま → `v106.1.0` に更新、「最新安定版」も `v106.1.0 — 4,416 tests` に更新
- code-reviewer [MED]: `roadmap-v106.1-v107.0.md` の v106.1.0 行が「未着手」のまま → 「完了」に更新
- code-reviewer [MED]: `roadmap-v105.1-v110.0.md` の v106.1.0 行が「未着手」のまま → 「完了」に更新

---

## 完了条件

- `cargo test v106100` が 2/2 PASS
- `cargo test -- --test-threads=1` で 4,416 passed, 0 failures
- `runes/sap-odata/filter.fav` に `public fn filter_typed` が存在する
- `runes/sap-odata/filter.fav` に `public fn filter_compile` が存在する
- `CHANGELOG.md` に v106.1.0 エントリが存在する
- `cargo clippy --locked -- -D warnings` が pass する
- `./target/debug/fav fmt --check self/compiler.fav` が pass する
- `./target/debug/fav fmt --check self/checker.fav` が pass する
