# Plan: v101.3.0 — OData ページネーション自動追跡

## 実装順序

### Step 1: `runes/sap-odata/pagination.fav` — 新規作成

以下の内容で新規ファイルを作成する:

```favnir
-- runes/sap-odata/pagination.fav
-- SAP OData ページネーション追跡ヘルパー（v101.3.0）
-- use sap_odata.types は不要（SapConfig / ODataParams を使用しない）

-- @odata.nextLink フィールドを JSON レスポンス文字列から抽出する
-- フィールドが存在しない場合は "" を返す（ページ終端を示す）
public fn odata_next_link(json: String) -> String {
    match Json.parse(json) {
        some(v) -> match Json.get_string(v, "@odata.nextLink") {
            some(link) -> link
            none -> ""
        }
        none -> ""
    }
}

-- 次ページが存在するか確認する
-- odata_next_link が "" でない場合に true を返す
public fn odata_has_next_page(json: String) -> Bool {
    String.length(odata_next_link(json)) > 0
}
```

### Step 2: `runes/sap-odata/sap_odata.fav` — use + re-export 追加

既存の `use sap_odata.parser` の後に `use sap_odata.pagination` を追加する。
既存のパーサー re-export セクションの後に以下を追加する:

```favnir
use sap_odata.pagination
```

```favnir
-- ページネーション re-export（v101.3.0〜）
public fn odata_next_link(json: String) -> String {
    pagination.odata_next_link(json)
}
public fn odata_has_next_page(json: String) -> Bool {
    pagination.odata_has_next_page(json)
}
```

### Step 3: `CHANGELOG.md` — v101.3.0 エントリ追加

最上部に追加する。

### Step 4: `fav/Cargo.toml` — バージョン更新

`version = "101.2.0"` → `version = "101.3.0"` に変更する。

### Step 5: `fav/src/driver.rs` — テストモジュール追加

`mod v101200_tests { ... }` の直後に `mod v101300_tests` を追加する。
driver.rs 内の全 `101.2.0` 文字列を `101.3.0` に一括置換する。

- テスト 1: `pagination_fav_has_odata_next_link`
  - `include_str!("../../runes/sap-odata/pagination.fav").contains("public fn odata_next_link")`
- テスト 2: `pagination_fav_has_odata_has_next_page`
  - `include_str!("../../runes/sap-odata/pagination.fav").contains("public fn odata_has_next_page")`

### Step 6: `versions/current.md` — v101.3.0 に更新

- 「最終更新」行を `2026-09-06 (v101.3.0)` に更新する
- 「最新安定版」を `v101.3.0` に更新する

### Step 7: `cargo test` — 全テスト通過確認

`cargo test -j 8 -- --test-threads=1` で 4,309 tests, 0 failures を確認する。

### Step 8: CI チェック

- `cargo clippy --locked -- -D warnings` が pass することを確認する
- `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する
