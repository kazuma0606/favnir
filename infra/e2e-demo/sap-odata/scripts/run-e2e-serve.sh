#!/usr/bin/env bash
# Run from repository root: bash infra/e2e-demo/sap-odata/scripts/run-e2e-serve.sh
# Requires: cargo build (./target/debug/fav must exist before running)
set -euo pipefail

COMPOSE="infra/e2e-demo/sap-odata/docker-compose.yml"
MOCK_URL="http://localhost:4004/BusinessPartnerCollection"
API_URL="http://localhost:8080/partners"
TOKEN="${FAV_SERVE_TOKEN:-secret}"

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
