# Plan: v100.5.0 — Docker E2E 実証

## 実装ステップ（依存順）

### Step 1: `scripts/run-e2e.sh` 新規作成

`infra/e2e-demo/sap-odata/scripts/run-e2e.sh` を新規作成する。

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

作成後、実行権限を付与する: `chmod +x`（git では `git update-index --chmod=+x` または Write 後に Bash で chmod）

### Step 2: `CHANGELOG.md` 更新

v100.5.0 エントリを最上部に追加する。

### Step 3: `fav/Cargo.toml` バージョン更新

`version = "100.4.0"` → `version = "100.5.0"`

### Step 4: `fav/src/driver.rs` — テストモジュール追加

`mod v100500_tests` を末尾に追加する。

```rust
mod v100500_tests {
    #[test]
    fn sap_e2e_mock_data_files_exist() {
        let base = "../infra/e2e-demo/sap-odata/mock";
        for name in &["BusinessPartnerCollection.json", "SalesOrderCollection.json", "db.json"] {
            let path = format!("{}/{}", base, name);
            assert!(
                std::path::Path::new(&path).exists(),
                "mock file should exist: {}",
                path
            );
        }
    }

    #[test]
    fn sap_e2e_docker_compose_has_json_server() {
        let src = std::fs::read_to_string(
            "../infra/e2e-demo/sap-odata/docker-compose.yml",
        )
        .expect("docker-compose.yml should be readable");
        assert!(
            src.contains("json-server@0.17"),
            "docker-compose.yml should use json-server@0.17 (version-pinned)"
        );
    }
}
```

### Step 5: バージョン文字列の一括更新

- `contains("version = \"100.4.0\"")` → `contains("version = \"100.5.0\"")` を `replace_all`
- `contains("100.4.0")` (prefix なし) → `contains("100.5.0")` を `replace_all`（cargo_toml_version_is_X 系）

### Step 6: ビルド & テスト

`cargo test -j 1 -- --test-threads=1` で 4,291 tests, 0 failures を確認する。
