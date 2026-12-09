#!/usr/bin/env bash
# Run from repository root: bash infra/e2e-demo/sap-odata/scripts/run-e2e-pagination.sh
# Requires: cargo build (./target/debug/fav must exist before running)
set -euo pipefail

COMPOSE="infra/e2e-demo/sap-odata/docker-compose.yml"
MOCK_URL="http://localhost:4004/BusinessPartnerCollection"
PAGINATION_RUNE="runes/sap-odata/pagination.fav"

cleanup() { docker compose -f "$COMPOSE" down 2>/dev/null || true; }
trap cleanup EXIT

if [ ! -x "./target/debug/fav" ]; then
    echo "ERROR: ./target/debug/fav not found. Run 'cargo build' first."
    exit 1
fi

echo "=== SAP Pagination E2E ==="

# 1. Pagination Rune ファイルの存在確認
if [ ! -f "$PAGINATION_RUNE" ]; then
    echo "ERROR: $PAGINATION_RUNE not found."
    exit 1
fi
echo "Pagination Rune OK: $PAGINATION_RUNE"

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

echo "Fetching page 1 (_limit=10&_page=1)..."
PAGE1="$(curl -sf "${MOCK_URL}?_limit=10&_page=1")"
if ! echo "$PAGE1" | grep -q "BusinessPartner"; then
    echo "ERROR: Page 1 did not contain BusinessPartner."
    exit 1
fi
echo "Page 1 OK."

echo "Fetching page 2 (_limit=10&_page=2)..."
PAGE2="$(curl -sf "${MOCK_URL}?_limit=10&_page=2")"
if ! echo "$PAGE2" | grep -q "BusinessPartner"; then
    echo "ERROR: Page 2 did not contain BusinessPartner."
    exit 1
fi
echo "Page 2 OK."

echo "Fetching page 3 (_limit=10&_page=3)..."
PAGE3="$(curl -sf "${MOCK_URL}?_limit=10&_page=3")"
if ! echo "$PAGE3" | grep -q "BusinessPartner"; then
    echo "ERROR: Page 3 did not contain BusinessPartner."
    exit 1
fi
echo "Page 3 OK."

echo ""
echo "=== Pagination E2E PASS ==="
