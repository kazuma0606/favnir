# Tasks: v101.4.0 — タイムアウト / リトライ設定

Status: COMPLETE

---

## T0: 着手前確認

- [x] `fav/Cargo.toml` の version が `101.3.0` であることを確認する
- [x] `fav/src/driver.rs` に `mod v101300_tests` が存在することを確認する
- [x] `runes/sap-odata/types.fav` の `SapConfig` に `timeout_ms` が含まれないことを確認する（未実装を確認）
- [x] `client.fav` は本バージョンのスコープ外であることを確認する（`Http.get_with_headers_timeout` VM primitive 未実装のため。将来版で対応）

---

## T1: `runes/sap-odata/types.fav` — SapConfig 拡張 + sap_config_default 追加

- [x] `SapConfig` 型定義に `timeout_ms: Int` を追加する
- [x] `SapConfig` 型定義に `max_retry: Int` を追加する
- [x] `sap_config_from_env` の `Result.ok(SapConfig { ... })` に `timeout_ms: 30000` を追加する
- [x] `sap_config_from_env` の `Result.ok(SapConfig { ... })` に `max_retry: 3` を追加する
- [x] `sap_config_from_env` の直後に `sap_config_default` を追加する
  ```favnir
  public fn sap_config_default(base_url: String, client: String, username: String, password: String) -> SapConfig {
      SapConfig {
          base_url,
          client,
          username,
          password,
          auth:       "basic",
          timeout_ms: 30000,
          max_retry:  3
      }
  }
  ```

---

## T2: `runes/sap-odata/sap_odata.fav` — sap_config_default re-export 追加

- [x] 既存の `sap_config_from_env` re-export の直後に `sap_config_default` の re-export を追加する
  ```favnir
  public fn sap_config_default(base_url: String, client: String, username: String, password: String) -> SapConfig {
      types.sap_config_default(base_url, client, username, password)
  }
  ```

---

## T3: `CHANGELOG.md` — v101.4.0 エントリ追加

- [x] 最上部に `## [v101.4.0]` ヘッダーでエントリを追加する
  - [x] `SapConfig` に `timeout_ms` / `max_retry` フィールド追加を記載する
  - [x] `sap_config_from_env` 更新（デフォルト値設定）を記載する
  - [x] `sap_config_default` 追加を記載する
  - [x] `sap_odata.fav` への re-export 追加を記載する
- [x] `CHANGELOG.md` 最上部に `## [v101.4.0]` ヘッダーが正しく追加されたことを確認する
- [x] MILESTONE.md: 本バージョンでは更新しない（v102.0.0 宣言バージョンで実施）
- [x] site/ MDX: 本バージョンでは対象外（v101.8.0「SAP HTTP クライアント完全ガイド」で一括実施）

---

## T4: `fav/Cargo.toml` — バージョン更新

- [x] `version = "101.3.0"` → `version = "101.4.0"` に変更する

---

## T5: `fav/src/driver.rs` — テストモジュール追加

- [x] `mod v101300_tests { ... }` の直後に `mod v101400_tests` を追加する
- [x] `types_fav_has_sap_config_timeout_ms` テストを追加する
  - [x] `include_str!("../../runes/sap-odata/types.fav").contains("timeout_ms")` を確認する
- [x] `types_fav_has_sap_config_default` テストを追加する
  - [x] `include_str!("../../runes/sap-odata/types.fav").contains("public fn sap_config_default")` を確認する
- [x] driver.rs 内の `contains("version = \"101.3.0\"")` を `contains("version = \"101.4.0\"")` に一括更新する（先に実施）
- [x] driver.rs 内の残存する `contains("101.3.0")` を `contains("101.4.0")` に一括更新する（後に実施）
  - NOTE: バージョン数値の一括置換は既存テスト関数名（`v101300_tests` 等）に影響しない文字列のみ対象

---

## T6: `versions/current.md` — v101.4.0 に更新

- [x] 「最終更新」行を `2026-09-06 (v101.4.0)` に更新する
- [x] 「最新安定版」を `v101.4.0` に更新する

---

## T7: ビルド & テスト

- [x] `cargo build` が成功することを確認する
- [x] `cargo test -j 8 -- --test-threads=1` で 4,311 tests, 0 failures を確認する

---

## T8: 最終 CI チェック

- [x] `cargo clippy --locked -- -D warnings` が pass することを確認する（CI と同じフラグ）
- [x] `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- [x] `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する
