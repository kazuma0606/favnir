# v109.3.0 Tasks — `fav serve api.fav` E2E

Date: 2026-09-16
Status: COMPLETE

---

## T0: 事前確認

- [x] `fav/Cargo.toml` の version が `109.0.0` であることを確認する（非宣言バージョンのため Cargo.toml は更新しない）
- [x] `cargo test --bin fav -- --test-threads=1` で現在のベース数が 4,482 であることを確認する
- [x] `versions/current.md` の「最新安定版」が v109.2.0 を指していることを確認する
- [x] `fav/tmp/hello.fav` が存在することを確認する
- [x] `infra/e2e-demo/sap-odata/scripts/run-e2e-pipeline.sh` が存在することを確認する

## T1: `CHANGELOG.md` 更新（T3 より前に実施）

- [x] 先頭に v109.3.0 エントリを追加する（total: 4,484 tests）
  ```markdown
  ## [v109.3.0] — 2026-09-16 — `fav serve api.fav` E2E スクリプト整備

  ### Added
  - `infra/e2e-demo/sap-odata/scripts/run-e2e-serve.sh` を新規作成（sap-mock 起動 → `fav serve api.fav` バックグラウンド起動 → curl 疎通確認 → 出力検証）
  - `e2e_serve_script_path() -> &'static str` を `fav/src/driver.rs` に追加（serve E2E スクリプトパス返却スタブ）
  - `mod v109300_tests` を `driver.rs` に追加（2 tests: e2e_serve_script_exists / e2e_serve_script_path_correct）

  Total: 4,484 tests
  ```

## T2: `run-e2e-serve.sh` 新規作成

- [x] `infra/e2e-demo/sap-odata/scripts/run-e2e-serve.sh` を新規作成する
  - `set -euo pipefail`
  - `./target/debug/fav` 存在チェック（`[ ! -x "./target/debug/fav" ]`）
  - `cleanup()` 関数: FAV_PID kill + `docker compose down`
  - `trap cleanup EXIT`
  - sap-mock 起動（`docker compose -f "$COMPOSE" up -d sap-mock`）
  - mock 起動待ち（最大 30 秒 / `curl -sf "$MOCK_URL"`）
  - `fav serve api.fav --port 8080 --token secret &` でバックグラウンド起動、`FAV_PID=$!` を取得
  - API 起動待ち（最大 15 秒 / `curl -sf -H "Authorization: Bearer $TOKEN" "$API_URL"`）
  - `/partners` エンドポイントを curl で叩き、`grep -qi "BusinessPartner"` で出力検証

## T3: `fav/src/driver.rs` 更新

- [x] `e2e_serve_script_path` 関数を `e2e_pipeline_script_path` の直後に追加する
  ```rust
  /// v109.3.0: `fav serve api.fav` E2E — serve E2E スクリプトパスを返す（スタブ）
  pub fn e2e_serve_script_path() -> &'static str {
      "infra/e2e-demo/sap-odata/scripts/run-e2e-serve.sh"
  }
  ```
- [x] `mod v109300_tests` ブロック全体（`#[cfg(test)]` アノテーション行を含む）を `mod v109200_tests` の直前に挿入する
  - `e2e_serve_script_exists`: `Path::new("../infra/e2e-demo/sap-odata/scripts/run-e2e-serve.sh").exists()` を検証する
  - `e2e_serve_script_path_correct`: `assert_eq!(path, "infra/e2e-demo/sap-odata/scripts/run-e2e-serve.sh")` を使う
- [x] `#[cfg(test)]` を 1 つだけ付与する
- [x] `use super::*` は不要（`super::e2e_serve_script_path` を直接呼び出す）
- [x] 挿入後、`mod v109300_tests` が `mod v109200_tests` の直前に位置していることを確認する

## T4: テスト実行

- [x] `cargo test v109300 --bin fav` で 2/2 PASS を確認する
- [x] `cargo test --bin fav -- --test-threads=1` で 4,484 passed, 0 failures を確認する

## T5: ドキュメント更新

- [x] `versions/current.md` の「最終更新」を `v109.3.0` に更新する
- [x] `versions/current.md` の「最新安定版」を v109.3.0 — `fav serve api.fav` E2E — 4,484 tests に更新する
- [x] `versions/current.md` の「進行中バージョン」を v109.4.0 に更新する
- [x] `versions/current.md` の「次に切る版」を v109.4.0 に更新する
- [x] `versions/current.md` のインストールコマンドは `"109.0.0"` のまま維持する（非宣言バージョンのため更新不要）
- [x] `versions/roadmap/roadmap-v109.1-v110.0.md` の v109.3.0 行を「完了」に更新する
- [x] `versions/roadmap/roadmap-v105.1-v110.0.md` の v109.3.0 行を「完了」に更新する

## T6: CI チェック

- [x] `cargo clippy --locked -- -D warnings` が pass することを確認する（CI と同じフラグ）
- [x] `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- [x] `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する

---

## 完了条件

- `infra/e2e-demo/sap-odata/scripts/run-e2e-serve.sh` が存在する
- `e2e_serve_script_path()` が `fav/src/driver.rs` に存在する
- `CHANGELOG.md` に `[v109.3.0]` エントリが存在する
- `cargo test v109300 --bin fav` が 2/2 PASS
- `cargo test --bin fav -- --test-threads=1` で 4,484 passed, 0 failures
- `versions/current.md` が v109.3.0 を指していること
- `versions/roadmap/roadmap-v109.1-v110.0.md` の v109.3.0 行が「完了」
- `versions/roadmap/roadmap-v105.1-v110.0.md` の v109.3.0 行が「完了」
- `cargo clippy --locked -- -D warnings` が pass する
- `./target/debug/fav fmt --check self/compiler.fav` が pass する
- `./target/debug/fav fmt --check self/checker.fav` が pass する

## コードレビュー指摘と対応

| 指摘（code-reviewer） | 対応 |
|---|---|
| [MED] `TOKEN="secret"` がハードコード（CI/CD での差し替え不可） | `TOKEN="${FAV_SERVE_TOKEN:-secret}"` に変更（環境変数フォールバック対応） |
| [LOW] `grep -qi` のみで JSON 構造検証なし | E2E スモークテストの目的に合致しているため対応不要 |
