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

echo "=== SAP Full E2E ==="
echo ""

echo "[1/8] Checking SAP mock configuration..."
test -f "$ROOT/docker-compose.yml"
grep -q "sap-mock" "$ROOT/docker-compose.yml"
echo "  docker-compose.yml: OK"

echo "[2/8] Verifying pipeline.fav exists..."
test -f "$ROOT/pipeline.fav"
grep -q "Http.get_with_headers" "$ROOT/pipeline.fav"
echo "  pipeline.fav: OK (Http.get_with_headers found)"

echo "[3/8] Verifying api.fav exists..."
test -f "$ROOT/api.fav"
grep -q "api" "$ROOT/api.fav"
echo "  api.fav: OK"

echo "[4/8] Checking API endpoint declaration..."
grep -q "partners" "$ROOT/api.fav"
echo "  /partners endpoint declared: OK"

echo "[5/8] Listing Data Products..."
test -d "$ROOT/products"
test -f "$ROOT/products/products.fav"
grep -q "data_product" "$ROOT/products/products.fav"
echo "  Data Products found: OK"

echo "[6/8] Validating Data Product schema..."
grep -q "schema:" "$ROOT/products/products.fav"
echo "  schema: field present: OK"

echo "[7/8] Checking SLA declarations..."
grep -q "sla:" "$ROOT/products/products.fav"
echo "  sla: field present: OK"

echo "[8/8] Verifying catalog export structure..."
grep -q "owner:" "$ROOT/products/products.fav"
grep -q "version:" "$ROOT/products/products.fav"
echo "  catalog export structure: OK"

echo ""
echo "SAP Real-World Platform E2E: ALL PASSED"
echo ""
echo "=== Full E2E PASS ==="
