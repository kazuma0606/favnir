# v108.7.0 Tasks — Playground 更新（SAP サンプルコード）

Date: 2026-09-15
Status: COMPLETE

---

## T0: 事前確認

- [x] `fav/Cargo.toml` の version が `108.0.0` であることを確認する（非宣言バージョンのため Cargo.toml は更新しない）
- [x] `cargo test --bin fav -- --test-threads=1` で現在のベース数が 4,468 であることを確認する
- [x] `versions/current.md` の「最新安定版」が v108.6.0 を指していることを確認する
- [x] `fav/tmp/hello.fav` が存在することを確認する

## T1: 確認のみ

- [x] v108.6.0 完了後の状態が正しいことを確認する（Cargo.toml = 108.0.0、4,468 tests）

## T2: `CHANGELOG.md` 更新（T3 より前に実施）

- [x] 先頭に v108.7.0 エントリを追加する（total: 4,470 tests）

## T3: `fav/src/driver.rs` 更新

- [x] `playground_sap_samples` スタブ関数を `repl_sap_banner` の直後（`mod v108600_tests` の直前）に追加する
  ```rust
  /// v108.7.0: Playground 更新 — SAP サンプルコード一覧を返す（スタブ）
  /// NOTE: v108.7.0 はスタブ実装。後続バージョンで Playground WASM 統合予定。
  pub fn playground_sap_samples() -> Vec<&'static str> {
      vec![
          "Hello SAP",
          "BusinessPartner Fetch",
          "Batch Request",
          "Schema Migration",
      ]
  }
  ```
- [x] `mod v108700_tests` ブロック全体（`#[cfg(test)]` アノテーション行を含む）を `mod v108600_tests` の直前に挿入する
  - `playground_sap_function_defined` テストでは `"Hello SAP"` を検索文字列に使う（関数ボディ内の文字列で自己充足を回避）
  - `playground_sap_has_four_samples` テストでは `samples.len() == 4` を検証する
- [x] `#[cfg(test)]` を 1 つだけ付与する
- [x] `use super::*` は不要（`super::playground_sap_samples` を直接呼び出す）
- [x] 挿入後、`mod v108700_tests` が `mod v108600_tests` の直前に位置していることを確認する

## T4: `site/content/docs/playground/sap-samples.mdx` 新規作成

- [x] `site/content/docs/playground/sap-samples.mdx` を新規作成する（SAP Playground サンプルガイドのスタブページ）

## T5: テスト実行

- [x] `cargo test v108700 --bin fav` で 2/2 PASS を確認する
- [x] `cargo test -j8 -- --test-threads=1` で 4,470 passed, 0 failures を確認する

## T6: ドキュメント更新

- [x] `versions/current.md` の「最終更新」を `v108.7.0` に更新する
- [x] `versions/current.md` の「最新安定版」を v108.7.0 — Playground 更新 — 4,470 tests に更新する
- [x] `versions/current.md` の「進行中バージョン」を v108.8.0 に更新する
- [x] `versions/current.md` の「次に切る版」を v108.8.0 に更新する
- [x] `versions/current.md` のインストールコマンドを `"108.7.0"` に更新する
- [x] `versions/roadmap/roadmap-v108.1-v109.0.md` の v108.7.0 行を「完了」に更新する
- [x] `versions/roadmap/roadmap-v105.1-v110.0.md` の v108.7.0 行を「完了」に更新する

## T7: CI チェック

- [x] `cargo clippy --locked -- -D warnings` が pass することを確認する（CI と同じフラグ）
- [x] `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- [x] `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する

---

## 完了条件

- `playground_sap_samples` 関数が `fav/src/driver.rs` に存在する
- `site/content/docs/playground/sap-samples.mdx` が存在する
- `CHANGELOG.md` に `[v108.7.0]` エントリが存在する
- `cargo test v108700 --bin fav` が 2/2 PASS
- `cargo test -j8 -- --test-threads=1` で 4,470 passed, 0 failures
- `versions/current.md` が v108.7.0 を指していること
- `versions/roadmap/roadmap-v108.1-v109.0.md` の v108.7.0 行が「完了」
- `versions/roadmap/roadmap-v105.1-v110.0.md` の v108.7.0 行が「完了」
- `cargo clippy --locked -- -D warnings` が pass する
- `./target/debug/fav fmt --check self/compiler.fav` が pass する
- `./target/debug/fav fmt --check self/checker.fav` が pass する
