# v106.4.0 Tasks — `fold` / `scan` / `window` パイプライン演算子

Date: 2026-09-13
Status: COMPLETE

---

## T0: 事前確認

- [x] `fav/Cargo.toml` の version が `106.0.0` であることを確認する（v106.x スプリント中は v107.0.0 宣言まで更新しないため `106.0.0` のままが正しい）
- [x] `cargo test -- --test-threads=1` で現在のベース数が 4,420 であることを確認する
- [x] `versions/current.md` が v106.3.0 を指していることを確認する
- [x] `fav/tmp/hello.fav` が存在することを確認する

## T1: `runes/sap-odata/pipeline.fav` 新規作成

- [x] ファイルヘッダーコメント（`-- SAP OData パイプライン演算子 Rune（v106.4.0）`）を含める
- [x] `public fn pipeline_fold(items: String, initial: String) -> String` を実装する
  - [x] スタブ NOTE コメントを付与する
  - [x] 戻り値: `"fold(" ++ items ++ ", init=" ++ initial ++ ")"`
- [x] `public fn pipeline_window(items: String, size: Int) -> String` を実装する
  - [x] スタブ NOTE コメントを付与する
  - [x] 戻り値: `"window(" ++ items ++ ", size=" ++ Int.to_string(size) ++ ")"`

## T2: `CHANGELOG.md` 更新（T3 より前に実施）

- [x] `CHANGELOG.md` の先頭に v106.4.0 エントリを追加する
- [x] Added: `runes/sap-odata/pipeline.fav`（`pipeline_fold` / `pipeline_window`）を含む
- [x] Added: `mod v106400_tests`（2 tests）を含む

## T3: `fav/src/driver.rs` 更新

- [x] `mod v106400_tests` を `mod v106300_tests` の `#[cfg(test)]` 行の直前に挿入する
- [x] `#[cfg(test)]` を 1 つだけ付与する
- [x] `pipeline_fav_has_pipeline_fold`: `pipeline.fav` に `"public fn pipeline_fold"` が含まれる
- [x] `pipeline_fav_has_pipeline_window`: `pipeline.fav` に `"public fn pipeline_window"` が含まれる
- [x] `use super::*` は不要（`include_str!` のみ使用）

## T4: テスト実行・ドキュメント更新

- [x] `cargo test v106400` で 2/2 PASS を確認する
- [x] `cargo test -- --test-threads=1` で 4,422 passed, 0 failures を確認する
- [x] `versions/current.md` の「最終更新」「最新安定版」「進行中バージョン」を v106.4.0 に更新する
- [x] `roadmap-v106.1-v107.0.md` の v106.4.0 行を「完了」に更新する
- [x] `roadmap-v105.1-v110.0.md` の v106.4.0 行を「完了」に更新する

## T5: CI チェック

- [x] `cargo clippy --locked -- -D warnings` が pass することを確認する（CI と同じフラグ）
- [x] `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- [x] `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する

---

## コードレビュー指摘と対応

- code-reviewer [LOW]: CHANGELOG タイトルに実装していない `scan` が含まれており誤解を招く → `"fold` / `window` パイプライン演算子（スタブ）"` に修正
- code-reviewer [LOW]: `versions/current.md` の `cargo install fav --version "106.0.0"` が古いとの指摘 → スプリント版は crates.io 非公開のため宣言バージョン `106.0.0` を指すのが正しい設計。対応不要

---

## 完了条件

- `cargo test v106400` が 2/2 PASS
- `cargo test -- --test-threads=1` で 4,422 passed, 0 failures
- `runes/sap-odata/pipeline.fav` に `public fn pipeline_fold` が存在する
- `runes/sap-odata/pipeline.fav` に `public fn pipeline_window` が存在する
- `CHANGELOG.md` に v106.4.0 エントリが存在する
- `versions/current.md` が v106.4.0 を指していること
- `roadmap-v106.1-v107.0.md` の v106.4.0 行が「完了」であること
- `roadmap-v105.1-v110.0.md` の v106.4.0 行が「完了」であること
- `cargo clippy --locked -- -D warnings` が pass する
- `./target/debug/fav fmt --check self/compiler.fav` が pass する
- `./target/debug/fav fmt --check self/checker.fav` が pass する
