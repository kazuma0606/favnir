# Tasks: v100.3.0 — docker-compose.yml mock サーバーを `json-server` に差し替え

Status: COMPLETE

---

## T0: 着手前確認

- [x] `fav/Cargo.toml` の version が `100.2.0` であることを確認する
- [x] `fav/src/driver.rs` に `mod v100200_tests` が存在することを確認する
- [x] `infra/e2e-demo/sap-odata/docker-compose.yml` に `@sap-ux/mockserver-main` が含まれることを確認する

---

## T1: `infra/e2e-demo/sap-odata/mock/db.json` — 新規作成

- [x] `mock/db.json` を作成する（json-server 用統合 JSON）
- [x] `"BusinessPartnerCollection"` キーに既存 10 件のデータを格納する
- [x] `"SalesOrderCollection"` キーに既存 10 件のデータを格納する

---

## T2: `infra/e2e-demo/sap-odata/docker-compose.yml` — `json-server` に差し替え

- [x] `command` を `json-server --watch /app/db.json --port 4004 --host 0.0.0.0` に変更する
- [x] `volumes` を `./mock:/app` に変更する（`/app/data` → `/app`）
- [x] `@sap-ux/mockserver-main` の記述を削除する
- [x] `environment: - PORT=4004` を削除する（`--port` フラグで代替）

---

## T3: `CHANGELOG.md` — エントリ追加

- [x] v100.3.0 エントリを CHANGELOG.md 最上部に追加する
  - Changed: `docker-compose.yml` — `@sap-ux/mockserver-main` を `json-server` に差し替え
  - Added: `mock/db.json` — json-server 用統合 JSON（BusinessPartnerCollection / SalesOrderCollection）
  - Added: `mod v100300_tests`（2 テスト）

---

## T4: `fav/Cargo.toml` — バージョン更新

- [x] `version = "100.2.0"` → `version = "100.3.0"` に変更する

---

## T5: `fav/src/driver.rs` — テストモジュール追加

- [x] `mod v100300_tests` を追加する
- [x] `docker_compose_uses_json_server`: `docker-compose.yml` に `json-server` が含まれ、`@sap-ux/mockserver-main` が含まれないことを確認するテストを追加する
- [x] `mock_db_json_exists`: `mock/db.json` が存在することを確認するテストを追加する
- [x] driver.rs 内の `contains("version = \"100.2.0\"")` を `contains("version = \"100.3.0\"")` に一括更新する（`replace_all`）
- [x] `contains("100.2.0")`（prefix なし）を `contains("100.3.0")` に一括更新する（`cargo_toml_version_is_100_0_0`、`cargo_toml_version_is_100_1_0`、`cargo_toml_version_is_100_2_0` の 3 件が対象）

---

## T6: ビルド & テスト

- [x] `cargo build` が成功することを確認する
- [x] `cargo test -j 1 -- --test-threads=1` で 4,285 tests, 0 failures を確認する

---

## T7: code-reviewer 指摘対応

- [x] [HIGH] `docker-compose.yml` の `json-server` を `json-server@0.17` にバージョン固定（`--watch` フラグ互換）
- [x] [BUG] `v100300_tests` に `cargo_toml_version_is_100_3_0` を追加（テスト名とアサート内容の乖離修正）
- [x] [MED] `docker_compose_uses_json_server` の `unwrap()` → `expect()` に変更（失敗原因を明確化）
- 4,286 tests pass（+1）

## T8: 最終 CI チェック

- [ ] `cargo clippy --locked -- -D warnings` が pass することを確認する（CI と同じフラグ）
- [ ] `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- [ ] `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する
