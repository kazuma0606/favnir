# v104.7.0 Spec — 総合ドキュメント整備

Date: 2026-09-10
Status: 未着手

---

## Background

v104.6.0「favnir4-showcase E2E デモ更新」が完了した。
v104.7.0 では v101〜v104 で実装した SAP Real-World Platform の全機能を統合する
完全ガイド MDX を新規作成する。

対象読者: Favnir を SAP S/4HANA 連携に使用するデータエンジニア。
v101〜v104 で実装した機能（HTTP クライアント / CSRF / OAuth2 / ページネーション / REST API / Data Product / fav doctor --sap）を
1 つのガイドで体験できる構成にする。

---

## Goals

1. `site/content/docs/guides/sap-real-world-platform.mdx` を新規作成する（SAP Real-World Platform 完全ガイド）。
2. `fav/src/driver.rs` に `v104700_tests`（2 テスト）を追加する。
3. tests = 4382 + 2 = 4384 を達成する。

---

## MDX ファイル仕様

**パス**: `site/content/docs/guides/sap-real-world-platform.mdx`

**セクション構成**:

```
---
title: SAP Real-World Platform ガイド
description: Favnir を使った SAP S/4HANA 連携の完全ガイド
---

## はじめに
## E2E セットアップ
## HTTP クライアント設定（CSRF / OAuth2 / ページネーション）
## REST API 公開
## Data Product 管理
## トラブルシューティング（fav doctor --sap / fav sap ping）
```

**各セクションの内容**:

### はじめに
- 対象読者・前提条件
- `fav doctor --sap` による接続確認

### E2E セットアップ
- Docker Compose で SAP mock サーバー起動（`docker-compose up sap-mock`）
- `fav run pipeline.fav`
- `fav serve api.fav`

### HTTP クライアント設定
- CSRF トークン取得（`csrf.fav`）
- OAuth2 Bearer 認証（`btp_auth.fav`）
- ページネーション（`pagination.fav`）

### REST API 公開
- `api` キーワードによる REST API 宣言
- `fav serve` でローカル起動
- Lambda ハンドラへのデプロイ

### Data Product 管理
- `data_product` キーワードによる宣言
- `fav catalog push` でカタログ登録
- `fav mesh validate` で SLA チェック

### トラブルシューティング
- `fav doctor --sap` の 9 チェック項目
- `fav sap ping` による疎通確認
- E0430〜E0439 エラーコード診断

---

## テスト

`mod v104700_tests` に 2 テストを追加:

1. `sap_real_world_guide_exists` — `site/content/docs/guides/sap-real-world-platform.mdx` が存在する
2. `sap_real_world_guide_has_troubleshooting` — ガイドが `"fav doctor --sap"` を含む

テストパス（`include_str!` 使用）:
- `"../../site/content/docs/guides/sap-real-world-platform.mdx"`（`fav/src/` からの相対パス）

---

## Error codes

なし

---

## Files to modify

| ファイル | 変更内容 |
|---|---|
| `site/content/docs/guides/sap-real-world-platform.mdx` | 新規作成（SAP Real-World Platform 完全ガイド） |
| `fav/src/driver.rs` | `v104700_tests` 追加 |
| `CHANGELOG.md` | v104.7.0 エントリ追加 |
| `versions/current.md` | 最新安定版を v104.7.0 に更新 |

---

## Success Criteria

- [ ] `site/content/docs/guides/sap-real-world-platform.mdx` が存在する
- [ ] ガイドが `"fav doctor --sap"` を含む（テストで確認）
- [ ] ガイドが 6 セクション（はじめに / E2E セットアップ / HTTP クライアント設定 / REST API 公開 / Data Product 管理 / トラブルシューティング）を含む（手動確認）
- [ ] `cargo test v104700` が 2/2 PASS
- [ ] `cargo test -- --test-threads=1` で 4384 passed, 0 failures（ベース 4382 + 2）
- [ ] `CHANGELOG.md` に v104.7.0 エントリが存在する
- [ ] `versions/current.md` が v104.7.0 を指している
