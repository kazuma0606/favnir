# v109.8.0 Tasks — GitHub Actions CI に Docker Compose E2E 組み込み

Date: 2026-09-16
Status: COMPLETE

---

## T0: 事前確認

- [x] `fav/Cargo.toml` の version が `109.0.0` であることを確認する（非宣言バージョンのため Cargo.toml は更新しない）
- [x] `cargo test --bin fav -- --test-threads=1` で現在のベース数が 4,492 であることを確認する
      （4,492 でない場合は v109.7.0 が未完了の可能性があるため先に対処すること）
- [x] `versions/current.md` の「最新安定版」が v109.7.0 を指していることを確認する
- [x] `fav/tmp/hello.fav` が存在することを確認する
- [x] `.github/workflows/e2e.yml` が **存在しない** ことを確認する（新規作成の前提）
- [x] `.github/workflows/ci.yml` が存在することを確認する（既存 CI との構成確認）
- [x] `fav/src/driver.rs` に `mod v109700_tests` が存在することを確認する（v109.7.0 完了の前提）
- [x] `infra/e2e-demo/sap-odata/docker-compose.yml` のポートが `4004` であることを確認する

## T1: `CHANGELOG.md` 更新（T3 より前に実施）

- [x] 先頭に v109.8.0 エントリを追加する（total: 4,494 tests）
  ```markdown
  ## [v109.8.0] — 2026-09-16 — GitHub Actions CI に Docker Compose E2E 組み込み

  ### Added
  - `.github/workflows/e2e.yml` を新規作成（SAP OData E2E: sap-mock 起動 → pipeline/serve/showcase スクリプト実行）
  - `e2e_workflow_path() -> &'static str` を `fav/src/driver.rs` に追加（e2e.yml パス返却スタブ）
  - `mod v109800_tests` を `driver.rs` に追加（2 tests: e2e_workflow_exists / e2e_workflow_path_correct）

  Total: 4,494 tests
  ```

## T2: `.github/workflows/e2e.yml` 新規作成

- [x] `.github/workflows/e2e.yml` を以下の内容で新規作成する
  - `name: SAP E2E`
  - `on: push/pull_request` on `master`、`paths-ignore: ['**/*.md']`
  - `jobs.e2e.runs-on: ubuntu-latest`
  - ステップ:
    1. `actions/checkout@v4`
    2. `dtolnay/rust-toolchain@stable`（Rust インストール）
    3. `cd fav && cargo build`（fav バイナリビルド）
    4. `docker compose -f infra/e2e-demo/sap-odata/docker-compose.yml up -d sap-mock`（mock 起動）
    5. curl ポーリング（最大 30 秒、`http://localhost:4004/BusinessPartnerCollection`）
    6. `bash infra/e2e-demo/sap-odata/scripts/run-e2e-pipeline.sh`
    7. `bash infra/e2e-demo/sap-odata/scripts/run-e2e-serve.sh`
    8. `bash infra/e2e-demo/favnir4-showcase/scripts/run-showcase.sh`
    9. teardown（`if: always()`、`docker compose ... down`）
  - **ポートは `4004`（`3000` ではない）**、エンドポイントは `BusinessPartnerCollection`
  - CI では `run-e2e-csrf.sh`・`run-e2e-pagination.sh`・`run-e2e-doctor.sh` は除外する
    （POST/pagination/sap-config 依存のため段階的追加とする）

## T3: `fav/src/driver.rs` 更新

- [x] `e2e_workflow_path` 関数を `e2e_showcase_script_path` の直後に追加する
  ```rust
  /// v109.8.0: GitHub Actions E2E ワークフロー — e2e.yml パスを返す（スタブ）
  pub fn e2e_workflow_path() -> &'static str {
      ".github/workflows/e2e.yml"
  }
  ```
- [x] `mod v109800_tests` ブロック全体（`#[cfg(test)]` アノテーション行を含む）を `mod v109700_tests` の直前に挿入する
  - `e2e_workflow_exists`: `Path::new("../.github/workflows/e2e.yml").exists()` を検証する
  - `e2e_workflow_path_correct`: `assert_eq!(path, ".github/workflows/e2e.yml")` を使う
- [x] `#[cfg(test)]` を 1 つだけ付与する
- [x] `use super::*` は不要（`super::e2e_workflow_path` を直接呼び出す）
- [x] 挿入後、`mod v109800_tests` が `mod v109700_tests` の直前に位置していることを確認する

## T4: テスト実行

- [x] `cargo test v109800 --bin fav` で 2/2 PASS を確認する
- [x] `cargo test --bin fav -- --test-threads=1` で 4,494 passed, 0 failures を確認する

## T5: ドキュメント更新

- [x] `versions/current.md` の「最終更新」を `v109.8.0` に更新する
- [x] `versions/current.md` の「最新安定版」を v109.8.0 — GitHub Actions CI に Docker Compose E2E 組み込み — 4,494 tests に更新する
- [x] `versions/current.md` の「進行中バージョン」を v109.9.0 に更新する
- [x] `versions/current.md` の「次に切る版」を v109.9.0 に更新する
- [x] `versions/current.md` のインストールコマンドは `"109.0.0"` のまま維持する（非宣言バージョンのため更新不要）
- [x] `versions/roadmap/roadmap-v109.1-v110.0.md` の v109.8.0 行を「完了」に更新する
- [x] `versions/roadmap/roadmap-v105.1-v110.0.md` の v109.8.0 行を「完了」に更新する

## T6: CI チェック

- [x] `cargo clippy --locked -- -D warnings` が pass することを確認する（CI と同じフラグ）
- [x] `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- [x] `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する

---

## 完了条件

- `.github/workflows/e2e.yml` が存在する
- `e2e.yml` に `sap-mock` 起動・E2E スクリプト実行・teardown ステップが含まれる
- `e2e_workflow_path()` が `fav/src/driver.rs` に存在する
- `CHANGELOG.md` に `[v109.8.0]` エントリが存在する
- `cargo test v109800 --bin fav` が 2/2 PASS
- `cargo test --bin fav -- --test-threads=1` で 4,494 passed, 0 failures
- `versions/current.md` が v109.8.0 を指していること
- `versions/roadmap/roadmap-v109.1-v110.0.md` の v109.8.0 行が「完了」
- `versions/roadmap/roadmap-v105.1-v110.0.md` の v109.8.0 行が「完了」
- `cargo clippy --locked -- -D warnings` が pass する
- `./target/debug/fav fmt --check self/compiler.fav` が pass する
- `./target/debug/fav fmt --check self/checker.fav` が pass する
