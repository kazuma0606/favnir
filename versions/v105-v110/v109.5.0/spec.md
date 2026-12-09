# v109.5.0 Spec — CSRF トークン取得 E2E

Date: 2026-09-16
Status: COMPLETE

---

## Background

v109.4.0 で `fav doctor --sap` E2E スクリプトが整備された。
次のステップとして、CSRF トークン取得フロー（`csrf.fav`）の E2E スクリプトを用意する。
json-server mock は POST を受け付けてレスポンスを返すため、
POST リクエストの疎通確認として利用する。

なお、json-server は `X-CSRF-Token` ヘッダーを返さないため、
本スクリプトでは以下を確認する:
1. `runes/sap-odata/csrf.fav` が存在する（CSRF Rune の静的確認）
2. mock サーバーが POST リクエストを受け付けること（curl POST 疎通確認）

## Goals

1. `infra/e2e-demo/sap-odata/scripts/run-e2e-csrf.sh` を新規作成する
   - Docker Compose で `sap-mock` を起動
   - `runes/sap-odata/csrf.fav` の存在を確認
   - curl で mock サーバーに POST リクエストを送り、レスポンスを検証
2. `fav/src/driver.rs` に `e2e_csrf_script_path()` スタブ関数を追加する
3. `mod v109500_tests` テストモジュール（2 件）を追加する

## スクリプト仕様

### `run-e2e-csrf.sh`

```bash
#!/usr/bin/env bash
# Run from repository root: bash infra/e2e-demo/sap-odata/scripts/run-e2e-csrf.sh
# Requires: cargo build (./target/debug/fav must exist before running)
set -euo pipefail

COMPOSE="infra/e2e-demo/sap-odata/docker-compose.yml"
MOCK_URL="http://localhost:4004/BusinessPartnerCollection"
CSRF_RUNE="runes/sap-odata/csrf.fav"

cleanup() { docker compose -f "$COMPOSE" down 2>/dev/null || true; }
trap cleanup EXIT

if [ ! -x "./target/debug/fav" ]; then
    echo "ERROR: ./target/debug/fav not found. Run 'cargo build' first."
    exit 1
fi

echo "=== SAP CSRF E2E ==="

# 1. CSRF Rune ファイルの存在確認
if [ ! -f "$CSRF_RUNE" ]; then
    echo "ERROR: $CSRF_RUNE not found."
    exit 1
fi
echo "CSRF Rune OK: $CSRF_RUNE"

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

# 2. POST リクエスト疎通確認（json-server は POST を受け付けて新規レコードを返す）
echo "Testing POST to mock server..."
OUTPUT="$(curl -sf -X POST "$MOCK_URL" \
    -H "Content-Type: application/json" \
    -d '{"BusinessPartner":"9999999","BusinessPartnerName":"Test Corp","BusinessPartnerCategory":"2"}' \
    2>&1)"
echo "$OUTPUT"

if ! echo "$OUTPUT" | grep -q "BusinessPartner"; then
    echo "ERROR: POST response validation failed."
    exit 1
fi
echo "POST validation OK."

echo ""
echo "=== CSRF E2E PASS ==="
```

### driver.rs スタブ関数

```rust
/// v109.5.0: CSRF トークン取得 E2E — CSRF E2E スクリプトパスを返す（スタブ）
pub fn e2e_csrf_script_path() -> &'static str {
    "infra/e2e-demo/sap-odata/scripts/run-e2e-csrf.sh"
}
```

### テストモジュール

```rust
#[cfg(test)]
mod v109500_tests {
    use std::path::Path;

    #[test]
    fn e2e_csrf_script_exists() {
        assert!(
            Path::new("../infra/e2e-demo/sap-odata/scripts/run-e2e-csrf.sh").exists(),
            "run-e2e-csrf.sh が存在しない"
        );
    }

    #[test]
    fn e2e_csrf_script_path_correct() {
        let path = super::e2e_csrf_script_path();
        assert_eq!(path, "infra/e2e-demo/sap-odata/scripts/run-e2e-csrf.sh");
    }
}
```

## Files to Modify

| ファイル | 変更種別 |
|---|---|
| `infra/e2e-demo/sap-odata/scripts/run-e2e-csrf.sh` | 新規作成 |
| `fav/src/driver.rs` | 関数追加 + テストモジュール追加 |
| `CHANGELOG.md` | エントリ追加 |
| `versions/current.md` | バージョン更新 |
| `versions/roadmap/roadmap-v109.1-v110.0.md` | v109.5.0 行を「完了」に更新 |
| `versions/roadmap/roadmap-v105.1-v110.0.md` | v109.5.0 行を「完了」に更新 |

## Success Criteria

- `run-e2e-csrf.sh` が `infra/e2e-demo/sap-odata/scripts/` に存在し、実行権限がある
- `e2e_csrf_script_path()` が `fav/src/driver.rs` に存在する
- `cargo test v109500 --bin fav` が 2/2 PASS
- `cargo test --bin fav -- --test-threads=1` で 4,488 passed, 0 failures
- `CHANGELOG.md` に `[v109.5.0]` エントリが存在する
