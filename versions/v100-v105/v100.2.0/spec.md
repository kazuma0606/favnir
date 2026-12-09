# Spec: v100.2.0 — `Base64.encode` / `Base64.decode` VM 実装

## Background

`runes/sap-odata/client.fav` の `basic_auth_header` 関数が
`Base64.encode(String.concat([username, ":", password]))` を呼び出しているが、
`fav/src/backend/vm.rs` に `"Base64.encode"` ディスパッチが存在しない。

実行時に「unknown builtin」エラーが発生し、Basic 認証ヘッダーを生成できない。

`String.base64_encode`（encode のみ）と `String.base64_decode`（decode、Result を返す）は
すでに vm.rs に実装されている。それぞれのエイリアスとして `Base64.encode` / `Base64.decode`
を追加することで対応する。

## Goals

- `vm.rs` に `"Base64.encode"` ディスパッチを追加する（`String.base64_encode` のエイリアス）
- `vm.rs` に `"Base64.decode"` ディスパッチを追加する（`String.base64_decode` のエイリアス）
- テスト 2 件を `driver.rs` に追加する（合計 4,281 + 2 = 4,283）

## API シグネチャ

```
Base64.encode(s: String) -> String
Base64.decode(s: String) -> Result<List<Int>, String>
```

Favnir 呼び出し例（`runes/sap-odata/client.fav` より）:

```
fn basic_auth_header(username: String, password: String) -> String {
    String.concat(["Basic ", Base64.encode(String.concat([username, ":", password]))])
}
```

## VM 実装詳細

### `Base64.encode`

`String.base64_encode` と同実装。戻り値は `VMValue::Str`（Result ラップなし）。

```rust
"Base64.encode" => {
    if args.len() != 1 {
        return Err("Base64.encode requires 1 argument".to_string());
    }
    let s = vm_string(args.into_iter().next().unwrap(), "Base64.encode")?;
    use base64::Engine;
    Ok(VMValue::Str(
        base64::engine::general_purpose::STANDARD.encode(s.as_bytes()),
    ))
}
```

### `Base64.decode`

`String.base64_decode` と同実装。戻り値は `Result<List<Int>, String>`。

```rust
"Base64.decode" => {
    if args.len() != 1 {
        return Err("Base64.decode requires 1 argument".to_string());
    }
    let s = vm_string(args.into_iter().next().unwrap(), "Base64.decode")?;
    use base64::Engine;
    match base64::engine::general_purpose::STANDARD.decode(s.as_bytes()) {
        Ok(bytes) => {
            let list: Vec<VMValue> =
                bytes.into_iter().map(|b| VMValue::Int(b as i64)).collect();
            Ok(ok_vm(VMValue::List(FavList::new(list))))
        }
        Err(e) => Ok(err_vm(VMValue::Str(e.to_string()))),
    }
}
```

## 挿入位置

`"String.base64_encode"` ブロック（行 14922 付近）の直前に追加する。

## Success Criteria

- `cargo test` で 4,283 tests, 0 failures
- `vm.rs` に `"Base64.encode"` ディスパッチが存在する
- `vm.rs` に `"Base64.decode"` ディスパッチが存在する
- `driver.rs` に `mod v100200_tests`（2 テスト）が存在する
- `cargo clippy --locked -- -D warnings` pass
- `./target/debug/fav fmt --check self/compiler.fav` pass
- `./target/debug/fav fmt --check self/checker.fav` pass

## Files to Modify

| ファイル | 変更内容 |
|---|---|
| `fav/src/backend/vm.rs` | `"Base64.encode"` / `"Base64.decode"` ディスパッチを `"String.base64_encode"` の直前に追加 |
| `fav/src/driver.rs` | `mod v100200_tests` 追加（2 テスト） |
| `fav/Cargo.toml` | version を `100.1.0` → `100.2.0` に更新 |
| `CHANGELOG.md` | v100.2.0 エントリを追加 |
