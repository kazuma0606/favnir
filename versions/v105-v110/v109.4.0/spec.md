# v109.4.0 Spec — `fav doctor --sap` E2E

Date: 2026-09-16
Status: PLANNING

---

## Background

v109.3.0 で `fav serve api.fav` E2E スクリプトが整備された。
次のステップとして、Docker mock を起動した状態で `fav doctor --sap` を実行し、
全チェックが pass することを動的に確認するスクリプトを用意する。

## Goals

1. `infra/e2e-demo/sap-odata/scripts/run-e2e-doctor.sh` を新規作成する
   - Docker Compose で `sap-mock` を起動
   - `fav doctor --sap` を実行
   - 出力に `"SAP Doctor Check"` ヘッダーが含まれることを検証（`cmd_doctor_sap_collect` の実際の出力形式に準拠）
2. `fav/src/driver.rs` に `e2e_doctor_script_path()` スタブ関数を追加する
3. `mod v109400_tests` テストモジュール（2 件）を追加する

## スクリプト仕様

### `run-e2e-doctor.sh`

```bash
#!/usr/bin/env bash
# Run from repository root: bash infra/e2e-demo/sap-odata/scripts/run-e2e-doctor.sh
# Requires: cargo build (./target/debug/fav must exist before running)
set -euo pipefail

COMPOSE="infra/e2e-demo/sap-odata/docker-compose.yml"
MOCK_URL="http://localhost:4004/BusinessPartnerCollection"

cleanup() { docker compose -f "$COMPOSE" down 2>/dev/null || true; }
trap cleanup EXIT

if [ ! -x "./target/debug/fav" ]; then
    echo "ERROR: ./target/debug/fav not found. Run 'cargo build' first."
    exit 1
fi

echo "=== SAP Doctor E2E ==="
echo "Starting mock server..."
docker compose -f "$COMPOSE" up -d sap-mock

echo "Waiting for mock server..."
READY=0
for i in $(seq 1 30); do
    if curl -sf "$MOCK_URL" > /dev/null 2>&1; then
        READY=1
        break
    fi
    sleep 1
done
if [ "$READY" -eq 0 ]; then
    echo "ERROR: Mock server did not start in time."
    exit 1
fi
echo "Mock server ready."

echo "Running fav doctor --sap..."
OUTPUT="$(./target/debug/fav doctor --sap 2>&1)"
echo "$OUTPUT"

# fav doctor --sap の出力は "SAP Doctor Check" ヘッダーで始まる
if ! echo "$OUTPUT" | grep -q "SAP Doctor Check"; then
    echo "ERROR: fav doctor --sap output validation failed (expected 'SAP Doctor Check')."
    exit 1
fi
echo "Doctor check validation OK."

echo ""
echo "=== Doctor E2E PASS ==="
```

### driver.rs スタブ関数

```rust
/// v109.4.0: `fav doctor --sap` E2E — doctor E2E スクリプトパスを返す（スタブ）
pub fn e2e_doctor_script_path() -> &'static str {
    "infra/e2e-demo/sap-odata/scripts/run-e2e-doctor.sh"
}
```

### テストモジュール

```rust
#[cfg(test)]
mod v109400_tests {
    use std::path::Path;

    #[test]
    fn e2e_doctor_script_exists() {
        assert!(
            Path::new("../infra/e2e-demo/sap-odata/scripts/run-e2e-doctor.sh").exists(),
            "run-e2e-doctor.sh が存在しない"
        );
    }

    #[test]
    fn e2e_doctor_script_path_correct() {
        let path = super::e2e_doctor_script_path();
        assert_eq!(path, "infra/e2e-demo/sap-odata/scripts/run-e2e-doctor.sh");
    }
}
```

## Files to Modify

| ファイル | 変更種別 |
|---|---|
| `infra/e2e-demo/sap-odata/scripts/run-e2e-doctor.sh` | 新規作成 |
| `fav/src/driver.rs` | 関数追加 + テストモジュール追加 |
| `CHANGELOG.md` | エントリ追加 |
| `versions/current.md` | バージョン更新 |
| `versions/roadmap/roadmap-v109.1-v110.0.md` | v109.4.0 行を「完了」に更新 |
| `versions/roadmap/roadmap-v105.1-v110.0.md` | v109.4.0 行を「完了」に更新 |

## Success Criteria

- `run-e2e-doctor.sh` が `infra/e2e-demo/sap-odata/scripts/` に存在し、実行権限がある
- `e2e_doctor_script_path()` が `fav/src/driver.rs` に存在する
- `cargo test v109400 --bin fav` が 2/2 PASS
- `cargo test --bin fav -- --test-threads=1` で 4,486 passed, 0 failures
- `CHANGELOG.md` に `[v109.4.0]` エントリが存在する
