# Plan: v100.3.0 — docker-compose.yml mock サーバーを `json-server` に差し替え

## 実装ステップ（依存順）

### Step 1: `mock/db.json` 作成

`infra/e2e-demo/sap-odata/mock/db.json` を新規作成する。
既存の `mock/BusinessPartnerCollection.json` と `mock/SalesOrderCollection.json` の
`value` 配列を統合した json-server 形式の JSON。

```json
{
  "BusinessPartnerCollection": [ ...10件... ],
  "SalesOrderCollection": [ ...10件... ]
}
```

### Step 2: `docker-compose.yml` 更新

`infra/e2e-demo/sap-odata/docker-compose.yml` の `sap-mock` サービスを更新する。

変更前:
```yaml
command: >
  sh -c "npm install -g @sap-ux/mockserver-main &&
         mockserver --config /app/config.json"
volumes:
  - ./mock:/app/data
```

変更後:
```yaml
command: >
  sh -c "npm install -g json-server &&
         json-server --watch /app/db.json --port 4004 --host 0.0.0.0"
volumes:
  - ./mock:/app
```

`environment: - PORT=4004` は削除（json-server は `--port` フラグで指定するため不要）。

### Step 3: `CHANGELOG.md` 更新

v100.3.0 エントリを CHANGELOG.md 最上部に追加する。

### Step 4: `fav/Cargo.toml` バージョン更新

`version = "100.2.0"` → `version = "100.3.0"`

### Step 5: `fav/src/driver.rs` — テストモジュール追加

`mod v100300_tests` を追加する。

```rust
#[cfg(test)]
mod v100300_tests {
    #[test]
    fn docker_compose_uses_json_server() {
        let src = std::fs::read_to_string(
            "../infra/e2e-demo/sap-odata/docker-compose.yml"
        ).unwrap();
        assert!(src.contains("json-server"), "docker-compose.yml should use json-server");
        assert!(!src.contains("@sap-ux/mockserver-main"), "old mockserver should be removed");
    }

    #[test]
    fn mock_db_json_exists() {
        assert!(
            std::path::Path::new("../infra/e2e-demo/sap-odata/mock/db.json").exists(),
            "mock/db.json should exist"
        );
    }
}
```

### Step 6: ビルド & テスト

`cargo test -j 1 -- --test-threads=1` で 4,285 tests, 0 failures を確認する。
