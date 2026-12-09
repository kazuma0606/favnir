# Plan: v101.0.0 — SAP E2E Foundation 1.0 宣言 ★クリーンアップ

## 実装順序

### Step 1: `CHANGELOG.md` — v101.0.0 エントリ追加
- 最上部に以下を追加する:
  ```
  ## [v101.0.0] — 2026-09-06 — SAP E2E Foundation 1.0 宣言

  ### Changed
  - SAP E2E Foundation 1.0 宣言（v100.1.0〜v100.9.0 スプリント完結）
  - `cargo clean` 実施・ビルド生成物整理
  - `fav/tmp/hello.fav` 復元確認
  - 全テスト再確認（4,303 tests, 0 failures）
  - MILESTONE.md に SAP E2E Foundation 1.0 宣言エントリを追加
  ```

### Step 2: `MILESTONE.md` — v101.0.0 エントリ追加
- 既存の最上部エントリ（v100.0.0）の前に v101.0.0 エントリを追加する:
  ```markdown
  ## v101.0.0（2026-09-06）— SAP E2E Foundation 1.0 宣言

  > 「Favnir の SAP 統合が、初めて実際に動いた。
  >
  >  `Http.get_with_headers` が SAP OData に接続し、
  >  `Base64.encode` が認証ヘッダーを生成し、
  >  Docker の mock サーバーが JSON を返し、
  >  `fav run pipeline.fav` がエラーなく終わる。
  >
  >  設計から動作へ——これが、SAP E2E Foundation 1.0 である。」

  **SAP E2E Foundation 1.0** の宣言バージョン。v100.1.0〜v100.9.0 で構築した
  SAP OData HTTP プリミティブ・認証・Docker mock・write 系 API・エラーパーサーの完成を宣言した。
  ```

### Step 3: `fav/Cargo.toml` — バージョン更新
- `version = "100.9.0"` → `version = "101.0.0"` に変更する

### Step 4: `fav/src/driver.rs` — `mod v101000_tests` 追加
- `mod v100900_tests { ... }` の直前に `mod v101000_tests` を追加する
- driver.rs 内の全 `100.9.0` 文字列を `101.0.0` に一括置換する（`replace_all: true`）
- 4 テストを実装する:
  1. `cargo_toml_version_is_101_0_0`: `include_str!("../Cargo.toml").contains("version = \"101.0.0\"")`
  2. `changelog_has_v101_0_0`: `include_str!("../CHANGELOG.md").contains("v101.0.0")`
  3. `milestone_has_sap_e2e_foundation`: `include_str!("../../MILESTONE.md").contains("SAP E2E Foundation")`
  4. `sap_mock_docker_compose_uses_json_server`:
     `include_str!("../../infra/e2e-demo/sap-odata/docker-compose.yml").contains("json-server")`
     （`include_str!` パス基準は `fav/src/`、`../../` = リポジトリルート）

### Step 5: `versions/current.md` — v101.0.0 に更新
- 「最終更新」行を `v101.0.0`（2026-09-06）に更新する
- 「最新安定版」を `v101.0.0` に更新する
- 「進行中バージョン」欄を更新する（次スプリント v101.1.0〜 に変更）
- 「次に切る版」欄を更新する

### Step 6: `cargo clean` — ビルド生成物整理
- `cargo clean` を実施する
- `fav/tmp/hello.fav` の存在を確認し、なければ復元する:
  ```
  fn add(a: Int, b: Int) -> Int { a + b }
  fn main() -> Bool { add(1, 2) == 3 }
  ```

### Step 7: `cargo build` — バイナリ再生成
- `cargo build` を実施して `./target/debug/fav` を再生成する

### Step 8: `cargo test` — 全テスト再確認（cargo clean 後）
- `cargo test -j 8 -- --test-threads=1` で 4,303 tests, 0 failures を確認する

### Step 9: CI チェック（宣言バージョン最終確認）
- `cargo clippy --locked -- -D warnings` が pass することを確認する
- `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する

### Step 10: ロードマップ更新
- `versions/roadmap/roadmap-v100.1-v105.0.md` の Sprint 1 状態を「完了」に更新する
