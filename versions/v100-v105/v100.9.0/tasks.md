# Tasks: v100.9.0 — 安定化・コードフリーズ

Status: COMPLETE

---

## T0: 着手前確認

- [x] `fav/Cargo.toml` の version が `100.8.0` であることを確認する
- [x] `fav/src/driver.rs` に `mod v100800_tests` が存在することを確認する
- [x] `runes/sap-odata/parser.fav` に `parse_sap_error` が含まれることを確認する
- [x] `runes/sap-odata/client.fav` に `odata_create` が含まれることを確認する
- [x] `runes/sap-odata/types.fav` に `SapApiError` が含まれることを確認する

---

## T1: `fav/Cargo.toml` — バージョン更新

- [x] `version = "100.8.0"` → `version = "100.9.0"` に変更する

---

## T2: `CHANGELOG.md` — v100.9.0 エントリ追加

- [x] 最上部に v100.9.0 エントリを追加する
  - [x] 「SAP Integration スプリント（v100.1.0〜v100.8.0）コードフリーズ」を記載する
  - [x] 「全テスト通過確認（4,299 tests, 0 failures）」を記載する

---

## T3: `fav/src/driver.rs` — テストモジュール追加

- [x] `mod v100800_tests { ... }` の直後に `mod v100900_tests` を追加する
- [x] `cargo_toml_version_is_100_9_0` テストを追加する
  - [x] `include_str!("../Cargo.toml").contains("version = \"100.9.0\"")` を確認する
- [x] `sap_integration_sprint_complete` テストを追加する
  - [x] `parser.fav` に `"public fn parse_sap_error"` が含まれることを確認する
  - [x] `parser.fav` に `"public fn odata_extract_value"` が含まれることを確認する
  - [x] `parser.fav` に `"public fn odata_parse_count"` が含まれることを確認する
  - [x] `client.fav` に `"public fn odata_create"` が含まれることを確認する
  - [x] `client.fav` に `"public fn odata_update"` が含まれることを確認する
  - [x] `client.fav` に `"public fn odata_delete"` が含まれることを確認する
  - [x] `types.fav` に `"public type SapApiError"` が含まれることを確認する
- [x] driver.rs 内の `contains("version = \"100.8.0\"")` を `contains("version = \"100.9.0\"")` に一括更新する
- [x] driver.rs 内の `contains("100.8.0")` を `contains("100.9.0")` に一括更新する

---

## T4: `versions/current.md` — 次バージョン欄更新

- [x] 次バージョン欄を `v101.0.0` に更新する

---

## T5: ビルド & テスト

- [x] `cargo build` が成功することを確認する
- [x] `cargo test -j 8 -- --test-threads=1` で 4,299 tests, 0 failures を確認する

---

## T6: 最終 CI チェック（コードフリーズ確認）

- [x] `cargo clippy --locked -- -D warnings` が pass することを確認する（CI と同じフラグ）
- [x] `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- [x] `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する

---

## Notes

- `site/` MDX 更新: 不要（安定化バージョンのため、新機能追加なし）
