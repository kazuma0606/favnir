# v106.7.0 Tasks — `derive` マクロ（宣言的トレイト導出・スタブ）

Date: 2026-09-13
Status: COMPLETE

---

## T0: 事前確認

- [x] `fav/Cargo.toml` の version が `106.0.0` であることを確認する（v106.x スプリント中は v107.0.0 宣言まで更新しないため `106.0.0` のままが正しい）
- [x] `cargo test -- --test-threads=1` で現在のベース数が 4,424 であることを確認する（v106.6.0 スキップのため v106.5.0 完了時点）
- [x] `versions/current.md` が v106.5.0 を指していることを確認する（v106.6.0 はスキップ）
- [x] `fav/tmp/hello.fav` が存在することを確認する

## T1: `runes/sap-odata/derive.fav` 新規作成

- [x] ファイルヘッダーコメント（`-- SAP OData derive マクロ Rune（v106.7.0）`）を含める
- [x] `public fn derive_generate(ty_name: String, traits: String) -> String` を実装する
  - [x] スタブ NOTE コメントを付与する
  - [x] 戻り値: `"derive(" ++ traits ++ ") for " ++ ty_name`
- [x] `public fn derive_traits(ty_name: String) -> String` を実装する
  - [x] スタブ NOTE コメントを付与する
  - [x] 戻り値: `ty_name ++ ": [Eq, Hash, Serialize, Deserialize]"`

## T2: `CHANGELOG.md` 更新（T3 より前に実施）

- [x] `CHANGELOG.md` の先頭に v106.7.0 エントリを追加する
- [x] Added: `runes/sap-odata/derive.fav`（`derive_generate` / `derive_traits`）を含む
- [x] Added: `mod v106700_tests`（2 tests）を含む

## T3: `fav/src/driver.rs` 更新

- [x] `mod v106700_tests` を `mod v106500_tests` の `#[cfg(test)]` 行の直前に挿入する
- [x] `#[cfg(test)]` を 1 つだけ付与する
- [x] `derive_fav_has_derive_generate`: `derive.fav` に `"public fn derive_generate"` が含まれる
- [x] `derive_fav_has_derive_traits`: `derive.fav` に `"public fn derive_traits"` が含まれる
- [x] `use super::*` は不要（`include_str!` のみ使用）

## T4: テスト実行・ドキュメント更新

- [x] `cargo test v106700` で 2/2 PASS を確認する
- [x] `cargo test -- --test-threads=1` で 4,426 passed, 0 failures を確認する
- [x] `versions/current.md` の「最終更新」「最新安定版」「進行中バージョン」を v106.7.0 に更新する
- [x] `roadmap-v106.1-v107.0.md` の v106.7.0 行を「完了」に更新する
- [x] `roadmap-v105.1-v110.0.md` の v106.7.0 行を「完了」に更新する

## T5: CI チェック

- [x] `cargo clippy --locked -- -D warnings` が pass することを確認する（CI と同じフラグ）
- [x] `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- [x] `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する

---

## コードレビュー指摘と対応

- code-reviewer [LOW]: `current.md` の `cargo install fav --version "106.0.0"` が古いとの指摘 → スプリント版（v106.1〜v106.9）は crates.io 非公開のため宣言バージョン `106.0.0` を指すのが正しい設計。対応不要

---

## 完了条件

- `cargo test v106700` が 2/2 PASS
- `cargo test -- --test-threads=1` で 4,426 passed, 0 failures
- `runes/sap-odata/derive.fav` に `public fn derive_generate` が存在する
- `runes/sap-odata/derive.fav` に `public fn derive_traits` が存在する
- `CHANGELOG.md` に v106.7.0 エントリが存在する
- `versions/current.md` が v106.7.0 を指していること
- `roadmap-v106.1-v107.0.md` の v106.7.0 行が「完了」であること
- `roadmap-v105.1-v110.0.md` の v106.7.0 行が「完了」であること
- `cargo clippy --locked -- -D warnings` が pass する
- `./target/debug/fav fmt --check self/compiler.fav` が pass する
- `./target/debug/fav fmt --check self/checker.fav` が pass する
