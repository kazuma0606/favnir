# Tasks: v100.5.0 — Docker E2E 実証

Status: 未着手

---

## T0: 着手前確認

- [ ] `fav/Cargo.toml` の version が `100.4.0` であることを確認する
- [ ] `fav/src/driver.rs` に `mod v100400_tests` が存在することを確認する
- [ ] `infra/e2e-demo/sap-odata/mock/db.json` が存在することを確認する
- [ ] `infra/e2e-demo/sap-odata/docker-compose.yml` に `json-server@0.17` が含まれることを確認する
- [ ] `cargo test -j 1 -- --test-threads=1` で現在 4,289 tests pass であることを確認する

---

## T1: `infra/e2e-demo/sap-odata/scripts/run-e2e.sh` — 新規作成

- [ ] `scripts/run-e2e.sh` を新規作成する（Docker Compose 起動 → health check ループ → pipeline 実行案内）
- [ ] 実行権限を付与する（`git update-index --chmod=+x infra/e2e-demo/sap-odata/scripts/run-e2e.sh`）

---

## T2: `CHANGELOG.md` — エントリ追加

- [ ] v100.5.0 エントリを CHANGELOG.md 最上部に追加する
  - Added: `infra/e2e-demo/sap-odata/scripts/run-e2e.sh`（E2E ローカル実行スクリプト）
  - Added: `mod v100500_tests`（2 テスト）

---

## T3: `fav/Cargo.toml` — バージョン更新

- [ ] `version = "100.4.0"` → `version = "100.5.0"` に変更する

---

## T4: `fav/src/driver.rs` — テストモジュール追加

- [ ] `mod v100500_tests` を追加する
- [ ] `sap_e2e_mock_data_files_exist`: `mock/` ディレクトリの 3 ファイル（BusinessPartnerCollection.json / SalesOrderCollection.json / db.json）がすべて存在することを確認するテストを追加する
- [ ] `sap_e2e_docker_compose_has_json_server`: `docker-compose.yml` に `json-server@0.17` が含まれることを確認するテストを追加する（バージョン固定の確認）
- [ ] `contains("version = \"100.4.0\"")` を `contains("version = \"100.5.0\"")` に一括更新する（`replace_all`）
- [ ] `contains("100.4.0")` (prefix なし) を `contains("100.5.0")` に一括更新する（`cargo_toml_version_is_100_X_0` テスト群）

---

## T5: ビルド & テスト

- [ ] `cargo build` が成功することを確認する
- [ ] `cargo test -j 1 -- --test-threads=1` で 4,291 tests, 0 failures を確認する

---

## T6: 最終 CI チェック

- [ ] `cargo clippy --locked -- -D warnings` が pass することを確認する（CI と同じフラグ）
- [ ] `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- [ ] `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する
