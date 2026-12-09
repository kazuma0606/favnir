# Spec: v100.9.0 — 安定化・コードフリーズ

## Background

v100.1.0〜v100.8.0 にわたる SAP Integration スプリントの締め括りとして、
全テスト通過・静的解析・フォーマットチェックを実施し、コードフリーズを宣言する。

次バージョン v101.0.0（SAP Integration 2.0 宣言）への準備として、
`versions/current.md` の次バージョン欄を更新する。

## Goals

1. `cargo test` 全テスト通過（4,299 tests, 0 failures）を確認する
2. `cargo clippy --locked -- -D warnings` が通過することを確認する
3. `./target/debug/fav fmt --check self/compiler.fav` が通過することを確認する
4. `./target/debug/fav fmt --check self/checker.fav` が通過することを確認する
5. `versions/current.md` の次バージョン欄を `v101.0.0` に更新する
6. `fav/Cargo.toml` のバージョンを `100.9.0` に更新する
7. `CHANGELOG.md` に v100.9.0 エントリを追加する
8. `fav/src/driver.rs` に `mod v100900_tests` を追加する（2 件）

## テストモジュール仕様

```
mod v100900_tests {
    // use super::* は不要（外部シンボル未使用）

    #[test]
    fn cargo_toml_version_is_100_9_0() { ... }

    #[test]
    fn sap_integration_sprint_complete() {
        // parser.fav に parse_sap_error / odata_extract_value / odata_parse_count が存在する
        // client.fav に odata_create / odata_update / odata_delete が存在する
        // types.fav に SapApiError が存在する
    }
}
```

## Success Criteria

- `cargo test -j 8 -- --test-threads=1` で 4,299 tests, 0 failures
- `cargo clippy --locked -- -D warnings` がエラーなし
- `./target/debug/fav fmt --check self/compiler.fav` がエラーなし
- `./target/debug/fav fmt --check self/checker.fav` がエラーなし
- `versions/current.md` に `v101.0.0` の記載がある

## Files to Modify

- `fav/Cargo.toml` — バージョン更新（100.8.0 → 100.9.0）
- `fav/src/driver.rs` — `mod v100900_tests` 追加
- `CHANGELOG.md` — v100.9.0 エントリ追加
- `versions/current.md` — 次バージョン欄を v101.0.0 に更新

## Success Criteria（補足）

- `CHANGELOG.md` に `v100.9.0` の記載がある
