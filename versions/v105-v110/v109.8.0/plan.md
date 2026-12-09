# v109.8.0 Plan — GitHub Actions CI に Docker Compose E2E 組み込み

---

## 実装順序

> tasks.md との対応: Step 1 = T2、Step 2 = T3、Step 3 = T4、Step 4 = T5、Step 5 = T6
> （T0: 事前確認、T1: CHANGELOG 更新 は tasks.md 固有タスクのため plan.md の Step には含まない）

### Step 1: `.github/workflows/e2e.yml` 新規作成

`.github/workflows/e2e.yml` を新規作成する。

**トリガー**: `push` / `pull_request` on `master`、`**/*.md` は除外。

**ジョブ**: `e2e`（`ubuntu-latest`）

**ステップ構成**:
1. `actions/checkout@v4`
2. `dtolnay/rust-toolchain@stable` で Rust インストール
3. `cd fav && cargo build` で `./target/debug/fav` をビルド
4. `docker compose -f infra/e2e-demo/sap-odata/docker-compose.yml up -d sap-mock` で mock 起動
5. curl ポーリング（最大 30 秒、`localhost:4004/BusinessPartnerCollection`）
6. `bash infra/e2e-demo/sap-odata/scripts/run-e2e-pipeline.sh`
7. `bash infra/e2e-demo/sap-odata/scripts/run-e2e-serve.sh`
8. `bash infra/e2e-demo/favnir4-showcase/scripts/run-showcase.sh`
9. `docker compose ... down`（`if: always()`）

**注意点**:
- ロードマップの `localhost:3000/A_BusinessPartner` ではなく **`localhost:4004/BusinessPartnerCollection`** を使用する
- `run-e2e-csrf.sh` と `run-e2e-pagination.sh` は CI では実行しない（mock の POST/pagination が CI 環境で不安定になる可能性があるため、段階的に追加）
- doctor スクリプト（`run-e2e-doctor.sh`）も CI では除外する（`fav doctor --sap` は SAP 接続設定に依存するため）

### Step 2: `fav/src/driver.rs` 更新

`e2e_workflow_path()` 関数と `#[cfg(test)] mod v109800_tests` ブロックをセットで
`mod v109700_tests` の直前に挿入する。挿入後の順序は以下の通り:

```
[既存] e2e_showcase_script_path() 関数
[新規] e2e_workflow_path() 関数        ← ここに追加
[新規] #[cfg(test)] mod v109800_tests  ← ここに追加
[既存] #[cfg(test)] mod v109700_tests
```

- `use super::*` は不要（`super::e2e_workflow_path` を直接呼び出す）
- `#[cfg(test)]` は `mod v109800_tests` に 1 つだけ付与する

### Step 3: テスト実行

```bash
cargo test v109800 --bin fav          # 2/2 PASS を確認
cargo test --bin fav -- --test-threads=1  # 4,494 passed, 0 failures を確認
```

### Step 4: ドキュメント更新

- `CHANGELOG.md` 先頭に v109.8.0 エントリを追加する
- `versions/current.md` を v109.8.0 に更新する
- 両ロードマップの v109.8.0 行を「完了」に更新する

### Step 5: CI チェック

```bash
cargo clippy --locked -- -D warnings
./target/debug/fav fmt --check self/compiler.fav
./target/debug/fav fmt --check self/checker.fav
```
