# v108.9.0 Tasks — コードフリーズ・最終確認

Date: 2026-09-15
Status: COMPLETE

---

## T0: 事前確認

- [x] `fav/Cargo.toml` の version が `108.0.0` であることを確認する（非宣言バージョンのため Cargo.toml は更新しない）
- [x] `cargo test --bin fav -- --test-threads=1` で現在のベース数が 4,472 であることを確認する
- [x] `versions/current.md` の「最新安定版」が v108.8.0 を指していることを確認する
- [x] `fav/tmp/hello.fav` が存在することを確認する

## T1: 確認のみ（v108.8.0 成果物の存在確認）

> T0 はビルド環境の基本状態確認、T1 は v108.8.0 で生成された成果物の存在確認。

- [x] v108.8.0 完了後の状態が正しいことを確認する（Cargo.toml = 108.0.0、4,472 tests）
- [x] `infra/e2e-demo/sap-odata/scripts/run-mini-smoke.sh` が存在することを確認する
- [x] `site/content/docs/playground/sap-samples.mdx` が存在することを確認する
- [x] v108.1〜v108.8 の全 `mod vXXXXX_tests` に `#[cfg(test)]` が付与されていることを確認する
  - 対象: v108100_tests〜v108800_tests の各モジュール先頭行

## T2: `CHANGELOG.md` 更新（T3 より前に実施）

- [x] 先頭に v108.9.0 エントリを追加する（total: 4,474 tests）

## T3: `fav/src/driver.rs` 更新

- [x] `code_freeze_checkpoint` スタブ関数を `mini_smoke_script_path` の直後（`mod v108800_tests` の直前）に追加する
  ```rust
  /// v108.9.0: コードフリーズ・最終確認 — スプリント完了チェックポイントを返す（スタブ）
  /// NOTE: v108.9.0 はスタブ実装。v109.0.0 宣言準備のためのコードフリーズバージョン。
  pub fn code_freeze_checkpoint() -> &'static str {
      "v108-sprint-complete"
  }
  ```
- [x] `mod v108900_tests` ブロック全体（`#[cfg(test)]` アノテーション行を含む）を `mod v108800_tests` の直前に挿入する
  - `code_freeze_sprint_complete` テストでは `assert_eq!(checkpoint, "v108-sprint-complete")` で完全一致を検証する
  - `sprint_artifacts_exist` テストでは `run-mini-smoke.sh` と `sap-samples.mdx` の存在を確認する（パスは `../infra/...` / `../site/...`）
- [x] `#[cfg(test)]` を 1 つだけ付与する
- [x] `use super::*` は不要（`super::code_freeze_checkpoint` を直接呼び出す）
- [x] 挿入後、`mod v108900_tests` が `mod v108800_tests` の直前に位置していることを確認する

## T4: テスト実行

- [x] `cargo test v108900 --bin fav` で 2/2 PASS を確認する
- [x] `cargo test -j8 -- --test-threads=1` で 4,474 passed, 0 failures を確認する

## T5: ドキュメント更新

- [x] `versions/current.md` の「最終更新」を `v108.9.0` に更新する
- [x] `versions/current.md` の「最新安定版」を v108.9.0 — コードフリーズ・最終確認 — 4,474 tests に更新する
- [x] `versions/current.md` の「進行中バージョン」を v109.0.0 に更新する
- [x] `versions/current.md` の「次に切る版」を v109.0.0 に更新する
- [x] `versions/current.md` のインストールコマンドを `"108.9.0"` に更新する
- [x] `versions/roadmap/roadmap-v108.1-v109.0.md` の v108.9.0 行を「完了」に更新する
- [x] `versions/roadmap/roadmap-v105.1-v110.0.md` の v108.9.0 行を「完了」に更新する

## T6: CI チェック

- [x] `cargo clippy --locked -- -D warnings` が pass することを確認する（CI と同じフラグ）
- [x] `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- [x] `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する

---

## 完了条件

- `code_freeze_checkpoint` 関数が `fav/src/driver.rs` に存在する
- `CHANGELOG.md` に `[v108.9.0]` エントリが存在する
- `cargo test v108900 --bin fav` が 2/2 PASS
- `cargo test -j8 -- --test-threads=1` で 4,474 passed, 0 failures
- `versions/current.md` が v108.9.0 を指していること
- `versions/roadmap/roadmap-v108.1-v109.0.md` の v108.9.0 行が「完了」
- `versions/roadmap/roadmap-v105.1-v110.0.md` の v108.9.0 行が「完了」
- `cargo clippy --locked -- -D warnings` が pass する
- `./target/debug/fav fmt --check self/compiler.fav` が pass する
- `./target/debug/fav fmt --check self/checker.fav` が pass する
