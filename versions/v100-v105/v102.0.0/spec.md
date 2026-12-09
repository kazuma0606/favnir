# Spec: v102.0.0 — SAP HTTP Layer 1.0 宣言 ★クリーンアップ

## Background

v101.1.0〜v101.9.0 で SAP HTTP Layer スプリントを完遂した:
- v101.1.0: CSRF トークン取得・付与
- v101.2.0: OAuth2 Bearer トークン認証
- v101.3.0: OData ページネーション自動追跡
- v101.4.0: タイムアウト / リトライ設定
- v101.5.0: `fav sap ping` コマンド
- v101.6.0: `fav sap-mock` コマンド
- v101.7.0: write 系プリミティブ（`Http.post/patch/delete_with_headers`）
- v101.8.0: SAP HTTP クライアント完全ガイド
- v101.9.0: 安定化・コードフリーズ（4,321 tests）

v102.0.0 はこのスプリントの宣言バージョンであり、クリーンアップ（`cargo clean`）を含む。

## 宣言文

> 「Favnir の SAP クライアントが、本物になった。
>
>  CSRF トークンが write を守り、
>  OAuth2 Bearer が認証し、
>  `@odata.nextLink` を追って全データを取り尽くす。
>
>  これが、SAP HTTP Layer 1.0 である。」

## Goals

1. `fav/Cargo.toml` を `102.0.0` に更新する
2. `mod v102000_tests`（+4 tests）を追加する
3. `CHANGELOG.md` に v102.0.0 エントリを追加する
4. `MILESTONE.md` に v102.0.0 エントリを追加する
5. `README.md` のバッジ / バージョン表記を更新する
6. `versions/current.md` を v102.0.0 に更新する
7. 両ロードマップの Sprint 2 状態を「完了 ✅」に更新する
8. `cargo clean` → `cargo build` → `cargo test` で 4,325 tests を確認する

## New Tests（v102000_tests, +4）

```rust
mod v102000_tests {
    #[test]
    fn cargo_toml_version_is_102_0_0() {
        let src = include_str!("../Cargo.toml");
        assert!(src.contains("version = \"102.0.0\""));
    }

    #[test]
    fn changelog_has_v102_0_0() {
        let src = include_str!("../../CHANGELOG.md");
        assert!(src.contains("102.0.0"));
    }

    #[test]
    fn sap_http_client_guide_exists() {
        assert!(
            std::path::Path::new("../site/content/docs/guides/sap-http-client.mdx").exists(),
            "sap-http-client.mdx should exist"
        );
    }

    #[test]
    fn sap_pagination_fav_exists() {
        assert!(
            std::path::Path::new("../runes/sap-odata/pagination.fav").exists(),
            "runes/sap-odata/pagination.fav should exist"
        );
    }
}
```

## Success Criteria

- `cargo test -- --test-threads=1` で **4,325 tests, 0 failures**（cargo clean 後）
- `cargo clippy --locked -- -D warnings` pass
- `./target/debug/fav fmt --check self/compiler.fav` pass
- `./target/debug/fav fmt --check self/checker.fav` pass
- `MILESTONE.md` に v102.0.0 エントリが追加されている
- `roadmap-v100.1-v105.0.md` の Sprint 2 が「完了 ✅」になっている

## Files to Modify

| ファイル | 変更内容 |
|---|---|
| `fav/Cargo.toml` | `version = "101.9.0"` → `"102.0.0"` |
| `fav/src/driver.rs` | `mod v102000_tests` 追加 + バージョン文字列を `102.0.0` に一括更新 |
| `CHANGELOG.md` | v102.0.0 エントリを最上部に追加 |
| `MILESTONE.md` | v102.0.0 エントリを追加（宣言文・達成内容・テスト数） |
| `README.md` | バージョン表記を v102.0.0 に更新 |
| `versions/current.md` | 最終更新日 + 最新安定版 + 次バージョン欄を更新 |
| `versions/roadmap/roadmap-v101.1-v102.0.md` | v102.0.0 行を「完了 ✅」に更新 |
| `versions/roadmap/roadmap-v100.1-v105.0.md` | Sprint 2 行を「完了 ✅」に更新 |

## Error Codes

新規エラーコードなし（宣言バージョン）。

## テスト数備考

- v101.9.0 完了時点の実際のテスト数: **4,321**
- 本バージョン（+4 tests）後の目標: **4,325**
- 詳細ロードマップの表記（4321+4=4325）に準拠する
