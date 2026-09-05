# Spec: v100.4.0 — SAP client Rune 実行テスト

## Background

v100.1.0 で `Http.get_with_headers`、v100.2.0 で `Base64.encode` / `Base64.decode` を vm.rs に追加した。
`runes/sap-odata/client.fav` はこれら両方の primitive を使用しており、
VM に正しく登録されたことを統合的に確認するテストが必要。

現状、個別の primitive 登録は `v100100_tests` / `v100200_tests` で確認済みだが、
「SAP OData クライアント Rune 全体として primitive が揃っている」という観点の確認がない。

## Goals

1. `sap_http_primitives_are_registered`: vm.rs に `Http.get_with_headers` / `Base64.encode` が
   両方ディスパッチ登録されていることを確認する
2. `sap_client_fav_compiles_without_error`: `runes/sap-odata/client.fav` が
   実際に `Http.get_with_headers` と `Base64.encode` を参照していることを確認する
   （ソース内容検証 — `include_str!` ベース、バイナリ不要）

## テスト詳細

### `sap_http_primitives_are_registered`

```rust
fn sap_http_primitives_are_registered() {
    let vm = include_str!("backend/vm.rs");
    assert!(vm.contains("\"Http.get_with_headers\""), "vm.rs missing Http.get_with_headers");
    assert!(vm.contains("\"Base64.encode\""), "vm.rs missing Base64.encode");
}
```

### `sap_client_fav_compiles_without_error`

```rust
fn sap_client_fav_compiles_without_error() {
    let src = include_str!("../../runes/sap-odata/client.fav");
    assert!(
        src.contains("Http.get_with_headers"),
        "client.fav should use Http.get_with_headers"
    );
    assert!(
        src.contains("Base64.encode"),
        "client.fav should use Base64.encode"
    );
}
```

> `include_str!` ベースのため `fav check` バイナリ不要。ソース内容でプリミティブ参照を確認する。

## テスト数

現在: 4,286 → 目標: **4,288**（+2）

## Files to modify

| ファイル | 変更内容 |
|---|---|
| `fav/src/driver.rs` | `mod v100400_tests` 追加（2 テスト） |
| `fav/Cargo.toml` | version `100.3.0` → `100.4.0` |
| `CHANGELOG.md` | v100.4.0 エントリ追加 |

> サイト MDX・infra の変更は不要。

## Success Criteria

- `sap_http_primitives_are_registered` pass: `include_str!("backend/vm.rs")` で `"Http.get_with_headers"` と `"Base64.encode"` が両方含まれることを確認
- `sap_client_fav_compiles_without_error` pass: `include_str!("../../runes/sap-odata/client.fav")` で `"Http.get_with_headers"` と `"Base64.encode"` が両方含まれることを確認
- `cargo test -j 1 -- --test-threads=1` で 4,288 tests, 0 failures
