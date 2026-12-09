# v109.1.0 Spec — Docker Compose E2E 基盤整備

Date: 2026-09-15
Status: DRAFT

---

## Background

v108.8.0 で `run-mini-smoke.sh` によるミニスモークテストを実装した。
v109.1.0 では既存の `infra/e2e-demo/sap-odata/docker-compose.yml` を本格的な E2E テスト用に整備する。

具体的には以下の 2 点を実施する:
1. `docker-compose.yml` に `healthcheck` を追加し、`favnir-runner` が `sap-mock` の起動を待つように設定する
2. `docker_compose_e2e_path` スタブ関数を `driver.rs` に追加する

---

## Goals

1. `infra/e2e-demo/sap-odata/docker-compose.yml` を更新する。
   - `sap-mock` サービスに `healthcheck` を追加する（`wget -qO-` で `/A_BusinessPartner` を確認）
   - `favnir-runner` の `depends_on` を `condition: service_healthy` に変更する
2. `docker_compose_e2e_path` スタブ関数を `fav/src/driver.rs` に追加する。
   - `"infra/e2e-demo/sap-odata/docker-compose.yml"` を返す `&'static str`
3. `mod v109100_tests` を `driver.rs` に追加し、2 テストで動作確認する。

---

## API / 関数シグネチャ

```rust
/// v109.1.0: Docker Compose E2E 基盤整備 — E2E 設定ファイルパスを返す（スタブ）
/// NOTE: v109.1.0 はスタブ実装。後続バージョンで Docker Compose E2E 実行と統合予定。
pub fn docker_compose_e2e_path() -> &'static str {
    "infra/e2e-demo/sap-odata/docker-compose.yml"
}
```

### docker-compose.yml 更新後の構成

```yaml
version: "3.9"
services:
  sap-mock:
    image: node:20-alpine
    working_dir: /app
    command: >
      sh -c "npm install -g json-server@0.17 &&
             json-server --watch /app/db.json --port 4004 --host 0.0.0.0"
    ports:
      - "4004:4004"
    volumes:
      - ./mock:/app
    healthcheck:
      test: ["CMD-SHELL", "wget -qO- http://localhost:4004/A_BusinessPartner || exit 1"]
      interval: 3s
      timeout: 5s
      retries: 10
      start_period: 10s

  favnir-runner:
    image: ghcr.io/favnir/fav:latest
    depends_on:
      sap-mock:
        condition: service_healthy
    environment:
      - SAP_BASE_URL=http://sap-mock:4004
      - SAP_CLIENT=100
      - SAP_USER=demo
      - SAP_PASS=demo
      - SAP_AUTH=basic
```

---

## テスト

```rust
#[cfg(test)]
mod v109100_tests {
    #[test]
    fn docker_compose_e2e_file_exists() {
        assert!(
            std::path::Path::new("../infra/e2e-demo/sap-odata/docker-compose.yml").exists(),
            "docker-compose.yml should exist for E2E tests"
        );
    }
    #[test]
    fn docker_compose_e2e_path_correct() {
        let path = super::docker_compose_e2e_path();
        assert_eq!(
            path,
            "infra/e2e-demo/sap-odata/docker-compose.yml",
            "docker_compose_e2e_path should return exact compose file path"
        );
    }
}
```

---

## site/ MDX ファイル

なし（本バージョンはインフラ整備のみ、ドキュメント更新は不要）

---

## Success Criteria

- `docker_compose_e2e_path` が `fav/src/driver.rs` に存在する
- `infra/e2e-demo/sap-odata/docker-compose.yml` の `sap-mock` サービスに `healthcheck` が存在する
- `infra/e2e-demo/sap-odata/docker-compose.yml` の `favnir-runner` の `depends_on` が `condition: service_healthy` を含む
- `cargo test v109100 --bin fav` が 2/2 PASS
- `cargo test -j8 -- --test-threads=1` で 4,480 passed, 0 failures
- `CHANGELOG.md` に `[v109.1.0]` エントリが存在する
- `versions/current.md` が v109.1.0 を指している
- `versions/roadmap/roadmap-v109.1-v110.0.md` の v109.1.0 行が「完了」
- `versions/roadmap/roadmap-v105.1-v110.0.md` の v109.1.0 行が「完了」

---

## Files to Modify

| ファイル | 変更内容 |
|---|---|
| `infra/e2e-demo/sap-odata/docker-compose.yml` | `sap-mock` に `healthcheck` 追加、`favnir-runner` の `depends_on` に `condition: service_healthy` 追加 |
| `fav/src/driver.rs` | `docker_compose_e2e_path` 関数追加 + `mod v109100_tests` 追加 |
| `CHANGELOG.md` | v109.1.0 エントリ追加 |
| `versions/current.md` | 最新安定版・進行中バージョン・次に切る版・インストールコマンド更新 |
| `versions/roadmap/roadmap-v109.1-v110.0.md` | v109.1.0 行を「完了」に更新 |
| `versions/roadmap/roadmap-v105.1-v110.0.md` | v109.1.0 行を「完了」に更新 |
