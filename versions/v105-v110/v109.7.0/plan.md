# v109.7.0 Plan — favnir4-showcase run-showcase.sh E2E 整備

---

## 実装順序

> tasks.md との対応: Step 1 = T2、Step 2 = T3、Step 3 = T4、Step 4 = T5、Step 5 = T6
> （T0: 事前確認、T1: CHANGELOG 更新 は tasks.md 固有タスクのため plan.md の Step には含まない）

### Step 1: `run-showcase.sh` 更新

`infra/e2e-demo/favnir4-showcase/scripts/run-showcase.sh` を更新する。

変更点:
1. 既存の `# v104.6.0: SAP Real-World Platform showcase — 全層縦断デモ` コメント行の前に
   - `# Run from repository root: bash infra/e2e-demo/favnir4-showcase/scripts/run-showcase.sh`
   - `# Requires: cargo build (./target/debug/fav must exist before running)` を追加する
2. `set -euo pipefail` の後、`SHOWCASE_DIR` 変数定義の後に
   `./target/debug/fav` 存在チェックブロック（`[ ! -x ]` → エラー）を追加する
3. `SHOWCASE_DIR` 変数定義の後（fav チェックの後）に `echo "=== SAP Showcase E2E ==="` を追加する
4. ファイル末尾の `echo "SAP Real-World Platform showcase: ALL PASSED"` の後に
   `echo ""` + `echo "=== Showcase E2E PASS ==="` を追加する

内部の 6 ステップ（test -f / grep -q）はそのまま維持する。

### Step 2: `fav/src/driver.rs` 更新

1. `e2e_showcase_script_path()` 関数を `e2e_pagination_script_path()` の直後に追加する
2. `mod v109700_tests` ブロック全体（`#[cfg(test)]` アノテーション行を含む）を
   `mod v109600_tests` の直前に挿入する
   - `e2e_showcase_script_exists`: `Path::new("../infra/e2e-demo/favnir4-showcase/scripts/run-showcase.sh").exists()` を検証する
   - `e2e_showcase_script_path_correct`: `assert_eq!(path, "infra/e2e-demo/favnir4-showcase/scripts/run-showcase.sh")` を使う
   - `use super::*` は不要（`super::e2e_showcase_script_path` を直接呼び出す）
   - `#[cfg(test)]` は 1 つだけ付与する

### Step 3: テスト実行

```bash
cargo test v109700 --bin fav          # 2/2 PASS を確認
cargo test --bin fav -- --test-threads=1  # 4,492 passed, 0 failures を確認
```

### Step 4: ドキュメント更新

- `CHANGELOG.md` 先頭に v109.7.0 エントリを追加する
- `versions/current.md` を v109.7.0 に更新する
- 両ロードマップの v109.7.0 行を「完了」に更新する

### Step 5: CI チェック

```bash
cargo clippy --locked -- -D warnings
./target/debug/fav fmt --check self/compiler.fav
./target/debug/fav fmt --check self/checker.fav
```
