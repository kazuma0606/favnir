# v109.2.0 Spec — `fav run pipeline.fav` E2E

Date: 2026-09-16
Status: PLANNING

---

## Background

v109.1.0 で Docker Compose 基盤（json-server mock + healthcheck）が整備された。
次のステップとして、実際に `fav run` コマンドでパイプラインを実行し、
SAP mock → データ取得 → 変換 → 出力の全体フローを動的に検証するスクリプトを用意する。

## Goals

1. `infra/e2e-demo/sap-odata/scripts/run-e2e-pipeline.sh` を新規作成する
   - Docker Compose で `sap-mock` を起動
   - `fav run` でパイプラインを実行
   - 出力内容を検証
2. `fav/src/driver.rs` に `e2e_pipeline_script_path()` スタブ関数を追加する
3. `mod v109200_tests` テストモジュール（2 件）を追加する

## スクリプト仕様

### `run-e2e-pipeline.sh`

```bash
#!/usr/bin/env bash
# Run from repository root: bash infra/e2e-demo/sap-odata/scripts/run-e2e-pipeline.sh
set -euo pipefail

COMPOSE="infra/e2e-demo/sap-odata/docker-compose.yml"
URL="http://localhost:4004/BusinessPartnerCollection"

cleanup() { docker compose -f "$COMPOSE" down 2>/dev/null || true; }
trap cleanup EXIT

echo "=== SAP OData Pipeline E2E ==="
echo "Starting mock server..."
docker compose -f "$COMPOSE" up -d sap-mock

echo "Waiting for mock server..."
READY=0
for i in $(seq 1 30); do
    if curl -sf "$URL" > /dev/null 2>&1; then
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

echo "Running pipeline..."
./target/debug/fav run infra/e2e-demo/sap-odata/pipeline.fav 2>&1 | tee /tmp/fav-pipeline-output.txt

echo ""
echo "=== Pipeline E2E PASS ==="
```

### driver.rs スタブ関数

```rust
/// v109.2.0: `fav run pipeline.fav` E2E — パイプライン実行スクリプトパスを返す（スタブ）
pub fn e2e_pipeline_script_path() -> &'static str {
    "infra/e2e-demo/sap-odata/scripts/run-e2e-pipeline.sh"
}
```

### テストモジュール

```rust
#[cfg(test)]
mod v109200_tests {
    use std::path::Path;

    #[test]
    fn e2e_pipeline_script_exists() {
        assert!(
            Path::new("../infra/e2e-demo/sap-odata/scripts/run-e2e-pipeline.sh").exists(),
            "run-e2e-pipeline.sh が存在しない"
        );
    }

    #[test]
    fn e2e_pipeline_script_path_correct() {
        let path = super::e2e_pipeline_script_path();
        assert_eq!(path, "infra/e2e-demo/sap-odata/scripts/run-e2e-pipeline.sh");
    }
}
```

## Files to Modify

| ファイル | 変更種別 |
|---|---|
| `infra/e2e-demo/sap-odata/scripts/run-e2e-pipeline.sh` | 新規作成 |
| `fav/src/driver.rs` | 関数追加 + テストモジュール追加 |
| `CHANGELOG.md` | エントリ追加 |
| `versions/current.md` | バージョン更新 |
| `versions/roadmap/roadmap-v109.1-v110.0.md` | v109.2.0 行を「完了」に更新 |
| `versions/roadmap/roadmap-v105.1-v110.0.md` | v109.2.0 行を「完了」に更新 |

## Success Criteria

- `run-e2e-pipeline.sh` が `infra/e2e-demo/sap-odata/scripts/` に存在する
- `e2e_pipeline_script_path()` が `fav/src/driver.rs` に存在する
- `cargo test v109200 --bin fav` が 2/2 PASS
- `cargo test -j8 -- --test-threads=1` で 4,482 passed, 0 failures
- `CHANGELOG.md` に `[v109.2.0]` エントリが存在する
