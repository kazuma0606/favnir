# Spec: v101.8.0 — SAP HTTP クライアント完全ガイド（サイトドキュメント）

## Background

v101.1.0〜v101.7.0 で実装した SAP HTTP クライアント機能（CSRF トークン / OAuth2 / ページネーション /
タイムアウト・リトライ / fav sap ping / fav sap-mock / write 系プリミティブ）の
完全ガイドを site/ に追加する。

## Goals

1. `site/content/docs/guides/sap-http-client.mdx` を新規作成する
2. 認証・CSRF・ページネーション・タイムアウト・リトライ・mock・ping の各機能をカバーする
3. driver.rs に `mod v101800_tests`（ファイル存在確認 + コンテンツ確認）を追加する

## ドキュメント構成

```
site/content/docs/guides/sap-http-client.mdx
```

### フロントマター

```yaml
---
title: "SAP HTTP Client Guide"
order: 15
category: "Guide"
description: "Favnir SAP HTTP クライアントの完全ガイド（認証・CSRF・ページネーション・リトライ・mock）"
---
```

### セクション構成

1. **概要** — SAP HTTP Layer の全体像（v101.x スプリント成果物一覧）
2. **fav.toml 設定** — `[sap]` セクションの全フィールド（base_url / client / username / password / auth / timeout_ms / max_retry）
3. **認証** — Basic 認証 / OAuth2 Bearer トークン（`acquire_oauth2_token` / `BtpCredential`）
4. **CSRF トークン** — write 操作前の必須フロー（`fetch_csrf_token` / `odata_post_with_csrf`）
5. **OData ページネーション** — `@odata.nextLink` を使った全件取得ループ（`odata_next_link` / `odata_has_next_page`）
6. **タイムアウト / リトライ** — `SapConfig.timeout_ms` / `SapConfig.max_retry` の設定方法
7. **write 操作** — `odata_create` / `odata_update` / `odata_delete` の使い方
8. **fav sap ping** — SAP 接続確認コマンド
9. **fav sap-mock** — ローカル mock サーバーの起動

## driver.rs テスト

```rust
mod v101800_tests {
    #[test]
    fn sap_http_client_guide_exists() {
        assert!(
            std::path::Path::new("../site/content/docs/guides/sap-http-client.mdx").exists(),
            "sap-http-client.mdx should exist in site/content/docs/guides/"
        );
    }

    #[test]
    fn sap_http_client_guide_covers_key_topics() {
        let src = std::fs::read_to_string("../site/content/docs/guides/sap-http-client.mdx")
            .expect("sap-http-client.mdx should be readable");
        assert!(src.contains("CSRF"), "guide should cover CSRF token");
        assert!(src.contains("OAuth2") || src.contains("Bearer"), "guide should cover OAuth2/Bearer auth");
        assert!(src.contains("nextLink") || src.contains("ページネーション"), "guide should cover pagination");
        assert!(src.contains("fav sap ping"), "guide should cover fav sap ping");
        assert!(src.contains("fav sap-mock"), "guide should cover fav sap-mock");
    }
}
```

## Success Criteria

- `site/content/docs/guides/sap-http-client.mdx` が存在し、全セクションを含む
- `mod v101800_tests` の 2 テストが pass する
- `cargo test` で 4,319 tests, 0 failures を確認する
- `cargo build` が成功し `cargo clippy` が無警告で pass する

## Files to Modify

| ファイル | 変更内容 |
|---|---|
| `site/content/docs/guides/sap-http-client.mdx` | 新規作成（SAP HTTP クライアント完全ガイド） |
| `fav/src/driver.rs` | `mod v101800_tests` 追加（2 テスト） |
| `fav/Cargo.toml` | version `101.7.0` → `101.8.0` |
| `CHANGELOG.md` | v101.8.0 エントリ追加 |
| `versions/current.md` | 最新安定版を v101.8.0 に更新 |
| `MILESTONE.md` | 本バージョンでは更新しない（v102.0.0 宣言バージョンで実施） |

## Notes

- Favnir コード例では `let` ではなく `bind` を使うこと（必須）
- MDX の frontmatter は既存 guides（`sap-integration.mdx`）の形式に合わせる
- 英語タイトル、日本語本文の混在は他ガイドに準拠
