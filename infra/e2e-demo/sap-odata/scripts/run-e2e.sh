#!/usr/bin/env bash
# Run from repository root: bash infra/e2e-demo/sap-odata/scripts/run-e2e.sh
set -euo pipefail

COMPOSE="infra/e2e-demo/sap-odata/docker-compose.yml"
URL="http://localhost:4004/BusinessPartnerCollection"

echo "=== SAP OData E2E Demo ==="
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

echo "Mock data available at: $URL"
echo "Run pipeline with: fav run infra/e2e-demo/sap-odata/pipeline.fav"
echo ""
echo "To stop: docker compose -f $COMPOSE down"
