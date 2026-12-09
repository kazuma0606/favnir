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
