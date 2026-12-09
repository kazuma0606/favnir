# v109.2.0 Plan — `fav run pipeline.fav` E2E

Date: 2026-09-16

---

## 実装順序

### Step 1: CHANGELOG.md 更新（テストより前）

`CHANGELOG.md` の先頭に v109.2.0 エントリを追加する。
`changelog_has_vXX` テストはこの時点で通過できるようになる。

### Step 2: `run-e2e-pipeline.sh` 新規作成

`infra/e2e-demo/sap-odata/scripts/run-e2e-pipeline.sh` を新規作成する。

- `set -euo pipefail`
- `trap cleanup EXIT`（docker compose down）
- sap-mock の起動待ち（最大 30 秒）
- `fav run pipeline.fav` 実行
- 出力を `/tmp/fav-pipeline-output.txt` に記録

### Step 3: `fav/src/driver.rs` 更新

1. `e2e_pipeline_script_path() -> &'static str` 関数を `docker_compose_e2e_path` の直後に追加する
2. `mod v109200_tests` ブロックを `mod v109100_tests` の直前に挿入する
   - `e2e_pipeline_script_exists`: Path::new で実ファイル存在を確認
   - `e2e_pipeline_script_path_correct`: 戻り値の文字列を検証

### Step 4: テスト実行

```bash
cargo test v109200 --bin fav
cargo test -j8 -- --test-threads=1
```

4,482 passed, 0 failures を確認する。

### Step 5: ドキュメント更新

- `versions/current.md` の最新安定版・進行中を更新
- `roadmap-v109.1-v110.0.md` の v109.2.0 行を「完了」に更新
- `roadmap-v105.1-v110.0.md` の v109.2.0 行を「完了」に更新

### Step 6: CI チェック

- `cargo clippy --locked -- -D warnings`
- `./target/debug/fav fmt --check self/compiler.fav`
- `./target/debug/fav fmt --check self/checker.fav`
