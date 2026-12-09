# v109.7.0 Tasks — favnir4-showcase run-showcase.sh E2E 整備

Date: 2026-09-16
Status: COMPLETE

---

## T0: 事前確認

- [x] `fav/Cargo.toml` の version が `109.0.0` であることを確認する（非宣言バージョンのため Cargo.toml は更新しない）
- [x] `cargo test --bin fav -- --test-threads=1` で現在のベース数が 4,490 であることを確認する
- [x] `versions/current.md` の「最新安定版」が v109.6.0 を指していることを確認する
- [x] `fav/tmp/hello.fav` が存在することを確認する
- [x] `infra/e2e-demo/favnir4-showcase/scripts/run-showcase.sh` が存在することを確認する
- [x] `fav/src/driver.rs` に `mod v109600_tests` が存在することを確認する（v109.6.0 完了の前提）
- [x] `infra/e2e-demo/favnir4-showcase/scripts/run-showcase.sh` 先頭に `# Requires: cargo build` が **ない** ことを確認する（更新前の状態）

## T1: `CHANGELOG.md` 更新（T3 より前に実施）

- [x] 先頭に v109.7.0 エントリを追加する（total: 4,492 tests）
  ```markdown
  ## [v109.7.0] — 2026-09-16 — favnir4-showcase E2E スクリプト整備

  ### Changed
  - `infra/e2e-demo/favnir4-showcase/scripts/run-showcase.sh` を更新
    （`# Requires: cargo build` コメント・`=== SAP Showcase E2E ===` ヘッダー・`=== Showcase E2E PASS ===` フッター追加）

  ### Added
  - `e2e_showcase_script_path() -> &'static str` を `fav/src/driver.rs` に追加（showcase E2E スクリプトパス返却スタブ）
  - `mod v109700_tests` を `driver.rs` に追加（2 tests: e2e_showcase_script_exists / e2e_showcase_script_path_correct）

  Total: 4,492 tests
  ```

## T2: `run-showcase.sh` 更新

- [x] `infra/e2e-demo/favnir4-showcase/scripts/run-showcase.sh` を以下の変更で更新する
  - シェバン行（`#!/usr/bin/env bash`）の直後に追加:
    - `# Run from repository root: bash infra/e2e-demo/favnir4-showcase/scripts/run-showcase.sh`
    - `# Requires: cargo build (./target/debug/fav must exist before running)`
  - `# 静的確認のみ（Docker 起動不要）` コメント行を削除する（spec.md の更新後スクリプトと一致させる）
  - 既存の `# v104.6.0: ...` コメント行はそのまま維持する
  - `SHOWCASE_DIR="..."` 定義の直後に `./target/debug/fav` 存在チェックを追加:
    ```bash
    if [ ! -x "./target/debug/fav" ]; then
        echo "ERROR: ./target/debug/fav not found. Run 'cargo build' first."
        exit 1
    fi
    ```
  - fav チェックの直後に `echo "=== SAP Showcase E2E ==="` を追加する
  - ファイル末尾の `echo "SAP Real-World Platform showcase: ALL PASSED"` の直後に追加:
    ```bash
    echo ""
    echo "=== Showcase E2E PASS ==="
    ```
  - 内部の 6 ステップ（`test -f` / `grep -q` / `echo`）はそのまま維持する

## T3: `fav/src/driver.rs` 更新

- [x] 既存の `sap_showcase_script_exists` テスト（`mod v104800_tests` 内、v104.6.0 追加分）は
      動的実行版への更新を行わない（spec.md「ロードマップとのスコープ差異」参照）
      — 静的ファイル確認スクリプトが exit 0 で終了する設計のため、
        新規 `e2e_showcase_script_exists`（Path ベース）テストで代替する
- [x] `e2e_showcase_script_path` 関数を `e2e_pagination_script_path` の直後に追加する
  ```rust
  /// v109.7.0: favnir4-showcase E2E — showcase E2E スクリプトパスを返す（スタブ）
  pub fn e2e_showcase_script_path() -> &'static str {
      "infra/e2e-demo/favnir4-showcase/scripts/run-showcase.sh"
  }
  ```
- [x] `mod v109700_tests` ブロック全体（`#[cfg(test)]` アノテーション行を含む）を `mod v109600_tests` の直前に挿入する
  - `e2e_showcase_script_exists`: `Path::new("../infra/e2e-demo/favnir4-showcase/scripts/run-showcase.sh").exists()` を検証する
  - `e2e_showcase_script_path_correct`: `assert_eq!(path, "infra/e2e-demo/favnir4-showcase/scripts/run-showcase.sh")` を使う
- [x] `#[cfg(test)]` を 1 つだけ付与する
- [x] `use super::*` は不要（`super::e2e_showcase_script_path` を直接呼び出す）
- [x] 挿入後、`mod v109700_tests` が `mod v109600_tests` の直前に位置していることを確認する

## T4: テスト実行

- [x] `cargo test v109700 --bin fav` で 2/2 PASS を確認する
- [x] `cargo test --bin fav -- --test-threads=1` で 4,492 passed, 0 failures を確認する

## T5: ドキュメント更新

- [x] `versions/current.md` の「最終更新」を `v109.7.0` に更新する
- [x] `versions/current.md` の「最新安定版」を v109.7.0 — favnir4-showcase E2E スクリプト整備 — 4,492 tests に更新する
- [x] `versions/current.md` の「進行中バージョン」を v109.8.0 に更新する
- [x] `versions/current.md` の「次に切る版」を v109.8.0 に更新する
- [x] `versions/current.md` のインストールコマンドは `"109.0.0"` のまま維持する（非宣言バージョンのため更新不要）
- [x] `versions/roadmap/roadmap-v109.1-v110.0.md` の v109.7.0 行を「完了」に更新する
- [x] `versions/roadmap/roadmap-v105.1-v110.0.md` の v109.7.0 行を「完了」に更新する

## T6: CI チェック

- [x] `cargo clippy --locked -- -D warnings` が pass することを確認する（CI と同じフラグ）
- [x] `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- [x] `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する

---

## 完了条件

- `infra/e2e-demo/favnir4-showcase/scripts/run-showcase.sh` が更新されている
  - `# Requires: cargo build` コメントが含まれる
  - `=== SAP Showcase E2E ===` ヘッダーが含まれる
  - `=== Showcase E2E PASS ===` フッターが含まれる
- `e2e_showcase_script_path()` が `fav/src/driver.rs` に存在する
- `CHANGELOG.md` に `[v109.7.0]` エントリが存在する
- `cargo test v109700 --bin fav` が 2/2 PASS
- `cargo test --bin fav -- --test-threads=1` で 4,492 passed, 0 failures
- `versions/current.md` が v109.7.0 を指していること
- `versions/roadmap/roadmap-v109.1-v110.0.md` の v109.7.0 行が「完了」
- `versions/roadmap/roadmap-v105.1-v110.0.md` の v109.7.0 行が「完了」
- `cargo clippy --locked -- -D warnings` が pass する
- `./target/debug/fav fmt --check self/compiler.fav` が pass する
- `./target/debug/fav fmt --check self/checker.fav` が pass する
