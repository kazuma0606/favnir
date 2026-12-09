# v108.5.0 Tasks — エラーメッセージ強化

Date: 2026-09-15
Status: COMPLETE

---

## T0: 事前確認

- [x] `fav/Cargo.toml` の version が `108.0.0` であることを確認する（非宣言バージョンのため Cargo.toml は更新しない）
- [x] `cargo test --bin fav -- --test-threads=1` で現在のベース数が 4,464 であることを確認する
- [x] `versions/current.md` の「最新安定版」が v108.4.0 を指していることを確認する
- [x] `fav/tmp/hello.fav` が存在することを確認する

## T1: 確認のみ（新規 .fav ファイルなし）

- [x] v108.4.0 完了後の状態が正しいことを確認する（Cargo.toml = 108.0.0、4,464 tests）
- [x] site/ MDX 更新は不要（スタブ実装のため。後続バージョンで本統合時に追加予定）

## T2: `CHANGELOG.md` 更新（T3 より前に実施）

- [x] 先頭に v108.5.0 エントリを追加する（total: 4,466 tests）

## T3: `fav/src/driver.rs` 更新

- [x] `error_message_hint` スタブ関数を `doctor_v2_check_items` の直後（`mod v108400_tests` の直前）に追加する
- [x] `mod v108500_tests` ブロック全体（`#[cfg(test)]` アノテーション行を含む）を `mod v108400_tests` の直前に挿入する
  - `error_message_hint_function_defined` テストでは `"pub fn error_message_hint"` を検索文字列に使う
  - `error_message_hint_sap_401` テストでは `error_message_hint(401)` が `"Bearer"` を含むことを検証する
- [x] `#[cfg(test)]` を 1 つだけ付与する
- [x] `use super::*` は不要（`super::error_message_hint` を直接呼び出す）
- [x] 挿入後、`mod v108500_tests` が `mod v108400_tests` の直前に位置していることを確認する

## T4: テスト実行

- [x] `cargo test v108500 --bin fav` で 2/2 PASS を確認する
- [x] `cargo test -j8 -- --test-threads=1` で 4,466 passed, 0 failures を確認する

## T5: ドキュメント更新

- [x] `versions/current.md` の「最終更新」を `v108.5.0` に更新する
- [x] `versions/current.md` の「最新安定版」を v108.5.0 — エラーメッセージ強化 — 4,466 tests に更新する
- [x] `versions/current.md` の「進行中バージョン」を v108.6.0 に更新する
- [x] `versions/current.md` の「次に切る版」を v108.6.0 に更新する
- [x] `versions/current.md` のインストールコマンドを `"108.5.0"` に更新する
- [x] `versions/roadmap/roadmap-v108.1-v109.0.md` の v108.5.0 行を「完了」に更新する
- [x] `versions/roadmap/roadmap-v105.1-v110.0.md` の v108.5.0 行を「完了」に更新する

## T6: CI チェック

- [x] `cargo clippy --locked -- -D warnings` が pass することを確認する（CI と同じフラグ）
- [x] `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- [x] `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する

---

## 完了条件

- `error_message_hint` 関数が `fav/src/driver.rs` に存在する ✅
- `CHANGELOG.md` に `[v108.5.0]` エントリが存在する ✅
- `cargo test v108500 --bin fav` が 2/2 PASS ✅
- `cargo test -j8 -- --test-threads=1` で 4,466 passed, 0 failures ✅
- `versions/current.md` が v108.5.0 を指していること ✅
- `versions/roadmap/roadmap-v108.1-v109.0.md` の v108.5.0 行が「完了」 ✅
- `versions/roadmap/roadmap-v105.1-v110.0.md` の v108.5.0 行が「完了」 ✅
- `cargo clippy --locked -- -D warnings` が pass する ✅
- `./target/debug/fav fmt --check self/compiler.fav` が pass する ✅
- `./target/debug/fav fmt --check self/checker.fav` が pass する ✅
