# v109.3.0 Spec — `fav serve api.fav` E2E

Date: 2026-09-16
Status: PLANNING

---

## Background

v109.2.0 で `fav run pipeline.fav` E2E スクリプトが整備された。
次のステップとして、`fav serve api.fav --port 8080` を Docker 環境で起動し、
curl で REST API エンドポイントへの疎通を動的に確認するスクリプトを用意する。

## Goals

1. `infra/e2e-demo/sap-odata/scripts/run-e2e-serve.sh` を新規作成する
   - Docker Compose で `sap-mock` を起動
   - `fav serve api.fav --port 8080` をバックグラウンドで起動
   - curl で `/partners` エンドポイントへの疎通を確認
   - 出力内容（BusinessPartner データ）を検証
2. `fav/src/driver.rs` に `e2e_serve_script_path()` スタブ関数を追加する
3. `mod v109300_tests` テストモジュール（2 件）を追加する

## スクリプト仕様

### `run-e2e-serve.sh`

対象 API（`infra/e2e-demo/sap-odata/api.fav`）:
```
api BusinessPartnerApi {
    auth: Bearer
    GET /partners               -> Page<BusinessPartner>
    GET /partners/{id: String}  -> BusinessPartner
}
```

```bash
#!/usr/bin/env bash
# Run from repository root: bash infra/e2e-demo/sap-odata/scripts/run-e2e-serve.sh
# Requires: cargo build (./target/debug/fav must exist before running)
set -euo pipefail

COMPOSE="infra/e2e-demo/sap-odata/docker-compose.yml"
MOCK_URL="http://localhost:4004/BusinessPartnerCollection"
API_URL="http://localhost:8080/partners"
TOKEN="secret"

cleanup() {
    [ -n "${FAV_PID:-}" ] && kill "$FAV_PID" 2>/dev/null || true
    docker compose -f "$COMPOSE" down 2>/dev/null || true
}
trap cleanup EXIT

if [ ! -x "./target/debug/fav" ]; then
    echo "ERROR: ./target/debug/fav not found. Run 'cargo build' first."
    exit 1
fi

echo "=== SAP OData Serve E2E ==="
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

echo "Starting fav serve..."
./target/debug/fav serve infra/e2e-demo/sap-odata/api.fav --port 8080 --token "$TOKEN" &
FAV_PID=$!

echo "Waiting for API server..."
READY=0
for i in $(seq 1 15); do
    if curl -sf -H "Authorization: Bearer $TOKEN" "$API_URL" > /dev/null 2>&1; then
        READY=1
        break
    fi
    sleep 1
done
if [ "$READY" -eq 0 ]; then
    echo "ERROR: API server did not start in time."
    exit 1
fi
echo "API server ready."

echo "Testing /partners endpoint..."
OUTPUT="$(curl -sf -H "Authorization: Bearer $TOKEN" "$API_URL")"
if ! echo "$OUTPUT" | grep -qi "BusinessPartner"; then
    echo "ERROR: /partners response validation failed."
    exit 1
fi
echo "Endpoint validation OK."

echo ""
echo "=== Serve E2E PASS ==="
```

### driver.rs スタブ関数

```rust
/// v109.3.0: `fav serve api.fav` E2E — serve E2E スクリプトパスを返す（スタブ）
pub fn e2e_serve_script_path() -> &'static str {
    "infra/e2e-demo/sap-odata/scripts/run-e2e-serve.sh"
}
```

### テストモジュール

```rust
#[cfg(test)]
mod v109300_tests {
    use std::path::Path;

    #[test]
    fn e2e_serve_script_exists() {
        assert!(
            Path::new("../infra/e2e-demo/sap-odata/scripts/run-e2e-serve.sh").exists(),
            "run-e2e-serve.sh が存在しない"
        );
    }

    #[test]
    fn e2e_serve_script_path_correct() {
        let path = super::e2e_serve_script_path();
        assert_eq!(path, "infra/e2e-demo/sap-odata/scripts/run-e2e-serve.sh");
    }
}
```

## Files to Modify

| ファイル | 変更種別 |
|---|---|
| `infra/e2e-demo/sap-odata/scripts/run-e2e-serve.sh` | 新規作成 |
| `fav/src/driver.rs` | 関数追加 + テストモジュール追加 |
| `CHANGELOG.md` | エントリ追加 |
| `versions/current.md` | バージョン更新 |
| `versions/roadmap/roadmap-v109.1-v110.0.md` | v109.3.0 行を「完了」に更新 |
| `versions/roadmap/roadmap-v105.1-v110.0.md` | v109.3.0 行を「完了」に更新 |

## Success Criteria

- `run-e2e-serve.sh` が `infra/e2e-demo/sap-odata/scripts/` に存在する
- `e2e_serve_script_path()` が `fav/src/driver.rs` に存在する
- `cargo test v109300 --bin fav` が 2/2 PASS
- `cargo test --bin fav -- --test-threads=1` で 4,484 passed, 0 failures
- `CHANGELOG.md` に `[v109.3.0]` エントリが存在する
