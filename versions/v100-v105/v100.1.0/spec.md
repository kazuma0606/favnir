# Spec: v100.1.0 — `Http.get_with_headers` VM 実装

## Background

`runes/sap-odata/client.fav` の `basic_auth_request` 等の関数が
`Http.get_with_headers(url, List<(String,String)>)` を呼び出しているが、
`fav/src/backend/vm.rs` に対応するディスパッチエントリが存在しない。

そのため `fav run pipeline.fav` を実行すると「unknown builtin」ランタイムエラーが発生する。

既存の `Http.get_raw_headers` は引数型が `Map<String,String>`（`VMValue::Record`）だが、
Favnir で `List<(String,String)>` と書いたリストはタプルリスト
（`VMValue::List` of `VMValue::Record{_0, _1}`）として VM に渡されるため、
別のディスパッチエントリが必要。

## Goals

- `vm.rs` に `"Http.get_with_headers"` ディスパッチを追加する
- 引数: `url: String`, `headers: List<(String,String)>`
- 戻り値: `Result<String, String>`（成功時はレスポンスボディ文字列）
- テスト 2 件を `driver.rs` に追加する（合計 4,279 + 2 = 4,281）

## API シグネチャ

```
Http.get_with_headers(url: String, headers: List<(String,String)>) -> Result<String, String>
```

Favnir 呼び出し例（`runes/sap-odata/client.fav` より）:

```
fn odata_list(cfg: SapConfig, entity_set: String, params: ODataParams) -> Result<String, String> {
    bind url  <- Result.ok(build_odata_url(cfg.base_url, entity_set, params))
    bind resp <- Http.get_with_headers(url, [
        ("Authorization", basic_auth_header(cfg.username, cfg.password)),
        ("Accept",        "application/json"),
        ("sap-client",    cfg.client)
    ])
    Result.ok(resp)
}
```

## VM 実装詳細

Favnir のタプル `(a, b)` は `VMValue::Record` で `_0`/`_1` フィールドに格納される。
`List<(String,String)>` は `VMValue::List` of such records。

```rust
"Http.get_with_headers" => {
    if args.len() != 2 {
        return Err("Http.get_with_headers requires 2 arguments".to_string());
    }
    let mut it = args.into_iter();
    let url = vm_string(it.next().unwrap(), "Http.get_with_headers url")?;
    let header_list = match it.next().unwrap() {
        VMValue::List(fl) => fl,
        other => {
            return Err(format!(
                "Http.get_with_headers expects List<(String,String)> headers, got {}",
                vmvalue_type_name(&other)
            ));
        }
    };
    let mut req = ureq::get(&url);
    for item in header_list.iter() {
        if let VMValue::Record(rec) = item {
            let k = match rec.get("_0") {
                Some(VMValue::Str(s)) => s.clone(),
                _ => return Err("Http.get_with_headers: header key must be String".to_string()),
            };
            let v = match rec.get("_1") {
                Some(VMValue::Str(s)) => s.clone(),
                _ => return Err("Http.get_with_headers: header value must be String".to_string()),
            };
            req = req.set(&k, &v);
        }
    }
    match req.call() {
        Ok(resp) => {
            let body = resp
                .into_string()
                .map_err(|e| format!("Http.get_with_headers read error: {}", e))?;
            Ok(ok_vm(VMValue::Str(body)))
        }
        Err(ureq::Error::Status(status, resp)) => {
            let body = resp.into_string().unwrap_or_default();
            Ok(err_vm(VMValue::Str(format!("HTTP {}: {}", status, body))))
        }
        Err(ureq::Error::Transport(err)) => {
            Ok(err_vm(VMValue::Str(err.to_string())))
        }
    }
}
```

## Success Criteria

- `cargo test` で 4,281 tests, 0 failures
- `vm.rs` に `"Http.get_with_headers"` ディスパッチが存在する
- `driver.rs` に `mod v100100_tests`（2 テスト）が存在する
- `cargo clippy --locked -- -D warnings` pass
- `./target/debug/fav fmt --check self/compiler.fav` pass
- `./target/debug/fav fmt --check self/checker.fav` pass

## Files to Modify

| ファイル | 変更内容 |
|---|---|
| `fav/src/backend/vm.rs` | `"Http.get_with_headers"` ディスパッチを `"Http.get_raw_headers"` の直後に追加 |
| `fav/src/driver.rs` | `mod v100100_tests` 追加（2 テスト） |
| `fav/Cargo.toml` | version を `100.0.0` → `100.1.0` に更新 |
| `CHANGELOG.md` | v100.1.0 エントリを追加 |
