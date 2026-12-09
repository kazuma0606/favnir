# v109.8.0 Spec — GitHub Actions CI に Docker Compose E2E 組み込み

Date: 2026-09-16
Status: PLANNING

---

## Background

v109.7.0 までに SAP OData E2E スクリプト群（run-e2e-*.sh × 5 本）が整備された。
これらは現在ローカル手動実行のみに対応しており、PR / push 時の自動検証が行われていない。

`.github/workflows/ci.yml` では Rust ビルド・テスト・Clippy・Self-fmt が自動実行されるが、
Docker Compose を使った E2E テストは含まれていない。

v109.8.0 では `.github/workflows/e2e.yml` を新規作成し、
push / pull_request のたびに SAP mock を起動した E2E テストが自動実行されるようにする。

---

## Goals

1. `.github/workflows/e2e.yml` を新規作成する
   - `on: push/pull_request` トリガー（master ブランチ）
   - `ubuntu-latest` で実行
   - ステップ: checkout → Rust ビルド → sap-mock 起動 → 起動待ち → E2E スクリプト群実行 → teardown
2. `fav/src/driver.rs` に `e2e_workflow_path()` スタブを追加する
3. `mod v109800_tests` を `driver.rs` に追加する（2 tests: exists / path_correct）

### ロードマップとのスコープ差異

ロードマップからの意図的な変更点を以下に記録する。

| 項目 | ロードマップ値 | 実装値 | 理由 |
|---|---|---|---|
| curl ポーリング URL | `localhost:3000/A_BusinessPartner` | `localhost:4004/BusinessPartnerCollection` | docker-compose.yml の実ポートに合わせた修正 |
| on トリガーのブランチ | `on: [push, pull_request]`（全ブランチ） | `branches: [master]` + `paths-ignore: ['**/*.md']` | ci.yml の設定を踏襲し不要なトリガーを抑制 |
| Wait for mock 秒数 | `seq 1 15`（15 秒） | `seq 1 30`（30 秒） | docker-compose.yml の `start_period: 10s`・`retries: 10` を考慮して余裕を持たせた |
| スクリプト実行形式 | `./infra/...` | `bash infra/...` | `bash` 経由で実行することで `chmod +x` 不要にし CI 環境での堅牢性を確保 |
| `workflow_dispatch` | なし（ロードマップ未言及） | なし（今バージョン対象外） | 手動実行は v109.9.0 以降で検討 |

---

## `.github/workflows/e2e.yml`

```yaml
name: SAP E2E

on:
  push:
    branches: [master]
    paths-ignore:
      - '**/*.md'
  pull_request:
    branches: [master]
    paths-ignore:
      - '**/*.md'

jobs:
  e2e:
    name: SAP OData E2E
    runs-on: ubuntu-latest

    steps:
      - uses: actions/checkout@v4

      - name: Install Rust
        uses: dtolnay/rust-toolchain@stable

      - name: Build fav
        run: cd fav && cargo build

      - name: Start SAP mock
        run: docker compose -f infra/e2e-demo/sap-odata/docker-compose.yml up -d sap-mock

      - name: Wait for mock (max 30s)
        run: |
          for i in $(seq 1 30); do
            curl -sf http://localhost:4004/BusinessPartnerCollection && break || true
            sleep 1
          done

      - name: Run E2E — pipeline
        run: bash infra/e2e-demo/sap-odata/scripts/run-e2e-pipeline.sh

      - name: Run E2E — serve
        run: bash infra/e2e-demo/sap-odata/scripts/run-e2e-serve.sh

      - name: Run E2E — showcase
        run: bash infra/e2e-demo/favnir4-showcase/scripts/run-showcase.sh

      - name: Teardown
        if: always()
        run: docker compose -f infra/e2e-demo/sap-odata/docker-compose.yml down
```

---

## Driver stub — `fav/src/driver.rs`

```rust
/// v109.8.0: GitHub Actions E2E ワークフロー — e2e.yml パスを返す（スタブ）
pub fn e2e_workflow_path() -> &'static str {
    ".github/workflows/e2e.yml"
}
```

```rust
#[cfg(test)]
mod v109800_tests {
    use std::path::Path;
    #[test]
    fn e2e_workflow_exists() {
        assert!(
            Path::new("../.github/workflows/e2e.yml").exists(),
            "e2e.yml が存在しない"
        );
    }
    #[test]
    fn e2e_workflow_path_correct() {
        let path = super::e2e_workflow_path();
        assert_eq!(path, ".github/workflows/e2e.yml");
    }
}
```

---

## Success Criteria

- `.github/workflows/e2e.yml` が存在する
- `e2e.yml` に `sap-mock` 起動ステップが含まれる
- `e2e.yml` に `run-e2e-pipeline.sh`・`run-e2e-serve.sh`・`run-showcase.sh` の実行ステップが含まれる
- `e2e.yml` に `if: always()` の teardown ステップが含まれる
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

---

## Files to Modify

| ファイル | 変更種別 |
|---|---|
| `.github/workflows/e2e.yml` | 新規作成 |
| `fav/src/driver.rs` | 更新（スタブ関数 + テストモジュール追加） |
| `CHANGELOG.md` | 更新（v109.8.0 エントリ追加） |
| `versions/current.md` | 更新（v109.8.0 → 最新安定版） |
| `versions/roadmap/roadmap-v109.1-v110.0.md` | 更新（v109.8.0 を「完了」に） |
| `versions/roadmap/roadmap-v105.1-v110.0.md` | 更新（v109.8.0 を「完了」に） |
