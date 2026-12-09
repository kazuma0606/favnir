# v104.5.0 Plan — エラーメッセージ改善

Date: 2026-09-10
Status: 未着手

---

## 実装ステップ

### Step 1: 事前確認

- `fav/Cargo.toml` の version が `104.0.0` であることを確認する（v104.x.0 はパッチバージョンのため更新不要）
- `fav/src/driver.rs` に `mod v104400_tests` が存在することを確認する
- `fav/tmp/hello.fav` が存在することを確認する

### Step 2: driver.rs に sap_error_hint / format_sap_odata_error を追加

`cmd_infer_sap_mock` の直後（`/// Delta / Iceberg` コメントの直前）に追加する。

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

### Step 3: CHANGELOG 更新

`CHANGELOG.md` の先頭に v104.5.0 エントリを追加する。

### Step 4: driver.rs に v104500_tests 追加

- `#[cfg(test)]` を 1 つだけ付与する
- `v104400_tests` の `#[cfg(test)]` 行の直前に挿入する
- `use super::*;` を追加する

```rust
#[cfg(test)]
mod v104500_tests {
    use super::*;
    #[test]
    fn format_sap_odata_error_contains_code() {
        let out = format_sap_odata_error(401, "/IWFND/MED/004", "Authentication failed");
        assert!(out.contains("E0430"), "output must contain E0430 for 401");
    }
    #[test]
    fn format_sap_odata_error_contains_hint() {
        let out = format_sap_odata_error(401, "/IWFND/MED/004", "Authentication failed");
        assert!(out.contains("SAP_USER"), "output must contain SAP_USER hint for 401");
    }
}
```

### Step 5: テスト実行

- `cargo test v104500` で 2/2 PASS を確認する
- `cargo test -- --test-threads=1` で 4380 passed, 0 failures を確認する

### Step 6: versions/current.md 更新

最新安定版を v104.5.0 に更新する。

### Step 7: CI チェック

- `cargo clippy --locked -- -D warnings`
- `./target/debug/fav fmt --check self/compiler.fav`
- `./target/debug/fav fmt --check self/checker.fav`

---

## 注意事項

- `format_sap_odata_error` は純粋な文字列フォーマット関数（IO なし）→ テストが簡潔
- `sap_error_hint` は `&'static str` を返す（ヒープアロケーションなし）
- `cmd_infer_sap_mock` の直後に挿入するため `/// Delta / Iceberg` コメント行を目印にする
- `v104500_tests` は `v104400_tests` の `#[cfg(test)]` 行の直前に挿入する
- `fav/src/frontend/parser.rs` の変更は不要（ロードマップ記載は過剰）。エラーコードは `format_sap_odata_error` 内でハードコードで管理する
- `error_catalog.rs` はこのプロジェクトに存在しない（spec-reviewer 指摘は誤検知）
