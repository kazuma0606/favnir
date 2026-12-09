# v109.9.0 Plan — コードフリーズ・最終確認

---

## 実装順序

> tasks.md との対応: Step 1 = T2、Step 2 = T3、Step 3 = T4、Step 4 = T5、Step 5 = T6
> （T0: 事前確認、T1: CHANGELOG 更新 は tasks.md 固有タスクのため plan.md の Step には含まない）

### Step 1: `run-full-e2e.sh` 更新

`infra/e2e-demo/sap-odata/scripts/run-full-e2e.sh` を標準フォーマットに更新する。

**現在のファイル先頭構造（変更前）:**
```
Line 1: #!/usr/bin/env bash
Line 2: # Full E2E verification for SAP Real-World Platform
Line 3: # Run from repository root: bash ...  ← 既に存在するため追加しない
Line 4: set -euo pipefail
Line 6: ROOT="infra/e2e-demo/sap-odata"
Line 8: echo "=== SAP Real-World Platform — Full E2E Verification ===" ← 置換対象
```

**変更点:**
1. Line 3（`# Run from repository root:...`）の直後に追加:
   - `# Requires: cargo build (./target/debug/fav must exist before running)`
2. `ROOT="..."` 変数定義の後（Line 6 以降）に追加:
   - `cleanup() { true; }  # Docker は起動しないため no-op`
   - `trap cleanup EXIT`
   - `./target/debug/fav` 存在チェック（`[ ! -x ... ]`）
3. 既存の `echo "=== SAP Real-World Platform — Full E2E Verification ==="` を
   `echo "=== SAP Full E2E ==="` に **置換**する（新規追加ではない）
4. ファイル末尾の `echo "SAP Real-World Platform E2E: ALL PASSED"` の後に追加:
   - `echo ""`
   - `echo "=== Full E2E PASS ==="`
5. 内部の 8 ステップ（test -f / grep -q / echo）はそのまま維持する

### Step 2: `fav/src/driver.rs` 更新

`e2e_full_script_path()` 関数と `#[cfg(test)] mod v109900_tests` ブロックをセットで
`mod v109800_tests` の直前に挿入する。挿入後の順序:

```
[既存] e2e_workflow_path() 関数
[新規] e2e_full_script_path() 関数        ← ここに追加
[新規] #[cfg(test)] mod v109900_tests     ← ここに追加
[既存] #[cfg(test)] mod v109800_tests
```

- `use super::*` は不要（`super::e2e_full_script_path` を直接呼び出す）
- `#[cfg(test)]` は `mod v109900_tests` に 1 つだけ付与する

### Step 3: テスト実行

```bash
cargo test v109900 --bin fav          # 2/2 PASS を確認
cargo test --bin fav -- --test-threads=1  # 4,496 passed, 0 failures を確認
```

### Step 4: ドキュメント更新

- `CHANGELOG.md` 先頭に v109.9.0 エントリを追加する
- `versions/current.md` を v109.9.0 に更新する
- 両ロードマップの v109.9.0 行を「完了」に更新する

### Step 5: CI チェック

```bash
cargo clippy --locked -- -D warnings
./target/debug/fav fmt --check self/compiler.fav
./target/debug/fav fmt --check self/checker.fav
```
