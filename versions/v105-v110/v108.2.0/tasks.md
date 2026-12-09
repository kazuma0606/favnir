# v108.2.0 Tasks — LSP v3: Semantic Tokens

Date: 2026-09-14
Status: COMPLETE

---

## T0: 事前確認

- [x] `fav/Cargo.toml` の version が `108.0.0` であることを確認する（非宣言バージョンのため Cargo.toml は更新しない）
- [x] `cargo test -- --test-threads=1` で現在のベース数が 4,458 であることを確認する
- [x] `versions/current.md` の「最新安定版」が v108.1.0 を指していることを確認する
- [x] `fav/tmp/hello.fav` が存在することを確認する

## T1: 確認のみ（新規 .fav ファイルなし）

- [x] v108.1.0 完了後の状態が正しいことを確認する（Cargo.toml = 108.0.0、4,458 tests）
- [x] site/ MDX 更新は不要（スタブ実装のため。後続バージョンで LSP 本実装時に追加予定）

## T2: `CHANGELOG.md` 更新（T3 より前に実施）

- [x] 先頭に v108.2.0 エントリを追加する（total: 4,460 tests）

## T3: `fav/src/driver.rs` 更新

- [x] `lsp_semantic_token_kind` スタブ関数を `lsp_inlay_hint_label` の直後（`mod v108100_tests` の直前）に追加する
- [x] `mod v108200_tests` ブロック全体（`#[cfg(test)]` アノテーション行を含む）を `mod v108100_tests` の直前に挿入する
- [x] `#[cfg(test)]` を 1 つだけ付与する
- [x] `use super::*` は不要（`super::lsp_semantic_token_kind` を直接呼び出す）
- [x] 挿入後、`mod v108200_tests` が `mod v108100_tests` の直前に位置していることを確認する

## T4: テスト実行

- [x] `cargo test v108200 --bin fav` で 2/2 PASS を確認する
- [x] `cargo test -j8 -- --test-threads=1` で 4,460 passed, 0 failures を確認する

## T5: ドキュメント更新

- [x] `versions/current.md` の「最終更新」を `v108.2.0` に更新する
- [x] `versions/current.md` の「最新安定版」を v108.2.0 — LSP v3: Semantic Tokens — 4,460 tests に更新する
- [x] `versions/current.md` の「進行中バージョン」を v108.3.0 に更新する
- [x] `versions/roadmap/roadmap-v108.1-v109.0.md` の v108.2.0 行を「完了」に更新する
- [x] `versions/roadmap/roadmap-v105.1-v110.0.md` の v108.2.0 行を「完了」に更新する

## T6: CI チェック

- [x] `cargo clippy --locked -- -D warnings` が pass することを確認する（CI と同じフラグ）
- [x] `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- [x] `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する

---

## 完了条件

- `lsp_semantic_token_kind` 関数が `fav/src/driver.rs` に存在する ✅
- `CHANGELOG.md` に `[v108.2.0]` エントリが存在する ✅
- `cargo test v108200 --bin fav` が 2/2 PASS ✅
- `cargo test -j8 -- --test-threads=1` で 4,460 passed, 0 failures ✅
- `versions/current.md` が v108.2.0 を指していること ✅
- `versions/roadmap/roadmap-v108.1-v109.0.md` の v108.2.0 行が「完了」 ✅
- `versions/roadmap/roadmap-v105.1-v110.0.md` の v108.2.0 行が「完了」 ✅
- `cargo clippy --locked -- -D warnings` が pass する ✅
- `./target/debug/fav fmt --check self/compiler.fav` が pass する ✅
- `./target/debug/fav fmt --check self/checker.fav` が pass する ✅
