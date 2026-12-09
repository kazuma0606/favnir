# v108.8.0 Tasks — ミニスモーク（初の動的検証）

Date: 2026-09-15
Status: COMPLETE

---

## T0: 事前確認

- [x] `fav/Cargo.toml` の version が `108.0.0` であることを確認する（非宣言バージョンのため Cargo.toml は更新しない）
- [x] `cargo test --bin fav -- --test-threads=1` で現在のベース数が 4,470 であることを確認する
- [x] `versions/current.md` の「最新安定版」が v108.7.0 を指していることを確認する
- [x] `fav/tmp/hello.fav` が存在することを確認する

## T1: 確認のみ

- [x] v108.7.0 完了後の状態が正しいことを確認する（Cargo.toml = 108.0.0、4,470 tests）

## T2: `CHANGELOG.md` 更新（T3 より前に実施）

- [x] 先頭に v108.8.0 エントリを追加する（total: 4,472 tests）

## T3: `fav/src/driver.rs` 更新

- [x] `mini_smoke_script_path` スタブ関数を `playground_sap_samples` の直後（`mod v108700_tests` の直前）に追加する
  ```rust
  /// v108.8.0: ミニスモーク — SAP mini smoke テストスクリプトのパスを返す（スタブ）
  /// NOTE: v108.8.0 はスタブ実装。後続バージョンで `fav run` 動的実行と統合予定。
  pub fn mini_smoke_script_path() -> &'static str {
      "infra/e2e-demo/sap-odata/scripts/run-mini-smoke.sh"
  }
  ```
- [x] `mod v108800_tests` ブロック全体（`#[cfg(test)]` アノテーション行を含む）を `mod v108700_tests` の直前に挿入する
  - `mini_smoke_script_exists` テストでは `std::path::Path::new("../infra/e2e-demo/sap-odata/scripts/run-mini-smoke.sh").exists()` を確認する
  - `mini_smoke_script_path_correct` テストでは `assert_eq!(path, "infra/e2e-demo/sap-odata/scripts/run-mini-smoke.sh")` で完全一致を検証する
- [x] `#[cfg(test)]` を 1 つだけ付与する
- [x] `use super::*` は不要（`super::mini_smoke_script_path` を直接呼び出す）
- [x] 挿入後、`mod v108800_tests` が `mod v108700_tests` の直前に位置していることを確認する

## T4: `infra/e2e-demo/sap-odata/scripts/run-mini-smoke.sh` 新規作成

- [x] `infra/e2e-demo/sap-odata/scripts/run-mini-smoke.sh` を新規作成する（bash スクリプト）
- [x] スクリプトに実行権限を付与する（`chmod +x`）

## T4b: 動的確認（Docker 利用可能環境のみ・オプション）

- [x] Docker が利用可能な場合、`infra/e2e-demo/sap-odata/scripts/run-mini-smoke.sh` を実行する
  - SAP mock が `http://localhost:3000` で応答することを確認する
  - `fav run infra/e2e-demo/sap-odata/pipeline.fav` が終了コード 0 で完了することを確認する
  - Docker が利用できない環境ではスキップ可（T5 の静的テストで代替）

## T5: テスト実行

- [x] `cargo test v108800 --bin fav` で 2/2 PASS を確認する
- [x] `cargo test -j8 -- --test-threads=1` で 4,472 passed, 0 failures を確認する

## T6: ドキュメント更新

- [x] `versions/current.md` の「最終更新」を `v108.8.0` に更新する
- [x] `versions/current.md` の「最新安定版」を v108.8.0 — ミニスモーク — 4,472 tests に更新する
- [x] `versions/current.md` の「進行中バージョン」を v108.9.0 に更新する
- [x] `versions/current.md` の「次に切る版」を v108.9.0 に更新する
- [x] `versions/current.md` のインストールコマンドを `"108.8.0"` に更新する
- [x] `versions/roadmap/roadmap-v108.1-v109.0.md` の v108.8.0 行を「完了」に更新する
- [x] `versions/roadmap/roadmap-v105.1-v110.0.md` の v108.8.0 行を「完了」に更新する

## T7: CI チェック

- [x] `cargo clippy --locked -- -D warnings` が pass することを確認する（CI と同じフラグ）
- [x] `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- [x] `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する

---

## 完了条件

- `mini_smoke_script_path` 関数が `fav/src/driver.rs` に存在する
- `infra/e2e-demo/sap-odata/scripts/run-mini-smoke.sh` が存在する
- `CHANGELOG.md` に `[v108.8.0]` エントリが存在する
- `cargo test v108800 --bin fav` が 2/2 PASS
- `cargo test -j8 -- --test-threads=1` で 4,472 passed, 0 failures
- `versions/current.md` が v108.8.0 を指していること
- `versions/roadmap/roadmap-v108.1-v109.0.md` の v108.8.0 行が「完了」
- `versions/roadmap/roadmap-v105.1-v110.0.md` の v108.8.0 行が「完了」
- `cargo clippy --locked -- -D warnings` が pass する
- `./target/debug/fav fmt --check self/compiler.fav` が pass する
- `./target/debug/fav fmt --check self/checker.fav` が pass する
