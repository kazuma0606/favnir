#!/usr/bin/env bash
# Run from repository root: bash infra/e2e-demo/sap-odata/scripts/run-e2e-pipeline.sh
# Requires: cargo build (./target/debug/fav must exist before running)
set -euo pipefail

COMPOSE="infra/e2e-demo/sap-odata/docker-compose.yml"
URL="http://localhost:4004/BusinessPartnerCollection"
OUTPUT="$(mktemp /tmp/fav-pipeline-output.XXXXXX.txt)"

cleanup() { docker compose -f "$COMPOSE" down 2>/dev/null || true; }
trap cleanup EXIT

if [ ! -x "./target/debug/fav" ]; then
    echo "ERROR: ./target/debug/fav not found. Run 'cargo build' first."
    exit 1
fi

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
./target/debug/fav run infra/e2e-demo/sap-odata/pipeline.fav 2>&1 | tee "$OUTPUT"

echo "Validating output..."
if ! grep -qi "BusinessPartner" "$OUTPUT"; then
    echo "ERROR: Pipeline output validation failed (expected 'BusinessPartner' in output)."
    exit 1
fi
echo "Output validation OK."

echo ""
echo "=== Pipeline E2E PASS ==="
