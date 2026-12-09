# v104.5.0 Spec — エラーメッセージ改善

Date: 2026-09-10
Status: 未着手

---

## Background

v104.4.0「fav infer --from sap-mock」が完了した。
v104.5.0 では SAP OData エラーコードを Favnir の診断メッセージとして分かりやすく表示する
`format_sap_odata_error` 関数を追加する。

SAP 側のエラーは HTTP ステータス + SAP 独自エラーコード（例: `/IWFND/MED/004`）+ メッセージの
3 要素で構成される。現在は生の HTTP エラー文字列がそのまま表示されるが、
ユーザーが次に取るべきアクションを示す Hint 付き診断メッセージに変換する。

`SapApiError`（`runes/sap-odata/types.fav`、`code: String` / `message: String`）は
v100.8.0 で定義済み。本バージョンはその Rust 側フォーマット関数を追加する。

---

## Goals

1. `driver.rs` に `format_sap_odata_error(http_status, sap_code, message) -> String` を追加する。
2. `driver.rs` に `sap_error_hint(http_status: u16) -> &'static str` を追加する。
3. `driver.rs` に `v104500_tests`（2 テスト）を追加する。
4. tests = 4378 + 2 = 4380 を達成する。

---

## 出力フォーマット仕様

```
SAP OData Error [E0430]:
  Code:    /IWFND/MED/004
  Message: "Authentication failed"

  Hint: SAP_USER / SAP_PASS が正しく設定されているか確認してください。
        fav doctor --sap で接続設定を確認できます。
```

---

## エラーコード対応表

| HTTP Status | Favnir Error Code | 意味           |
|-------------|-------------------|----------------|
| 401         | E0430             | 認証エラー     |
| 403         | E0431             | 権限エラー     |
| 404         | E0432             | リソース未検出 |
| 503         | E0433             | サービス利用不可 |
| その他      | E0439             | 汎用 SAP エラー |

---

## API 仕様

### `format_sap_odata_error`

```rust
pub fn format_sap_odata_error(http_status: u16, sap_code: &str, message: &str) -> String
```

- HTTP ステータスから Favnir エラーコードを決定する（上記対応表）。
- `SAP OData Error [EXXXX]:` ヘッダ + `Code` / `Message` / `Hint` を含む文字列を返す。

### `sap_error_hint`

```rust
pub fn sap_error_hint(http_status: u16) -> &'static str
```

| http_status | ヒント文字列 |
|-------------|-------------|
| 401         | `"SAP_USER / SAP_PASS が正しく設定されているか確認してください。\n        fav doctor --sap で接続設定を確認できます。"` |
| 403         | `"ユーザーに必要な権限（S_SERVICE 等）が付与されているか確認してください。"` |
| 404         | `"エンティティセット名・エンドポイント URL が正しいか確認してください。"` |
| 503         | `"SAP サービスが起動しているか確認してください。fav doctor --sap を実行してください。"` |
| _           | `"fav doctor --sap で SAP 接続設定を確認してください。"` |

---

## 実装例

```rust
pub fn sap_error_hint(http_status: u16) -> &'static str {
    match http_status {
        401 => "SAP_USER / SAP_PASS が正しく設定されているか確認してください。\n        fav doctor --sap で接続設定を確認できます。",
        403 => "ユーザーに必要な権限（S_SERVICE 等）が付与されているか確認してください。",
        404 => "エンティティセット名・エンドポイント URL が正しいか確認してください。",
        503 => "SAP サービスが起動しているか確認してください。fav doctor --sap を実行してください。",
        _   => "fav doctor --sap で SAP 接続設定を確認してください。",
    }
}

pub fn format_sap_odata_error(http_status: u16, sap_code: &str, message: &str) -> String {
    let fav_code = match http_status {
        401 => "E0430",
        403 => "E0431",
        404 => "E0432",
        503 => "E0433",
        _   => "E0439",
    };
    let hint = sap_error_hint(http_status);
    format!(
        "SAP OData Error [{fav_code}]:\n  Code:    {sap_code}\n  Message: \"{message}\"\n\n  Hint: {hint}\n"
    )
}
```

---

## テスト

`mod v104500_tests` に 2 テストを追加:

1. `format_sap_odata_error_contains_code` — `format_sap_odata_error(401, "/IWFND/MED/004", "Authentication failed")` の出力が `"E0430"` を含む
2. `format_sap_odata_error_contains_hint` — 同出力が `"SAP_USER"` を含む

---

## Error codes

| コード | 意味 |
|--------|------|
| E0430  | SAP OData 認証エラー（401） |
| E0431  | SAP OData 権限エラー（403） |
| E0432  | SAP OData リソース未検出（404） |
| E0433  | SAP OData サービス利用不可（503） |
| E0439  | SAP OData 汎用エラー |

---

## Files to modify

| ファイル | 変更内容 |
|---|---|
| `fav/src/driver.rs` | `sap_error_hint` / `format_sap_odata_error` 追加、`v104500_tests` 追加 |
| `CHANGELOG.md` | v104.5.0 エントリ追加 |
| `versions/current.md` | 最新安定版を v104.5.0 に更新 |

> **Note**: ロードマップは `fav/src/frontend/parser.rs`（エラーコード定義）を修正ファイルとして記載しているが、
> 本バージョンの実装はエラーコードを `format_sap_odata_error` 内のハードコードされた文字列マッピングで管理するため
> `parser.rs` の変更は不要である。新規 AST バリアントの追加もない。

---

## Success Criteria

- [ ] `format_sap_odata_error(401, ...)` が `"E0430"` を含む文字列を返す
- [ ] `sap_error_hint(401)` が `"SAP_USER"` を含む文字列を返す
- [ ] `cargo test v104500` が 2/2 PASS
- [ ] `cargo test -- --test-threads=1` で 4380 passed, 0 failures（ベース 4378 + 2）
