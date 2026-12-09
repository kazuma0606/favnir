# v109.3.0 Plan — `fav serve api.fav` E2E

Date: 2026-09-16

---

## 実装順序

### Step 1: CHANGELOG.md 更新（テストより前）

`CHANGELOG.md` の先頭に v109.3.0 エントリを追加する。
`changelog_has_vXX` テストはこの時点で通過できるようになる。

### Step 2: `run-e2e-serve.sh` 新規作成

`infra/e2e-demo/sap-odata/scripts/run-e2e-serve.sh` を新規作成する。

- `set -euo pipefail`
- `./target/debug/fav` 存在チェック
- `trap cleanup EXIT`（fav serve プロセス kill + docker compose down）
- sap-mock の起動待ち（最大 30 秒）
- `fav serve api.fav --port 8080 --token secret` をバックグラウンド起動
- API サーバーの起動待ち（最大 15 秒）
- curl で `/partners` エンドポイントを叩き、出力に `BusinessPartner` が含まれることを検証

Note: v109.2.0（`run-e2e-pipeline.sh`）では `tee + mktemp` で出力をファイルに保存したが、
本スクリプトでは `fav serve` への疎通確認が目的であり、curl の応答を変数にキャプチャして
その場で検証する設計を採用する（中間ファイルは不要）。

### Step 3: `fav/src/driver.rs` 更新

1. `e2e_serve_script_path() -> &'static str` 関数を `e2e_pipeline_script_path` の直後に追加する
2. `mod v109300_tests` ブロックを `mod v109200_tests` の直前に挿入する
   - `e2e_serve_script_exists`: Path::new で実ファイル存在を確認
   - `e2e_serve_script_path_correct`: 戻り値の文字列を検証

### Step 4: テスト実行

```bash
cargo test v109300 --bin fav
cargo test --bin fav -- --test-threads=1
```

4,484 passed, 0 failures を確認する。

### Step 5: ドキュメント更新

- `versions/current.md` の最新安定版・進行中を更新
- `roadmap-v109.1-v110.0.md` の v109.3.0 行を「完了」に更新
- `roadmap-v105.1-v110.0.md` の v109.3.0 行を「完了」に更新

### Step 6: CI チェック

- `cargo clippy --locked -- -D warnings`
- `./target/debug/fav fmt --check self/compiler.fav`
- `./target/debug/fav fmt --check self/checker.fav`
