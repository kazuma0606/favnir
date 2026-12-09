#!/usr/bin/env bash
# Run from repository root: bash infra/e2e-demo/sap-odata/scripts/run-e2e.sh
set -euo pipefail

COMPOSE="infra/e2e-demo/sap-odata/docker-compose.yml"
URL="http://localhost:4004/BusinessPartnerCollection"

cleanup() { docker compose -f "$COMPOSE" down 2>/dev/null || true; }
trap cleanup EXIT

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

echo ""
echo "=== SAP API Exposure E2E Demo (v102.7.0) ==="
echo "(The following commands are for manual execution. Run each in a separate terminal.)"
echo "SAP data can be exposed as REST API with the following commands:"
echo ""
echo "  # Start API server (run in a separate terminal after mock is ready)"
echo "  fav serve infra/e2e-demo/sap-odata/api.fav --port 8080 --token secret"
echo ""
echo "  # Test the endpoint (run in another terminal)"
echo "  curl -H 'Authorization: Bearer secret' http://localhost:8080/partners"
echo "  curl -H 'Authorization: Bearer secret' http://localhost:8080/partners/BP001"
echo ""
echo "  # Generate Lambda handler"
echo "  fav build --target lambda-api infra/e2e-demo/sap-odata/api.fav --out /tmp/lambda-handler/"
echo ""
echo "  # Output OpenAPI schema"
echo "  fav api-spec infra/e2e-demo/sap-odata/api.fav --format openapi"
