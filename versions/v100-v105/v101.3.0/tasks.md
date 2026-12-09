# Tasks: v101.3.0 — OData ページネーション自動追跡

Status: COMPLETE

---

## T0: 着手前確認

- [x] `fav/Cargo.toml` の version が `101.2.0` であることを確認する
- [x] `fav/src/driver.rs` に `mod v101200_tests` が存在することを確認する
- [x] `runes/sap-odata/pagination.fav` が存在しないことを確認する（未作成を確認）

---

## T1: `runes/sap-odata/pagination.fav` — 新規作成

- [x] 新規ファイルを作成する（`use sap_odata.types` から開始）
- [x] `public fn odata_next_link(json: String) -> String` を実装する
  - [x] `Json.parse(json)` を `match` で `some(v)` / `none` に分岐する
  - [x] `some(v)` 側で `Json.get_string(v, "@odata.nextLink")` を `match` する
  - [x] `some(link)` → `link`、`none` → `""` を返す
  - [x] `none` 側（JSON パース失敗）は `""` を返す
- [x] `public fn odata_has_next_page(json: String) -> Bool` を実装する
  - [x] `String.length(odata_next_link(json)) > 0` を返す

---

## T2: `runes/sap-odata/sap_odata.fav` — use + re-export 追加

- [x] `use sap_odata.parser` の行の後に `use sap_odata.pagination` を追加する
- [x] パーサー re-export セクションの後に以下を追加する
  ```favnir
  -- ページネーション re-export（v101.3.0〜）
  public fn odata_next_link(json: String) -> String {
      pagination.odata_next_link(json)
  }
  public fn odata_has_next_page(json: String) -> Bool {
      pagination.odata_has_next_page(json)
  }
  ```

---

## T3: `CHANGELOG.md` — v101.3.0 エントリ追加

- [x] 最上部に v101.3.0 エントリを追加する
  - [x] `pagination.fav` 新規作成（`odata_next_link` / `odata_has_next_page`）を記載する
  - [x] `sap_odata.fav` へ re-export 追加を記載する
- [x] MILESTONE.md: 本バージョンでは更新しない（v102.0.0 宣言バージョンで実施）
- [x] site/ MDX: 本バージョンでは対象外（v101.8.0「SAP HTTP クライアント完全ガイド」で一括実施）

---

## T4: `fav/Cargo.toml` — バージョン更新

- [x] `version = "101.2.0"` → `version = "101.3.0"` に変更する

---

## T5: `fav/src/driver.rs` — テストモジュール追加

- [x] `mod v101200_tests { ... }` の直後に `mod v101300_tests` を追加する
- [x] `pagination_fav_has_odata_next_link` テストを追加する
  - [x] `include_str!("../../runes/sap-odata/pagination.fav").contains("public fn odata_next_link")` を確認する
- [x] `pagination_fav_has_odata_has_next_page` テストを追加する
  - [x] `include_str!("../../runes/sap-odata/pagination.fav").contains("public fn odata_has_next_page")` を確認する
- [x] driver.rs 内の `contains("version = \"101.2.0\"")` を `contains("version = \"101.3.0\"")` に一括更新する
- [x] driver.rs 内の `contains("101.2.0")` を `contains("101.3.0")` に一括更新する

---

## T6: `versions/current.md` — v101.3.0 に更新

- [x] 「最終更新」行を `2026-09-06 (v101.3.0)` に更新する
- [x] 「最新安定版」を `v101.3.0` に更新する

---

## T7: ビルド & テスト

- [x] `cargo build` が成功することを確認する
- [x] `cargo test -j 8 -- --test-threads=1` で 4,309 tests, 0 failures を確認する

---

## T8: 最終 CI チェック

- [x] `cargo clippy --locked -- -D warnings` が pass することを確認する（CI と同じフラグ）
- [x] `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- [x] `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する
