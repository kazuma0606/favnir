# Plan: v100.7.0 — SAP OData write 系 HTTP プリミティブ追加

## 実装ステップ（依存順）

### Step 1: `fav/src/backend/vm.rs` — 3 プリミティブ追加

`Http.get_with_headers` ブロックの直後に追加する。

**`Http.post_with_headers`** — `(url, body, List<(String,String)>) -> Result<String, String>`:
1. `args.len() != 3` ガードを追加する
2. `url: String`, `body: String`, `header_list: List` を取り出す
3. `header_list` の各タプル `(k, v)` を `ureq::post(&url).set(k, v)` でセットする
4. `.send_string(&body)` で送信する
5. 成功: `ok_vm(VMValue::Str(body_string))` を返す
6. エラー時は `Ok(err_vm(VMValue::Str(msg)))` を返す（`ok_vm` で二重ラップしない）

**`Http.patch_with_headers`** — `(url, body, List<(String,String)>) -> Result<String, String>`:
1. `post_with_headers` と同じ構造
2. `ureq::request("PATCH", &url)` を使用する（`ureq::post` の代わり）

**`Http.delete_with_headers`** — `(url, List<(String,String)>) -> Result<String, String>`:
1. `args.len() != 2` ガードを追加する
2. `url: String`, `header_list: List` を取り出す（body なし）
3. `ureq::delete(&url)` にヘッダーをセットする
4. `.call()` で送信する（body なし）
5. 成功: `ok_vm(VMValue::Str(body_string))` を返す
6. エラー時は `Ok(err_vm(VMValue::Str(msg)))` を返す（`Http.get_with_headers` と同じパターン）

ヘッダーリスト処理ヘルパー（`Http.get_with_headers` と同じパターン）:
- `VMValue::List(fl)` → 各要素を `VMValue::Tuple(items)` として `(k, v)` に展開
- key / value が `String` でなければ `Err(...)` を返す

### Step 2: `fav/src/middle/checker.rs` — 型エントリ追加

`("Http", "check_basic_auth")` の後、Llm セクションの前に追加する:

```rust
| ("Http", "get_with_headers")
| ("Http", "post_with_headers")
| ("Http", "patch_with_headers")
| ("Http", "delete_with_headers") => {
    self.require_network_effect(span);
    Some(Type::Result(
        Box::new(Type::String),
        Box::new(Type::String),
    ))
}
```

### Step 3: `runes/sap-odata/client.fav` — write 系関数追加

`odata_list` 関数の後に 3 関数を追加する:

```favnir
public fn odata_create(cfg: SapConfig, entity_set: String, body: String) -> Result<String, String> {
    bind url <- Result.ok(String.concat([cfg.base_url, "/", entity_set]))
    Http.post_with_headers(url, body, [
        ("Authorization", basic_auth_header(cfg.username, cfg.password)),
        ("sap-client",    cfg.client),
        ("Content-Type",  "application/json"),
        ("Accept",        "application/json")
    ])
}

public fn odata_update(cfg: SapConfig, entity_set: String, key: String, body: String) -> Result<String, String> {
    bind url <- Result.ok(String.concat([cfg.base_url, "/", entity_set, "('", key, "')"]))
    Http.patch_with_headers(url, body, [
        ("Authorization", basic_auth_header(cfg.username, cfg.password)),
        ("sap-client",    cfg.client),
        ("Content-Type",  "application/json"),
        ("Accept",        "application/json")
    ])
}

public fn odata_delete(cfg: SapConfig, entity_set: String, key: String) -> Result<String, String> {
    bind url <- Result.ok(String.concat([cfg.base_url, "/", entity_set, "('", key, "')"]))
    Http.delete_with_headers(url, [
        ("Authorization", basic_auth_header(cfg.username, cfg.password)),
        ("sap-client",    cfg.client),
        ("Accept",        "application/json")
    ])
}
```

### Step 4: `CHANGELOG.md` 更新

v100.7.0 エントリを最上部に追加する。

### Step 5: `fav/Cargo.toml` バージョン更新

`version = "100.6.0"` → `version = "100.7.0"`

### Step 6: `fav/src/driver.rs` — テストモジュール追加

```rust
mod v100700_tests {
    // use super::* は不要（外部シンボル未使用）
    #[test]
    fn http_write_primitives_dispatch_exists() {
        let vm = include_str!("backend/vm.rs");
        assert!(vm.contains("\"Http.post_with_headers\""), "vm.rs should have Http.post_with_headers dispatch");
        assert!(vm.contains("\"Http.patch_with_headers\""), "vm.rs should have Http.patch_with_headers dispatch");
        assert!(vm.contains("\"Http.delete_with_headers\""), "vm.rs should have Http.delete_with_headers dispatch");
    }

    #[test]
    fn odata_client_fav_has_write_functions() {
        let src = std::fs::read_to_string("../runes/sap-odata/client.fav")
            .expect("runes/sap-odata/client.fav should be readable");
        assert!(src.contains("odata_create"), "client.fav should have odata_create");
        assert!(src.contains("odata_update"), "client.fav should have odata_update");
        assert!(src.contains("odata_delete"), "client.fav should have odata_delete");
    }
}
```

### Step 7: バージョン文字列の一括更新

- `contains("version = \"100.6.0\"")` → `contains("version = \"100.7.0\"")` を `replace_all`
- `contains("100.6.0")` (prefix なし) → `contains("100.7.0")` を `replace_all`

### Step 8: ビルド & テスト

`cargo test -j 1 -- --test-threads=1` で 4,295 tests, 0 failures を確認する。
