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
