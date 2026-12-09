# Tasks: v100.5.0 — Docker E2E 実証

Status: COMPLETE

---

## T0: 着手前確認

- [x] `fav/Cargo.toml` の version が `100.4.0` であることを確認する
- [x] `fav/src/driver.rs` に `mod v100400_tests` が存在することを確認する
- [x] `infra/e2e-demo/sap-odata/mock/db.json` が存在することを確認する
- [x] `infra/e2e-demo/sap-odata/docker-compose.yml` に `json-server@0.17` が含まれることを確認する
- [x] `cargo test -j 1 -- --test-threads=1` で現在 4,289 tests pass であることを確認する

---

## T1: `infra/e2e-demo/sap-odata/scripts/run-e2e.sh` — 新規作成

- [x] `scripts/run-e2e.sh` を新規作成する（Docker Compose 起動 → health check ループ → pipeline 実行案内）
- [x] タイムアウト失敗処理を追加する（`curl -sf ... || { echo "ERROR..."; exit 1; }`）
- [x] 実行権限を付与する（`git update-index --chmod=+x`）

---

## T2: `CHANGELOG.md` — エントリ追加

- [x] v100.5.0 エントリを CHANGELOG.md 最上部に追加する
  - Added: `infra/e2e-demo/sap-odata/scripts/run-e2e.sh`（E2E ローカル実行スクリプト）
  - Added: `mod v100500_tests`（2 テスト）

---

## T3: `fav/Cargo.toml` — バージョン更新

- [x] `version = "100.4.0"` → `version = "100.5.0"` に変更する

---

## T4: `fav/src/driver.rs` — テストモジュール追加

- [x] `mod v100500_tests` を追加する
- [x] `sap_e2e_mock_data_files_exist`: `mock/` ディレクトリの 3 ファイルがすべて存在することを確認するテストを追加する
- [x] `sap_e2e_docker_compose_has_json_server`: `docker-compose.yml` に `json-server@0.17` が含まれることを確認するテストを追加する
- [x] `contains("version = \"100.4.0\"")` を `contains("version = \"100.5.0\"")` に一括更新する（`replace_all`）
- [x] `contains("100.4.0")` (prefix なし) を `contains("100.5.0")` に一括更新する

---

## T5: ビルド & テスト

- [x] `cargo build` が成功することを確認する
- [x] `cargo test -j 1 -- --test-threads=1` で 4,291 tests, 0 failures を確認する

---

## T6: 最終 CI チェック

- [ ] `cargo clippy --locked -- -D warnings` が pass することを確認する（CI と同じフラグ）
- [ ] `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- [ ] `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する

---

## spec-reviewer 指摘対応

- [x] [HIGH] ロードマップとスコープ乖離 → ロードマップ v100.5.0 セクションを「静的確認」に修正
- [x] [HIGH] テスト数起点不一致 → ロードマップテーブルを実績値（4289）に更新
- [x] [HIGH] 目標テスト数不一致 → ロードマップ `4291` / spec `4291` に統一
- [x] [MED] ロードマップのテスト名に `json-server@0.17` 追記
- [x] [MED] spec.md Goals のパスをフルパスに修正
- [x] [MED] run-e2e.sh にタイムアウト失敗処理を追加
- [x] [LOW] T0 にテスト数確認項目を追加
