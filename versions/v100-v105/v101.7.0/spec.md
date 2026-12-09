# Spec: v101.7.0 — `Http.post_with_headers` / `Http.patch_with_headers` / `Http.delete_with_headers`

## Background

ロードマップ v101.7.0 では `Http.post_with_headers` / `Http.patch_with_headers` / `Http.delete_with_headers`
の 3 プリミティブを追加することが計画されていた。調査の結果、これら 3 プリミティブはすでに
v100.7.0 で vm.rs・checker.rs に実装され、client.fav の `odata_create` / `odata_update` / `odata_delete`
で使用されていることが確認された。

本バージョンでは以下を実施する:
1. **確認テスト追加**: checker.rs の型登録と client.fav での実際の呼び出しを `mod v101700_tests` で検証する
2. **バージョン管理**: CHANGELOG 記録・Cargo.toml バージョン更新

## 確認済み実装状態（v100.7.0 以降）

| 項目 | 状態 |
|---|---|
| `vm.rs`: `Http.post_with_headers` ディスパッチ | ✅ 実装済み（v100.7.0）|
| `vm.rs`: `Http.patch_with_headers` ディスパッチ | ✅ 実装済み（v100.7.0）|
| `vm.rs`: `Http.delete_with_headers` ディスパッチ | ✅ 実装済み（v100.7.0）|
| `checker.rs`: 3 プリミティブの型エントリ | ✅ 実装済み（v100.7.0）|
| `client.fav`: `odata_create`（Http.post_with_headers 使用）| ✅ 実装済み（v100.7.0）|
| `client.fav`: `odata_update`（Http.patch_with_headers 使用）| ✅ 実装済み（v100.7.0）|
| `client.fav`: `odata_delete`（Http.delete_with_headers 使用）| ✅ 実装済み（v100.7.0）|

## Favnir API（既存）

```favnir
-- POST: エンティティ作成
public fn odata_create(cfg: SapConfig, entity_set: String, body: String) -> Result<String, String> {
    bind url <- Result.ok(String.concat([cfg.base_url, "/", entity_set]))
    Http.post_with_headers(url, body, [
        ("Authorization", basic_auth_header(cfg.username, cfg.password)),
        ("sap-client",    cfg.client),
        ("Content-Type",  "application/json"),
        ("Accept",        "application/json")
    ])
}

-- PATCH: エンティティ更新
public fn odata_update(cfg: SapConfig, entity_set: String, key: String, body: String) -> Result<String, String> {
    bind url <- Result.ok(String.concat([cfg.base_url, "/", entity_set, "('", key, "')"]))
    Http.patch_with_headers(url, body, [
        ("Authorization", basic_auth_header(cfg.username, cfg.password)),
        ("sap-client",    cfg.client),
        ("Content-Type",  "application/json"),
        ("Accept",        "application/json")
    ])
}

-- DELETE: エンティティ削除
public fn odata_delete(cfg: SapConfig, entity_set: String, key: String) -> Result<String, String> {
    bind url <- Result.ok(String.concat([cfg.base_url, "/", entity_set, "('", key, "')"]))
    Http.delete_with_headers(url, [
        ("Authorization", basic_auth_header(cfg.username, cfg.password)),
        ("sap-client",    cfg.client),
        ("Accept",        "application/json")
    ])
}
```

## v101700_tests の内容

v100700_tests（既存）との差分:
- v100700_tests: vm.rs のディスパッチ文字列 + client.fav の関数定義を確認
- v101700_tests（追加）: checker.rs の型登録 + client.fav での実際のプリミティブ呼び出しを確認

```rust
mod v101700_tests {
    #[test]
    fn checker_rs_registers_http_write_primitives() {
        let src = include_str!("middle/checker.rs");
        assert!(src.contains("\"post_with_headers\""), "checker.rs should register post_with_headers");
        assert!(src.contains("\"patch_with_headers\""), "checker.rs should register patch_with_headers");
        assert!(src.contains("\"delete_with_headers\""), "checker.rs should register delete_with_headers");
    }

    #[test]
    fn client_fav_write_functions_use_http_primitives() {
        let src = std::fs::read_to_string("../runes/sap-odata/client.fav")
            .expect("runes/sap-odata/client.fav should be readable");
        assert!(src.contains("Http.post_with_headers"), "client.fav odata_create should use Http.post_with_headers");
        assert!(src.contains("Http.patch_with_headers"), "client.fav odata_update should use Http.patch_with_headers");
        assert!(src.contains("Http.delete_with_headers"), "client.fav odata_delete should use Http.delete_with_headers");
    }
}
```

## Success Criteria

- `cargo test` で `mod v101700_tests` の 2 テストが pass する
- `cargo build` が成功し `cargo clippy` が無警告で pass する
- CHANGELOG に v101.7.0 エントリが追加される

## Files to Modify

| ファイル | 変更内容 |
|---|---|
| `fav/src/driver.rs` | `mod v101700_tests` 追加（2 テスト） |
| `fav/Cargo.toml` | version `101.6.0` → `101.7.0` |
| `CHANGELOG.md` | v101.7.0 エントリ追加 |
| `versions/current.md` | 最新安定版を v101.7.0 に更新 |
| `MILESTONE.md` | 本バージョンでは更新しない（v102.0.0 宣言バージョンで実施） |
| `site/` MDX | 本バージョンでは対象外（v101.8.0「SAP HTTP クライアント完全ガイド」で一括実施） |
| `vm.rs` / `checker.rs` / `client.fav` | 変更なし（実装済み確認のみ） |

## Notes

- `Http.post_with_headers` / `Http.patch_with_headers` / `Http.delete_with_headers` は v100.7.0 で先行実装済み
- 本バージョンは「宣言バージョン」として v101.x スプリント表に正式に位置づける
- Favnir 言語機能・VM・Rune の新規変更なし
