# Plan: v100.9.0 — 安定化・コードフリーズ

## 実装順序

### Step 1: `fav/Cargo.toml` — バージョン更新
- `version = "100.8.0"` → `version = "100.9.0"` に変更する

### Step 2: `CHANGELOG.md` — v100.9.0 エントリ追加
- 最上部に以下を追加する:
  ```
  ## v100.9.0 — 安定化・コードフリーズ（2026-09-06）
  - SAP Integration スプリント（v100.1.0〜v100.8.0）コードフリーズ
  - 全テスト通過確認（4,299 tests, 0 failures）
  - cargo clippy / fav fmt --check self/ 通過
  - versions/current.md 次バージョン欄を v101.0.0 に更新
  ```

### Step 3: `fav/src/driver.rs` — `mod v100900_tests` 追加
- `mod v100800_tests { ... }` の直後に `mod v100900_tests` を追加する
- driver.rs 内の全 `100.8.0` 文字列を `100.9.0` に一括置換する（`replace_all: true`）
- テスト 1: `cargo_toml_version_is_100_9_0`
  - `include_str!("../Cargo.toml").contains("version = \"100.9.0\"")`
- テスト 2: `sap_integration_sprint_complete`
  - `std::fs::read_to_string("../runes/sap-odata/parser.fav")` で
    `"public fn parse_sap_error"` / `"public fn odata_extract_value"` / `"public fn odata_parse_count"` を確認
  - `std::fs::read_to_string("../runes/sap-odata/client.fav")` で
    `"public fn odata_create"` / `"public fn odata_update"` / `"public fn odata_delete"` を確認
  - `std::fs::read_to_string("../runes/sap-odata/types.fav")` で
    `"public type SapApiError"` を確認

### Step 4: `versions/current.md` — 次バージョン欄更新
- 「次バージョン」「進行中」欄の記述を `v101.0.0` に更新する

### Step 5: `cargo test` — 全テスト通過確認
- `cargo test -j 8 -- --test-threads=1` で 4,299 tests, 0 failures を確認する

### Step 6: CI チェック（コードフリーズ確認）
- `cargo clippy --locked -- -D warnings` が pass することを確認する
- `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する
