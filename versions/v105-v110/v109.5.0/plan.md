# v109.5.0 Plan — CSRF トークン取得 E2E

Date: 2026-09-16

---

## 実装順序

### Step 1: CHANGELOG.md 更新（テストより前）

`CHANGELOG.md` の先頭に v109.5.0 エントリを追加する。

### Step 2: `run-e2e-csrf.sh` 新規作成

`infra/e2e-demo/sap-odata/scripts/run-e2e-csrf.sh` を新規作成する。

- `set -euo pipefail`
- `./target/debug/fav` 存在チェック
- `trap cleanup EXIT`（docker compose down）
- `runes/sap-odata/csrf.fav` の存在確認（静的チェック）
- sap-mock の起動待ち（最大 30 秒）
- curl で mock サーバーに POST リクエストを送信
- レスポンスに `BusinessPartner` が含まれることを検証

Note: json-server は `X-CSRF-Token` ヘッダーを返さないため、
本スクリプトは CSRF Rune の存在確認 + mock サーバーへの POST 疎通確認を行う。
実際の CSRF トークンフロー（`fetch_csrf_token` 呼び出し）は動的 E2E テストではなく
静的な Rune 存在確認で代替する。

v109.3.0（run-e2e-serve.sh）と同様に curl の応答を変数にキャプチャして検証する設計を採用。
FAV_PID の管理は不要（バックグラウンドプロセスなし）。

### Step 3: `fav/src/driver.rs` 更新

1. `e2e_csrf_script_path() -> &'static str` 関数を `e2e_doctor_script_path` の直後に追加する
2. `mod v109500_tests` ブロックを `mod v109400_tests` の直前に挿入する

### Step 4: テスト実行

```bash
cargo test v109500 --bin fav
cargo test --bin fav -- --test-threads=1
```

4,488 passed, 0 failures を確認する。

### Step 5: ドキュメント更新

- `versions/current.md` の最新安定版・進行中を更新
- 両ロードマップの v109.5.0 行を「完了」に更新

### Step 6: CI チェック

- `cargo clippy --locked -- -D warnings`
- `./target/debug/fav fmt --check self/compiler.fav`
- `./target/debug/fav fmt --check self/checker.fav`
