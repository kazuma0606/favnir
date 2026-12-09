# Spec: v101.9.0 — 安定化・コードフリーズ

## Background

v101.1.0〜v101.8.0 で SAP HTTP Layer スプリント（CSRF トークン・OAuth2 Bearer 認証・OData ページネーション・タイムアウト/リトライ・`fav sap ping`・`fav sap-mock`・write プリミティブ・完全ガイド）を完成させた。
v101.9.0 は v102.0.0 宣言の前段として、全 CI チェック通過・テスト安定性の確認・ドキュメント更新を行うコードフリーズバージョンである。

## Goals

1. `fav/Cargo.toml` を `101.9.0` に更新する
2. `mod v101900_tests` を追加し、バージョン文字列とチェンジログのサニティチェックを行う（+2 tests）
3. 全 CI チェックを通過させる（clippy / fmt）
4. `versions/current.md` の「進行中バージョン」欄を v102.0.0 に更新する
5. `CHANGELOG.md` に v101.9.0 エントリを追加する
6. ロードマップの v101.8.0 行・v101.9.0 行を「完了 ✅」に更新する（詳細・マスター両ロードマップ）

## Success Criteria

- `cargo test -j 8 -- --test-threads=8` で **4,321 tests, 0 failures**
- `cargo clippy --locked -- -D warnings` pass
- `./target/debug/fav fmt --check self/compiler.fav` pass
- `./target/debug/fav fmt --check self/checker.fav` pass
- `versions/current.md` の「次に切る版」が `v102.0.0` と記載されている

## New Tests（v101900_tests, +2）

```rust
mod v101900_tests {
    #[test]
    fn cargo_toml_version_is_101_9_0() {
        let src = include_str!("../Cargo.toml");
        assert!(src.contains("version = \"101.9.0\""));
    }

    #[test]
    fn changelog_has_v101_9_0() {
        let src = include_str!("../../CHANGELOG.md");
        assert!(src.contains("101.9.0"));
    }
}
```

## Files to Modify

| ファイル | 変更内容 |
|---|---|
| `fav/Cargo.toml` | `version = "101.8.0"` → `"101.9.0"` |
| `fav/src/driver.rs` | `mod v101900_tests` 追加 + バージョン文字列を `101.9.0` に一括更新 |
| `CHANGELOG.md` | v101.9.0 エントリを最上部に追加 |
| `versions/current.md` | 最終更新日 + 最新安定版 + 次バージョン欄を更新 |
| `versions/roadmap/roadmap-v101.1-v102.0.md` | v101.8.0・v101.9.0 行を「完了 ✅」に更新 |
| `versions/roadmap/roadmap-v100.1-v105.0.md` | v101.9.0 行のステータスを「完了 ✅」に更新 |

## 対象外

- `MILESTONE.md` / `README.md` の更新は不要（コードフリーズバージョン。宣言は v102.0.0 で実施）

## Error Codes

新規エラーコードなし（安定化バージョン）。
