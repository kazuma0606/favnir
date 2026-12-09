# v109.1.0 Plan — Docker Compose E2E 基盤整備

Date: 2026-09-15
Status: DRAFT

---

## 実装順序

### Step 1: 事前確認
- `fav/Cargo.toml` の version が `109.0.0` であることを確認する
- `cargo test --bin fav -- --test-threads=1` で現在のベース数が 4,478 であることを確認する
- `versions/current.md` の「最新安定版」が v109.0.0 を指していることを確認する
- `fav/tmp/hello.fav` が存在することを確認する
- `infra/e2e-demo/sap-odata/scripts/run-mini-smoke.sh` が存在することを確認する

### Step 2: CHANGELOG.md 更新（テストモジュール追加より前に実施）
- 先頭に v109.1.0 エントリを追加する（total: 4,480 tests）

### Step 3: `infra/e2e-demo/sap-odata/docker-compose.yml` 更新
1. `sap-mock` サービスに `healthcheck` セクションを追加する
   - `test: ["CMD-SHELL", "wget -qO- http://localhost:4004/A_BusinessPartner || exit 1"]`
   - `interval: 3s`, `timeout: 5s`, `retries: 10`, `start_period: 10s`
2. `favnir-runner` の `depends_on` を `condition: service_healthy` に変更する

### Step 4: `fav/src/driver.rs` 更新
1. `docker_compose_e2e_path` スタブ関数を `code_freeze_checkpoint` の直後（`mod v109000_tests` の直前）に追加する
2. `mod v109100_tests` ブロックを `mod v109000_tests` の直前に挿入する
3. `#[cfg(test)]` を `mod v109100_tests` に 1 つだけ付与する
4. `use super::*` は不要（`super::docker_compose_e2e_path` を直接呼び出す）

### Step 5: テスト実行
- `cargo test v109100 --bin fav` で 2/2 PASS を確認する
- `cargo test -j8 -- --test-threads=1` で 4,480 passed, 0 failures を確認する

### Step 6: ドキュメント更新
- `versions/current.md` の最新安定版・進行中バージョン・次に切る版・インストールコマンドを更新する
- `versions/roadmap/roadmap-v109.1-v110.0.md` の v109.1.0 行を「完了」に更新する
- `versions/roadmap/roadmap-v105.1-v110.0.md` の v109.1.0 行を「完了」に更新する

### Step 7: CI チェック
- `cargo clippy --locked -- -D warnings` が pass することを確認する
- `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する

---

## 依存関係

```
Step 1 (確認) → Step 2 (CHANGELOG) → Step 3 (docker-compose.yml) + Step 4 (driver.rs) → Step 5 (テスト) → Step 6 (ドキュメント) → Step 7 (CI)
```

Step 2 は Step 4 より前に実施する（`changelog_has_vXXX` テストが先に通る必要があるため）。
Step 3（docker-compose.yml 更新）と Step 4（driver.rs 更新）は独立しており並行実施可能。
