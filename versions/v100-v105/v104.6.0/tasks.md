# v104.6.0 Tasks — `favnir4-showcase` E2E デモ更新

Date: 2026-09-10
Status: COMPLETE

---

## T0: 事前確認

- [x] `fav/Cargo.toml` の version が `104.0.0` であることを確認する
- [x] `fav/src/driver.rs` に `mod v104500_tests` が存在することを確認する
- [x] `cargo test -- --test-threads=1` で現在のベース数が 4380 であることを確認する
- [x] `infra/e2e-demo/favnir4-showcase/pipeline.fav` が存在することを確認する
- [x] `fav/tmp/hello.fav` が存在することを確認する

## T1: infra/e2e-demo/favnir4-showcase/ ファイル作成

- [x] `api.fav` を新規作成する（`api SapShowcaseApi` + GET /business-partners / GET /sales-orders）
- [x] `products/` ディレクトリを作成する
- [x] `products/business_partner_product.fav` を新規作成する（`data_product BusinessPartnerProduct`）
- [x] `products/sales_order_product.fav` を新規作成する（`data_product SalesOrderProduct`）
- [x] `docker-compose.yml` を新規作成する（sap-mock + favnir-runner）
- [x] `scripts/` ディレクトリを作成する
- [x] `scripts/run-showcase.sh` を新規作成する（6 ステップ、末尾に `ALL PASSED`）
- [x] `scripts/run-showcase.sh` に実行権限を付与する（`chmod +x`）
- [x] `README.md` を更新する（デモ手順追記）

## T2: CHANGELOG 更新

- [x] `CHANGELOG.md` の先頭に v104.6.0 エントリを追加する

## T3: driver.rs に v104600_tests 追加

- [x] `#[cfg(test)]` を 1 つだけ付与する（二重記述しないこと）
- [x] `v104500_tests` の `#[cfg(test)]` 行の直前に挿入する
- [x] `use super::*;` を追加する
- [x] `showcase_run_script_exists`: `../infra/e2e-demo/favnir4-showcase/scripts/run-showcase.sh` が存在する
- [x] `showcase_run_script_has_all_steps`: スクリプトが `"SAP Real-World Platform showcase: ALL PASSED"` を含む

## T4: テスト実行・確認

- [x] `cargo test v104600` で 2/2 PASS を確認する
- [x] `cargo test -- --test-threads=1` で 4382 passed, 0 failures を確認する

## T5: versions/current.md 更新

- [x] 最新安定版を v104.6.0 に更新する

## T6: 最終 CI チェック

- [x] `cargo clippy --locked -- -D warnings` が pass することを確認する（CI と同じフラグ）
- [x] `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- [x] `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する

---

## コードレビュー指摘と対応

### [HIGH] run-showcase.sh — `grep -q "SAP"` が pipeline.fav に不一致でステップ 2 が必ず失敗
- **指摘**: `pipeline.fav` に "SAP" 文字列が存在せず `set -euo pipefail` でスクリプトが中断
- **対応**: `grep -q "Favnir 4.0 Showcase"` に変更（ファイルの実際のヘッダコメントに合わせた）

### [MED] docker-compose.yml — `version:` フィールドが非推奨
- **指摘**: Docker Compose v2 以降では `version:` は obsolete で警告が出る
- **対応**: `version: "3.8"` 行を削除

### [MED] v104600_tests — `use super::*;` が不要
- **指摘**: テストモジュールが `super::*` のシンボルを一切使用していない
- **対応**: `use super::*;` を削除

### [LOW] ステップ 5 のメッセージが SLA と乖離（99.95% vs 99.9%）
- **対応**: `"✓ 99.9% availability"` に修正（sales_order_product.fav の SLA に合わせた）

### [LOW] docker-compose.yml — 認証情報コメントなし
- **対応**: `SAP_USER` / `SAP_PASSWORD` のコメントをコンポーズファイルに追記

---

## 完了条件

- `cargo test v104600` が 2/2 PASS
- `cargo test -- --test-threads=1` で 4382 passed, 0 failures
- `CHANGELOG.md` に v104.6.0 エントリが存在する
- `versions/current.md` が v104.6.0 を指している
