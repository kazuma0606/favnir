# v109.2.0 Tasks — `fav run pipeline.fav` E2E

Date: 2026-09-16
Status: COMPLETE

---

## T0: 事前確認

- [x] `fav/Cargo.toml` の version が `109.0.0` であることを確認する（非宣言バージョンのため Cargo.toml は更新しない）
- [x] `cargo test --bin fav -- --test-threads=1` で現在のベース数が 4,480 であることを確認する
- [x] `versions/current.md` の「最新安定版」が v109.1.0 を指していることを確認する
- [x] `fav/tmp/hello.fav` が存在することを確認する
- [x] `infra/e2e-demo/sap-odata/docker-compose.yml` に `healthcheck` が存在することを確認する

## T1: `CHANGELOG.md` 更新（T3 より前に実施）

- [x] 先頭に v109.2.0 エントリを追加する（total: 4,482 tests）
  ```markdown
  ## [v109.2.0] — 2026-09-16 — `fav run pipeline.fav` E2E スクリプト整備

  ### Added
  - `infra/e2e-demo/sap-odata/scripts/run-e2e-pipeline.sh` を新規作成（Docker Compose 起動 → `fav run pipeline.fav` 実行 → 出力確認）
  - `e2e_pipeline_script_path() -> &'static str` を `fav/src/driver.rs` に追加（E2E パイプラインスクリプトパス返却スタブ）
  - `mod v109200_tests` を `driver.rs` に追加（2 tests: e2e_pipeline_script_exists / e2e_pipeline_script_path_correct）

  Total: 4,482 tests
  ```

## T2: `run-e2e-pipeline.sh` 新規作成

- [x] `infra/e2e-demo/sap-odata/scripts/run-e2e-pipeline.sh` を新規作成する
  ```bash
  #!/usr/bin/env bash
  # Run from repository root: bash infra/e2e-demo/sap-odata/scripts/run-e2e-pipeline.sh
  set -euo pipefail

  COMPOSE="infra/e2e-demo/sap-odata/docker-compose.yml"
  URL="http://localhost:4004/BusinessPartnerCollection"

  cleanup() { docker compose -f "$COMPOSE" down 2>/dev/null || true; }
  trap cleanup EXIT

  echo "=== SAP OData Pipeline E2E ==="
  echo "Starting mock server..."
  docker compose -f "$COMPOSE" up -d sap-mock

  echo "Waiting for mock server..."
  READY=0
  for i in $(seq 1 30); do
      if curl -sf "$URL" > /dev/null 2>&1; then
          READY=1
          break
      fi
      sleep 1
  done
  if [ "$READY" -eq 0 ]; then
      echo "ERROR: Mock server did not start in time."
      exit 1
  fi
  echo "Mock server ready."

  echo "Running pipeline..."
  ./target/debug/fav run infra/e2e-demo/sap-odata/pipeline.fav 2>&1 | tee /tmp/fav-pipeline-output.txt

  echo ""
  echo "=== Pipeline E2E PASS ==="
  ```

## T3: `fav/src/driver.rs` 更新

- [x] `e2e_pipeline_script_path` 関数を `docker_compose_e2e_path` の直後に追加する
  ```rust
  /// v109.2.0: `fav run pipeline.fav` E2E — パイプライン実行スクリプトパスを返す（スタブ）
  pub fn e2e_pipeline_script_path() -> &'static str {
      "infra/e2e-demo/sap-odata/scripts/run-e2e-pipeline.sh"
  }
  ```
- [x] `mod v109200_tests` ブロック全体（`#[cfg(test)]` アノテーション行を含む）を `mod v109100_tests` の直前に挿入する
  - `e2e_pipeline_script_exists`: `Path::new("../infra/e2e-demo/sap-odata/scripts/run-e2e-pipeline.sh").exists()` を検証する
  - `e2e_pipeline_script_path_correct`: `assert_eq!(path, "infra/e2e-demo/sap-odata/scripts/run-e2e-pipeline.sh")` を使う
- [x] `#[cfg(test)]` を 1 つだけ付与する
- [x] `use super::*` は不要（`super::e2e_pipeline_script_path` を直接呼び出す）
- [x] 挿入後、`mod v109200_tests` が `mod v109100_tests` の直前に位置していることを確認する

## T4: テスト実行

- [x] `cargo test v109200 --bin fav` で 2/2 PASS を確認する
- [x] `cargo test --bin fav -- --test-threads=1` で 4,482 passed, 0 failures を確認する

## T5: ドキュメント更新

- [x] `versions/current.md` の「最終更新」を `v109.2.0` に更新する
- [x] `versions/current.md` の「最新安定版」を v109.2.0 — `fav run pipeline.fav` E2E — 4,482 tests に更新する
- [x] `versions/current.md` の「進行中バージョン」を v109.3.0 に更新する
- [x] `versions/current.md` の「次に切る版」を v109.3.0 に更新する
- [x] `versions/current.md` のインストールコマンドは `"109.0.0"` のまま維持する（非宣言バージョンのため更新不要）
- [x] `versions/roadmap/roadmap-v109.1-v110.0.md` の v109.2.0 行を「完了」に更新する
- [x] `versions/roadmap/roadmap-v105.1-v110.0.md` の v109.2.0 行を「完了」に更新する

## T6: CI チェック

- [x] `cargo clippy --locked -- -D warnings` が pass することを確認する（CI と同じフラグ）
- [x] `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- [x] `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する

---

## 完了条件

- `infra/e2e-demo/sap-odata/scripts/run-e2e-pipeline.sh` が存在する
- `e2e_pipeline_script_path()` が `fav/src/driver.rs` に存在する
- `CHANGELOG.md` に `[v109.2.0]` エントリが存在する
- `cargo test v109200 --bin fav` が 2/2 PASS
- `cargo test --bin fav -- --test-threads=1` で 4,482 passed, 0 failures
- `versions/current.md` が v109.2.0 を指していること
- `versions/roadmap/roadmap-v109.1-v110.0.md` の v109.2.0 行が「完了」
- `versions/roadmap/roadmap-v105.1-v110.0.md` の v109.2.0 行が「完了」
- `cargo clippy --locked -- -D warnings` が pass する
- `./target/debug/fav fmt --check self/compiler.fav` が pass する
- `./target/debug/fav fmt --check self/checker.fav` が pass する

## コードレビュー指摘と対応

| 指摘（spec-reviewer） | 対応 |
|---|---|
| [HIGH] ロードマップ v109.2.0〜v110.0.0 のテスト数が -2 ずれていた | 両ロードマップを修正（4480+2=4482 に）|
| [MED] tasks.md T5 に矛盾するコメント | 「維持する」に統一 |

| 指摘（code-reviewer） | 対応 |
|---|---|
| [MED] パイプライン出力の内容検証がない（spec「出力内容を検証」と乖離） | `grep -qi "BusinessPartner"` で出力検証を追加 |
| [LOW] `/tmp/fav-pipeline-output.txt` がハードコード | `mktemp` を使用するよう変更 |
| [LOW] `fav` バイナリ未ビルド時に分かりやすいエラーが出ない | バイナリ存在チェック（`-x` テスト）を冒頭に追加 |
