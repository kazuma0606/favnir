# Spec: v100.5.0 — Docker E2E 実証

## Background

v100.3.0 で `json-server` ベースの mock サーバーを構築した。
v100.5.0 では「mock サーバーが起動できる状態にあること」を driver.rs テストで確認し、
ローカル E2E 実行用シェルスクリプト `scripts/run-e2e.sh` を追加する。

`pipeline.fav` が `import rune "sap-odata"` と `import rune "s3"` を使用する高レベル抽象を
持つため、実際の Docker E2E 実行（`fav run pipeline.fav`）は将来の v100.7〜v100.9 スコープとする。
本バージョンは「E2E 実証インフラが揃っていること」の静的確認と、
ローカル実行手順書の作成に留める。

## Goals

1. `infra/e2e-demo/sap-odata/scripts/run-e2e.sh` を新規作成する（Docker Compose 起動 → health check → pipeline 実行の手順をスクリプト化）
2. driver.rs に E2E インフラ確認テスト 2 件を追加する

## テスト詳細

### `sap_e2e_mock_data_files_exist`

mock データファイル（BusinessPartnerCollection.json / SalesOrderCollection.json / db.json）が
すべて存在することを確認する。

```rust
fn sap_e2e_mock_data_files_exist() {
    let base = "../infra/e2e-demo/sap-odata/mock";
    for name in &["BusinessPartnerCollection.json", "SalesOrderCollection.json", "db.json"] {
        let path = format!("{}/{}", base, name);
        assert!(
            std::path::Path::new(&path).exists(),
            "mock file should exist: {}", path
        );
    }
}
```

### `sap_e2e_docker_compose_has_json_server`

`docker-compose.yml` が `json-server@0.17`（バージョン固定済み）を使用していることを確認する。

```rust
fn sap_e2e_docker_compose_has_json_server() {
    let src = std::fs::read_to_string(
        "../infra/e2e-demo/sap-odata/docker-compose.yml",
    )
    .expect("docker-compose.yml should be readable");
    assert!(
        src.contains("json-server@0.17"),
        "docker-compose.yml should use json-server@0.17"
    );
}
```

> `docker_compose_uses_json_server`（v100.3.0）は `json-server` の存在のみを確認。
> 本テストは `json-server@0.17` とバージョン固定の確認まで行う（より厳密）。

## scripts/run-e2e.sh の内容

```bash
#!/usr/bin/env bash
set -euo pipefail

COMPOSE="infra/e2e-demo/sap-odata/docker-compose.yml"
URL="http://localhost:4004/BusinessPartnerCollection"

echo "=== SAP OData E2E Demo ==="
echo "Starting mock server..."
docker compose -f "$COMPOSE" up -d sap-mock

echo "Waiting for mock server..."
for i in $(seq 1 30); do
    if curl -sf "$URL" > /dev/null 2>&1; then
        echo "Mock server ready."
        break
    fi
    sleep 1
done
curl -sf "$URL" > /dev/null 2>&1 || { echo "ERROR: Mock server did not start in time."; exit 1; }

echo "Mock data available at: $URL"
echo "Run pipeline with: fav run infra/e2e-demo/sap-odata/pipeline.fav"
echo ""
echo "To stop: docker compose -f $COMPOSE down"
```

## テスト数

現在: 4,289 → 目標: **4,291**（+2）

## Files to modify

| ファイル | 変更内容 |
|---|---|
| `infra/e2e-demo/sap-odata/scripts/run-e2e.sh` | 新規作成（E2E ローカル実行スクリプト） |
| `fav/src/driver.rs` | `mod v100500_tests` 追加（2 テスト） |
| `fav/Cargo.toml` | version `100.4.0` → `100.5.0` |
| `CHANGELOG.md` | v100.5.0 エントリ追加 |

> サイト MDX の変更は不要。

## Success Criteria

- `sap_e2e_mock_data_files_exist` pass: 3 ファイルすべて `../infra/e2e-demo/sap-odata/mock/` に存在
- `sap_e2e_docker_compose_has_json_server` pass: `docker-compose.yml` に `json-server@0.17` が含まれる
- `scripts/run-e2e.sh` が存在し実行権限を持つ
- `cargo test -j 1 -- --test-threads=1` で 4,291 tests, 0 failures
