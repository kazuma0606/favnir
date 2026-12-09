# v108.0.0 Tasks — Platform Hardening 1.0 宣言

Date: 2026-09-14
Status: COMPLETE

---

## T0: 事前確認

- [x] `fav/Cargo.toml` の version が `107.0.0` であることを確認する
- [x] `cargo test -- --test-threads=1` で現在のベース数が 4,452 であることを確認する
- [x] `versions/current.md` が v107.9.0 を指していることを確認する
- [x] `fav/tmp/hello.fav` が存在することを確認する
- [x] `runes/sap-odata/circuit_breaker.fav` が存在することを確認する
- [x] `runes/sap-odata/pool.fav` が存在することを確認する
- [x] `runes/sap-odata/rate_limiter.fav` が存在することを確認する
- [x] `fav/src/ast.rs` に `RetryPolicy` が存在することを確認する

## T1: `fav/Cargo.toml` バージョン更新

- [x] `version = "107.0.0"` → `version = "108.0.0"` に変更する

## T2: `MILESTONE.md` 更新（T3 より前に実施）

- [x] 最新エントリの直前に v108.0.0 / Platform Hardening 1.0 宣言エントリを追加する

## T3: `CHANGELOG.md` 更新（T4 より前に実施）

- [x] 先頭に v108.0.0 エントリを追加する（total: 4,456 tests）

## T4: `fav/src/driver.rs` 更新

- [x] `mod v107900_tests` ブロック全体（`#[cfg(test)]` アノテーション行を含む）の直前に `mod v108000_tests` を挿入する（4 tests）
- [x] `#[cfg(test)]` を 1 つだけ付与する
- [x] `use super::*` は不要（`include_str!` のみ使用）
- [x] 挿入後、`mod v108000_tests` が `mod v107900_tests` の直前に位置していることを確認する
- [x] 既存の `cargo_toml_version_is_XXX` テスト（全件）の `"107.0.0"` を `"108.0.0"` に `replace_all: true` で一括更新する（72 件 + content.contains パターン 5 件 = 計 77 件）

## T5: テスト実行

- [x] `cargo test v108000 --bin fav` で 4/4 PASS を確認する
- [x] `cargo clean` を実施する（target/ 9.6GiB 削除）
- [x] `cargo clean` 後に `fav/tmp/hello.fav` が存在することを確認する（存在 OK）
- [x] `cargo test -j8 -- --test-threads=1` で 4,456 passed, 0 failures を確認する（クリーンビルド後）

## T6: ドキュメント更新

- [x] `versions/current.md` の「最終更新」を `v108.0.0` に更新する
- [x] `versions/current.md` の「最新安定版」を v108.0.0 — Platform Hardening 1.0 宣言 — 4,456 tests に更新する
- [x] `versions/current.md` の「進行中バージョン」を v108.1.0 に更新する
- [x] `versions/roadmap/roadmap-v107.1-v108.0.md` の Status を「完了」に更新する
- [x] `versions/roadmap/roadmap-v105.1-v110.0.md` の v108.0.0 行を「完了」に更新する

## T7: CI チェック

- [x] `cargo clippy --locked -- -D warnings` が pass することを確認する（CI と同じフラグ）
- [x] `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- [x] `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する

---

## 完了条件

- `fav/Cargo.toml` の version が `108.0.0` である ✅
- `CHANGELOG.md` に `[v108.0.0]` エントリが存在する ✅
- `MILESTONE.md` に `Platform Hardening 1.0` が存在する ✅
- `fav/src/driver.rs` に `mod v108000_tests` が存在し、4 tests が PASS する ✅
- `fav/src/ast.rs` に `RetryPolicy` が存在する ✅
- `runes/sap-odata/circuit_breaker.fav` が存在する ✅
- `runes/sap-odata/pool.fav` が存在する ✅
- `runes/sap-odata/rate_limiter.fav` が存在する ✅
- `cargo clean` 後に `cargo test -- --test-threads=1` で 4,456 passed, 0 failures ✅
- `versions/current.md` が v108.0.0 を指していること ✅
- `roadmap-v107.1-v108.0.md` の Status が「完了」 ✅
- `roadmap-v105.1-v110.0.md` の v108.0.0 行が「完了」 ✅
- `cargo clippy --locked -- -D warnings` が pass する ✅
- `./target/debug/fav fmt --check self/compiler.fav` が pass する ✅
- `./target/debug/fav fmt --check self/checker.fav` が pass する ✅

## 実装メモ

- `cargo_toml_version_is_XXX` の一括更新: 2 パターン存在
  1. `content.contains("107.0.0")` — 5 件（`replace_all` で `content.contains("108.0.0")` に更新）
  2. `toml.contains("version = \"107.0.0\"")` — 72 件（`replace_all` で `version = \"108.0.0\"` に更新）
  最初のパスで 72 件の漏れが生じ、`cargo test` でまとめて検出・修正した
- `cargo clean` で target/ 9.6GiB を削除（クリーンビルド 約 2 分）
