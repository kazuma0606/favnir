# v109.4.0 Plan — `fav doctor --sap` E2E

Date: 2026-09-16

---

## 実装順序

### Step 1: CHANGELOG.md 更新（テストより前）

`CHANGELOG.md` の先頭に v109.4.0 エントリを追加する。

### Step 2: `run-e2e-doctor.sh` 新規作成

`infra/e2e-demo/sap-odata/scripts/run-e2e-doctor.sh` を新規作成する。

- `set -euo pipefail`
- `./target/debug/fav` 存在チェック（`[ ! -x "./target/debug/fav" ]`）
- `trap cleanup EXIT`（docker compose down）
- sap-mock の起動待ち（最大 30 秒）
- `fav doctor --sap` を実行し出力を変数にキャプチャ
- 出力に `checks passed` が含まれることを `grep -qi` で検証

Note: `fav doctor --sap` はバックグラウンドプロセスを起動しないため、
v109.3.0（`run-e2e-serve.sh`）と異なり `FAV_PID` の管理は不要。
cleanup は docker compose down のみ。

### Step 3: `fav/src/driver.rs` 更新

1. `e2e_doctor_script_path() -> &'static str` 関数を `e2e_serve_script_path` の直後に追加する
2. `mod v109400_tests` ブロックを `mod v109300_tests` の直前に挿入する
   - `e2e_doctor_script_exists`: Path::new で実ファイル存在を確認
   - `e2e_doctor_script_path_correct`: 戻り値の文字列を検証

### Step 4: テスト実行

```bash
cargo test v109400 --bin fav
cargo test --bin fav -- --test-threads=1
```

4,486 passed, 0 failures を確認する。

### Step 5: ドキュメント更新

- `versions/current.md` の最新安定版・進行中を更新
- `roadmap-v109.1-v110.0.md` の v109.4.0 行を「完了」に更新
- `roadmap-v105.1-v110.0.md` の v109.4.0 行を「完了」に更新

### Step 6: CI チェック

- `cargo clippy --locked -- -D warnings`
- `./target/debug/fav fmt --check self/compiler.fav`
- `./target/debug/fav fmt --check self/checker.fav`
