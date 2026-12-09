#!/usr/bin/env bash
# v108.8.0: Mini Smoke Test — Docker Compose で SAP mock を起動して fav run を実行する
# NOTE: Docker が利用できない環境ではこのスクリプトの存在確認（静的テスト）にフォールバックする。
set -euo pipefail

COMPOSE="infra/e2e-demo/sap-odata/docker-compose.yml"

echo "=== Mini Smoke Test ==="
docker compose -f "$COMPOSE" up -d sap-mock

echo "Waiting for SAP mock..."
ready=0
for i in $(seq 1 15); do
  if curl -sf http://localhost:3000/A_BusinessPartner > /dev/null 2>&1; then
    ready=1
    echo "SAP mock is ready."
    break
  fi
  sleep 1
done

if [ "$ready" -eq 0 ]; then
  echo "ERROR: SAP mock did not start within 15 seconds."
  docker compose -f "$COMPOSE" down
  exit 1
fi

echo "Running fav run pipeline.fav..."
./target/debug/fav run infra/e2e-demo/sap-odata/pipeline.fav

echo "=== Mini Smoke: PASSED ==="
docker compose -f "$COMPOSE" down
