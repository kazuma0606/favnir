# Spec: v102.8.0 — サイトドキュメント（SAP API Exposure ガイド）

Date: 2026-09-08
Status: 計画中

---

## Background

v102.1.0〜v102.7.0 で SAP API Exposure のすべての機能が実装された:
- `api` キーワード宣言（v102.1.0）
- `fav serve` ローカル REST サーバー（v102.2.0）
- `fav build --target lambda-api` Lambda ハンドラ自動生成（v102.3.0）
- `fav api-spec --format openapi` OpenAPI スキーマ出力（v102.4.0）
- Bearer トークン認証（v102.5.0）
- レスポンスページネーション（v102.6.0）
- E2E デモファイル（v102.7.0）

v102.8.0 では、これらをユーザーに説明するサイトガイドドキュメントを追加する。

---

## Goals

1. `site/content/docs/guides/sap-api-exposure.mdx` を新規作成する
   - SAP データを REST API として公開する完全ガイド
   - `api` 宣言構文 / `fav serve` / `fav build --target lambda-api` / `fav api-spec` の使い方
   - Bearer 認証・ページネーションの設定方法
   - E2E デモ手順（`infra/e2e-demo/sap-odata/api.fav` を参照）
2. `fav/src/driver.rs` に `mod v102800_tests`（2 tests）を追加する

---

## MDX ファイル構成

```
site/content/docs/guides/sap-api-exposure.mdx
```

フロントマター:
```yaml
---
title: "SAP API Exposure Guide"
order: 13
category: "Guide"
description: "SAP データを REST API として公開する完全ガイド（api 宣言 / fav serve / Lambda / OpenAPI）"
---
```

### ドキュメント構成

1. **全体像** — `api` 宣言 → `fav serve` → Lambda → OpenAPI の流れ図
2. **`api` 宣言構文** — BusinessPartnerApi の例、auth: Bearer、ルート定義
3. **`fav serve`** — ローカルサーバー起動・Bearer 認証・ページネーション
4. **Lambda ハンドラ生成** — `fav build --target lambda-api` 使い方
5. **OpenAPI スキーマ出力** — `fav api-spec --format openapi` 使い方
6. **E2E デモ** — `infra/e2e-demo/sap-odata/api.fav` を使ったデモ手順

---

## Files to Modify / Create

| ファイル | 変更種別 | 内容 |
|---|---|---|
| `site/content/docs/guides/sap-api-exposure.mdx` | **新規作成** | SAP API Exposure ガイド |
| `fav/src/driver.rs` | 修正 | `mod v102800_tests` 追加・バージョン文字列更新 |
| `fav/Cargo.toml` | 修正 | `version = "102.8.0"` |
| `CHANGELOG.md` | 修正 | v102.8.0 エントリ追加 |
| `versions/current.md` | 修正 | 最新安定版・進行中バージョン更新 |
| `versions/roadmap/roadmap-v102.1-v103.0.md` | 修正 | v102.8.0 行を「完了 ✅」 |
| `versions/roadmap/roadmap-v100.1-v105.0.md` | 修正 | 同上 |

---

## Success Criteria

- `cargo build` 成功
- `cargo test -- --test-threads=1` で **4,342 tests, 0 failures**
  （v102.7.0 実績 4,340 + 今回 2 tests）
- `cargo_toml_version_is_102_8_0` テストが通る
- `changelog_has_v102_8_0` テストが通る
- `site/content/docs/guides/sap-api-exposure.mdx` が存在し `BusinessPartnerApi` を含む

> **注意**: v102.7.0 で code-reviewer 対応として `sap_odata_api_fav_exists` テストを追加したため、
> 実際のベースラインは 4,340（計画値 4,339 より +1）。
> v102.8.0 完了時は 4,342 tests になる。

---

## Error Codes

新規エラーコードなし。

---

## Test Module

v102800_tests には標準 2 テストを追加する。

> **設計メモ**: `sap_api_exposure_guide_exists` テストはロードマップ v103.0.0 セクションで
> `v103000_tests` の 4 テストに明記されているため、v102.8.0 ではなく v103.0.0 で追加する。

```rust
#[cfg(test)]
mod v102800_tests {
    #[test]
    fn cargo_toml_version_is_102_8_0() {
        let s = include_str!("../Cargo.toml");
        assert!(s.contains("version = \"102.8.0\""), "Cargo.toml must be 102.8.0");
    }
    #[test]
    fn changelog_has_v102_8_0() {
        let s = include_str!("../../CHANGELOG.md");
        assert!(s.contains("102.8.0"), "CHANGELOG must mention 102.8.0");
    }
}
```
