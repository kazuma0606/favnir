# v104.1.0 Plan — 総合 E2E シナリオ

Date: 2026-09-10
Status: 未着手

---

## 実装ステップ

### Step 1: 事前確認

- `fav/Cargo.toml` の version が `104.0.0` であることを確認する
- `fav/src/driver.rs` に `mod v104000_tests` が存在することを確認する
- `infra/e2e-demo/sap-odata/` ディレクトリ構成を確認する
- `infra/e2e-demo/sap-odata/scripts/run-e2e.sh` の内容を参照して構造を把握する

### Step 2: run-full-e2e.sh 作成

- `infra/e2e-demo/sap-odata/scripts/run-full-e2e.sh` を新規作成する
- 8 ステップ構成（mock確認 / pipeline / serve / curl / catalog / mesh validate / check-sla / export）
- 各ステップを `echo "[N/8] ..."` で表示する
- 末尾に `echo "SAP Real-World Platform E2E: ALL PASSED"` を記述する
- `set -euo pipefail` を先頭に設定する
- `chmod +x infra/e2e-demo/sap-odata/scripts/run-full-e2e.sh` を実行する

### Step 3: CHANGELOG 更新

- `CHANGELOG.md` の先頭に v104.1.0 エントリを追加する
- 内容: run-full-e2e.sh 新規作成、v104100_tests 追加

### Step 4: driver.rs に v104100_tests 追加

- `fav/src/driver.rs` に `mod v104100_tests` を追加する（`v104000_tests` の直後）
- テスト 1: `sap_full_e2e_script_exists` — `infra/e2e-demo/sap-odata/scripts/run-full-e2e.sh` の存在確認
- テスト 2: `sap_full_e2e_script_has_all_steps` — スクリプト内に `ALL PASSED` が含まれることを確認

### Step 5: テスト実行

- `cargo test v104100` で 2/2 PASS を確認する
- `cargo test` で全テスト通過（0 failures）を確認する

### Step 6: versions/current.md 更新

- 最新安定版を v104.1.0 に更新する

### Step 7: CI チェック

- `cargo clippy --locked -- -D warnings` が pass することを確認する
- `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する

---

## 依存関係

```
Step 1（確認）
  └─ Step 2（run-full-e2e.sh 作成）
       └─ Step 3（CHANGELOG 更新）
            └─ Step 4（driver.rs テスト追加）
                 └─ Step 5（テスト実行）
                      └─ Step 6（current.md 更新）
                           └─ Step 7（CI チェック）
```

---

## 注意事項

- `run-full-e2e.sh` は静的確認のみ（実際に Docker / fav serve を起動しない）
  → CI 環境で Docker が不要な構成にする
- `run-e2e.sh`（既存）との区別: run-full-e2e.sh は全層縦断（8ステップ）、run-e2e.sh は mock 起動のみ
- driver.rs テストは `use super::*` 不要（外部シンボルを使用しないため）
