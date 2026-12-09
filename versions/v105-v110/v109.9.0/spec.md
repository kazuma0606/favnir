# v109.9.0 Spec — コードフリーズ・最終確認

Date: 2026-09-16
Status: COMPLETE

---

## Background

v109.1.0〜v109.8.0 で SAP OData E2E インフラが完全に整備された:
- Docker Compose sap-mock（v109.1.0）
- E2E スクリプト群（pipeline/serve/csrf/pagination/doctor/showcase）（v109.2.0〜v109.7.0）
- GitHub Actions e2e.yml（v109.8.0）

v109.9.0 はコードフリーズバージョンであり、全 E2E インフラが正常に動作することを最終確認し、
v110.0.0 宣言に備える。

`infra/e2e-demo/sap-odata/scripts/run-full-e2e.sh` は v109.9.0 以前に作成されているが、
標準スクリプトフォーマット（`# Requires: cargo build`、`=== PASS ===`、`cleanup()` + `trap`）が未適用のため、
今バージョンで整備する。

---

## Goals

1. `infra/e2e-demo/sap-odata/scripts/run-full-e2e.sh` を標準フォーマットに更新する
   - `# Requires: cargo build` コメント追加（`# Run from repository root:` は既に Line 3 に存在するため追加しない）
   - `cleanup()` + `trap cleanup EXIT` 追加（Docker 未起動のため no-op）
   - `./target/debug/fav` 存在チェック追加
   - `=== SAP Full E2E ===` ヘッダーへの置換（既存の `=== SAP Real-World Platform — Full E2E Verification ===` を置き換える）
   - `=== Full E2E PASS ===` フッター追加
   - **注記**: ロードマップの修正ファイル欄（`fav/src/driver.rs`・`roadmap-v109.1-v110.0.md`）には `run-full-e2e.sh` の記載がないが、コードフリーズ作業として標準フォーマット適用を追加実施する判断をした
2. `fav/src/driver.rs` に `e2e_full_script_path()` スタブを追加する
3. `mod v109900_tests` を `driver.rs` に追加する（2 tests: exists / path_correct）

### ロードマップとのスコープ差異

- **テスト数不一致**: ロードマップ本文（288行）の `4,498 tests pass` はロードマップ表（`4494+2=4496`）と矛盾する。実装では表の値 **4,496**（+2）を採用し、ロードマップ本文の誤記を T5 で修正する。
- **`run-full-e2e.sh`**: ロードマップの修正ファイル欄に記載なし。コードフリーズ作業として標準フォーマット適用を追加実施する（上記参照）。

---

## `run-full-e2e.sh`（更新後・変更点のみ）

**現在の先頭部分（変更前）:**
```bash
#!/usr/bin/env bash
# Full E2E verification for SAP Real-World Platform
# Run from repository root: bash infra/e2e-demo/sap-odata/scripts/run-full-e2e.sh
set -euo pipefail

ROOT="infra/e2e-demo/sap-odata"

echo "=== SAP Real-World Platform — Full E2E Verification ==="
```

**更新後の先頭部分:**
```bash
#!/usr/bin/env bash
# Full E2E verification for SAP Real-World Platform
# Run from repository root: bash infra/e2e-demo/sap-odata/scripts/run-full-e2e.sh
# Requires: cargo build (./target/debug/fav must exist before running)
set -euo pipefail

ROOT="infra/e2e-demo/sap-odata"

# Docker は起動しないため no-op（将来 Docker ステップ追加時にここで停止処理を記述）
cleanup() { true; }
trap cleanup EXIT

if [ ! -x "./target/debug/fav" ]; then
    echo "ERROR: ./target/debug/fav not found. Run 'cargo build' first."
    exit 1
fi

echo "=== SAP Full E2E ==="   ← 既存の "=== SAP Real-World Platform — Full E2E Verification ===" を置換
```

**末尾への追加:**
```bash
echo "SAP Real-World Platform E2E: ALL PASSED"
echo ""                         ← 追加
echo "=== Full E2E PASS ==="   ← 追加
```

---

## Driver stub — `fav/src/driver.rs`

```rust
/// v109.9.0: コードフリーズ最終確認 — Full E2E スクリプトパスを返す（スタブ）
pub fn e2e_full_script_path() -> &'static str {
    "infra/e2e-demo/sap-odata/scripts/run-full-e2e.sh"
}
```

```rust
#[cfg(test)]
mod v109900_tests {
    use std::path::Path;
    #[test]
    fn e2e_full_script_exists() {
        assert!(
            Path::new("../infra/e2e-demo/sap-odata/scripts/run-full-e2e.sh").exists(),
            "run-full-e2e.sh が存在しない"
        );
    }
    #[test]
    fn e2e_full_script_path_correct() {
        let path = super::e2e_full_script_path();
        assert_eq!(path, "infra/e2e-demo/sap-odata/scripts/run-full-e2e.sh");
    }
}
```

---

## 最終確認チェックリスト（ロードマップ準拠）

実装完了後、以下をローカルで確認する:

- `cargo test --bin fav -- --test-threads=1` で 4,496 tests pass
- `cargo clippy --locked -- -D warnings` が pass
- `./target/debug/fav fmt --check self/compiler.fav` が pass
- `./target/debug/fav fmt --check self/checker.fav` が pass
- `.github/workflows/e2e.yml` が存在する
- `run-e2e-pipeline.sh`・`run-e2e-serve.sh`・`run-e2e-csrf.sh`・`run-e2e-pagination.sh` が存在する
- v109.1〜v109.9 の全 `mod vXXXXX_tests` に `#[cfg(test)]` が付与されていることを確認する

---

## Success Criteria

- `infra/e2e-demo/sap-odata/scripts/run-full-e2e.sh` が更新されている
- `e2e_full_script_path()` が `fav/src/driver.rs` に存在する
- `CHANGELOG.md` に `[v109.9.0]` エントリが存在する
- `cargo test v109900 --bin fav` が 2/2 PASS
- `cargo test --bin fav -- --test-threads=1` で 4,496 passed, 0 failures
- `versions/current.md` が v109.9.0 を指していること
- `versions/roadmap/roadmap-v109.1-v110.0.md` の v109.9.0 行が「完了」
- `versions/roadmap/roadmap-v105.1-v110.0.md` の v109.9.0 行が「完了」
- `cargo clippy --locked -- -D warnings` が pass する
- `./target/debug/fav fmt --check self/compiler.fav` が pass する
- `./target/debug/fav fmt --check self/checker.fav` が pass する

---

## Files to Modify

| ファイル | 変更種別 |
|---|---|
| `infra/e2e-demo/sap-odata/scripts/run-full-e2e.sh` | 更新（標準フォーマット適用） |
| `fav/src/driver.rs` | 更新（スタブ関数 + テストモジュール追加） |
| `CHANGELOG.md` | 更新（v109.9.0 エントリ追加） |
| `versions/current.md` | 更新（v109.9.0 → 最新安定版） |
| `versions/roadmap/roadmap-v109.1-v110.0.md` | 更新（v109.9.0 を「完了」に） |
| `versions/roadmap/roadmap-v105.1-v110.0.md` | 更新（v109.9.0 を「完了」に） |
