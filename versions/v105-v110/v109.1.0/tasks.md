# v109.1.0 Tasks — Docker Compose E2E 基盤整備

Date: 2026-09-15
Status: COMPLETE

---

## T0: 事前確認

- [x] `fav/Cargo.toml` の version が `109.0.0` であることを確認する（非宣言バージョンのため Cargo.toml は更新しない）
- [x] `cargo test --bin fav -- --test-threads=1` で現在のベース数が 4,478 であることを確認する
- [x] `versions/current.md` の「最新安定版」が v109.0.0 を指していることを確認する
- [x] `fav/tmp/hello.fav` が存在することを確認する
- [x] `infra/e2e-demo/sap-odata/scripts/run-mini-smoke.sh` が存在することを確認する

## T1: 確認のみ

- [x] v109.0.0 完了後の状態が正しいことを確認する（Cargo.toml = 109.0.0、4,478 tests）

## T2: `CHANGELOG.md` 更新（T4 より前に実施）

- [x] 先頭に v109.1.0 エントリを追加する（total: 4,480 tests）

## T3: `infra/e2e-demo/sap-odata/docker-compose.yml` 更新

- [x] `sap-mock` サービスに `healthcheck` セクションを追加する
  ```yaml
  healthcheck:
    test: ["CMD-SHELL", "wget -qO- http://localhost:4004/A_BusinessPartner || exit 1"]
    interval: 3s
    timeout: 5s
    retries: 10
    start_period: 10s
  ```
- [x] `favnir-runner` の `depends_on` を変更する
  ```yaml
  depends_on:
    sap-mock:
      condition: service_healthy
  ```

## T4: `fav/src/driver.rs` 更新

- [x] `docker_compose_e2e_path` スタブ関数を `code_freeze_checkpoint` の直後（`mod v109000_tests` の直前）に追加する
  ```rust
  /// v109.1.0: Docker Compose E2E 基盤整備 — E2E 設定ファイルパスを返す（スタブ）
  /// NOTE: v109.1.0 はスタブ実装。後続バージョンで Docker Compose E2E 実行と統合予定。
  pub fn docker_compose_e2e_path() -> &'static str {
      "infra/e2e-demo/sap-odata/docker-compose.yml"
  }
  ```
- [x] `mod v109100_tests` ブロック全体（`#[cfg(test)]` アノテーション行を含む）を `mod v109000_tests` の直前に挿入する
  - `docker_compose_e2e_file_exists` テストでは `Path::new("../infra/e2e-demo/sap-odata/docker-compose.yml").exists()` を検証する
  - `docker_compose_e2e_path_correct` テストでは `assert_eq!(path, "infra/e2e-demo/sap-odata/docker-compose.yml")` を使う
- [x] `#[cfg(test)]` を 1 つだけ付与する
- [x] `use super::*` は不要（`super::docker_compose_e2e_path` を直接呼び出す）
- [x] 挿入後、`mod v109100_tests` が `mod v109000_tests` の直前に位置していることを確認する

## T5: テスト実行

- [x] `cargo test v109100 --bin fav` で 2/2 PASS を確認する
- [x] `cargo test -j8 -- --test-threads=1` で 4,480 passed, 0 failures を確認する

## T6: ドキュメント更新

- [x] `versions/current.md` の「最終更新」を `v109.1.0` に更新する
- [x] `versions/current.md` の「最新安定版」を v109.1.0 — Docker Compose E2E 基盤整備 — 4,480 tests に更新する
- [x] `versions/current.md` の「進行中バージョン」を v109.2.0 に更新する
- [x] `versions/current.md` の「次に切る版」を v109.2.0 に更新する
- [x] `versions/current.md` のインストールコマンドを `"109.1.0"` に更新する
- [x] `versions/roadmap/roadmap-v109.1-v110.0.md` の v109.1.0 行を「完了」に更新する
- [x] `versions/roadmap/roadmap-v105.1-v110.0.md` の v109.1.0 行を「完了」に更新する

## T7: CI チェック

- [x] `cargo clippy --locked -- -D warnings` が pass することを確認する（CI と同じフラグ）
- [x] `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- [x] `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する

---

## 完了条件

- `docker_compose_e2e_path` 関数が `fav/src/driver.rs` に存在する
- `infra/e2e-demo/sap-odata/docker-compose.yml` に `healthcheck` が存在する
- `infra/e2e-demo/sap-odata/docker-compose.yml` の `favnir-runner` が `condition: service_healthy` を持つ
- `CHANGELOG.md` に `[v109.1.0]` エントリが存在する
- `cargo test v109100 --bin fav` が 2/2 PASS
- `cargo test -j8 -- --test-threads=1` で 4,480 passed, 0 failures
- `versions/current.md` が v109.1.0 を指していること
- `versions/roadmap/roadmap-v109.1-v110.0.md` の v109.1.0 行が「完了」
- `versions/roadmap/roadmap-v105.1-v110.0.md` の v109.1.0 行が「完了」
- `cargo clippy --locked -- -D warnings` が pass する
- `./target/debug/fav fmt --check self/compiler.fav` が pass する
- `./target/debug/fav fmt --check self/checker.fav` が pass する
