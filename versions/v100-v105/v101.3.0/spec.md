# Spec: v101.3.0 — OData ページネーション自動追跡

## Background

SAP OData は大量データ取得時に `@odata.nextLink` フィールドでページネーションを行う。
現状の `odata_list` は 1 ページ目のみ取得される（`$top` / `$skip` パラメータで制限）。

v101.3.0 では `@odata.nextLink` を扱うユーティリティ関数を `pagination.fav` として新規追加する。
呼び出し側はこれらを使って全ページ取得ループを実装できる。

VM プリミティブの追加は不要（既存の `Json.parse` / `Json.get_string` / `String.length` を使用）。

## Goals

1. `runes/sap-odata/pagination.fav`（新規）に以下を追加する:
   - `public fn odata_next_link(json: String) -> String` — `@odata.nextLink` フィールドを抽出（存在しない場合は `""`）
   - `public fn odata_has_next_page(json: String) -> Bool` — nextLink が存在するか確認
2. `runes/sap-odata/sap_odata.fav` に両関数の re-export を追加する
3. `fav/src/driver.rs` に `mod v101300_tests`（2 件）を追加する
4. `fav/Cargo.toml` のバージョンを `101.3.0` に更新する
5. `CHANGELOG.md` に v101.3.0 エントリを追加する
6. `versions/current.md` を v101.3.0 に更新する

## API 仕様

### odata_next_link

```favnir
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
```

- 入力: `odata_list` / `Http.get_with_headers` などの JSON レスポンス文字列
- 出力: nextLink URL 文字列。フィールド不在または JSON パース失敗時は `""`
- 副作用なし（純粋関数）

### odata_has_next_page

```favnir
-- 次ページが存在するか確認する
-- odata_next_link が "" でない場合に true を返す
public fn odata_has_next_page(json: String) -> Bool {
    String.length(odata_next_link(json)) > 0
}
```

### 利用例（呼び出し側での全ページ取得パターン）

```favnir
-- ユーザーはループロジックで全ページを収集する
bind first_page <- odata_list(cfg, "A_BusinessPartner", params)
-- Result.ok() で Bool / String を Result<T, _> にラップして bind で束縛する
bind has_more   <- Result.ok(pagination.odata_has_next_page(first_page))
bind next_url   <- Result.ok(pagination.odata_next_link(first_page))
-- ... next_url が "" でなければ Http.get_with_headers で次ページを取得する
```

## Success Criteria

- `cargo test -j 8 -- --test-threads=1` で 4,309 tests, 0 failures
- `runes/sap-odata/pagination.fav` に `public fn odata_next_link` が存在する
- `runes/sap-odata/pagination.fav` に `public fn odata_has_next_page` が存在する
- `runes/sap-odata/sap_odata.fav` に両関数の re-export が存在する

## Files to Modify

- `runes/sap-odata/pagination.fav` — 新規作成（`odata_next_link` / `odata_has_next_page`）
- `runes/sap-odata/sap_odata.fav` — `use sap_odata.pagination` 追加 + 両関数 re-export
- `fav/src/driver.rs` — `mod v101300_tests` 追加
- `fav/Cargo.toml` — バージョン更新（101.2.0 → 101.3.0）
- `CHANGELOG.md` — v101.3.0 エントリ追加
- `versions/current.md` — v101.3.0 に更新

## Notes

- **`odata_next_link` シグネチャ変更理由**: ロードマップでは `-> Option<String>` / `Json.get_string_opt` / `Json.parse_unsafe` を使用するコード例を示しているが、これらの VM primitive は Favnir に未実装であるため、`-> String`（存在しない場合 `""` を返す）/ `Json.parse` / `Json.get_string` を使った実装に変更した。`""` をセンチネル値として使用することで、呼び出し側が `String.length(link) > 0` で次ページ存在を判定できる。
- **`odata_fetch_all` / `odata_collect_pages` スコープ除外理由**: ロードマップでは `odata_fetch_all<T>(... parse_fn: fn(String) -> Result<List<T>, String>) -> Result<List<T>, String>` というジェネリック高階関数を示しているが、Favnir の現行型チェッカーはジェネリック関数ポインタパラメータの完全なサポートが未確認であり、再帰実装に必要な `List.concat` / `List.append` の挙動も未検証。v101.3.0 では基盤ユーティリティ（`odata_next_link` / `odata_has_next_page`）のみ実装し、呼び出し側がページループを記述するパターンを採用する。`odata_fetch_all` の実装は v101.3.x 以降での追加を検討する。
- `Json.get_string` は `Option<String>` を返す — `match` で `some(link)` / `none` を処理する
- `Json.parse` は `Option<Json>` を返す — 同じく `match` でネストする
- `pagination.fav` は `use sap_odata.types` は不要（`SapConfig` / `ODataParams` を使用しない）
- VM プリミティブの追加なし、checker.rs の変更なし
- sap_odata.fav の `use sap_odata.pagination` を追加後に re-export を記述する
- MILESTONE.md: 機能バージョンのため更新不要（v102.0.0 宣言バージョンで実施）
- site/ MDX: v101.8.0「SAP HTTP クライアント完全ガイド」で一括実施（本バージョンでは対象外）
