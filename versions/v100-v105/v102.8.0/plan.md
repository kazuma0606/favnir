# Plan: v102.8.0 — サイトドキュメント（SAP API Exposure ガイド）

---

## 実装ステップ（依存順）

### Step 1: バージョン更新

`fav/Cargo.toml` の `version` を `102.7.0` → `102.8.0` に更新する。

---

### Step 2: CHANGELOG 更新（テストより先）

`CHANGELOG.md` 先頭に `## [v102.8.0]` エントリを追加する。

内容:
- `site/content/docs/guides/sap-api-exposure.mdx` 新規作成（SAP API Exposure 完全ガイド）
- `fav/src/driver.rs`: `mod v102800_tests`（2 tests）追加

---

### Step 3: `site/content/docs/guides/sap-api-exposure.mdx` 新規作成

以下の構成で MDX ファイルを作成する:

```markdown
---
title: "SAP API Exposure Guide"
order: 13
category: "Guide"
description: "SAP データを REST API として公開する完全ガイド（api 宣言 / fav serve / Lambda / OpenAPI）"
---

# SAP API Exposure Guide

## 全体像

（フロー表: api 宣言 → fav serve → Lambda → OpenAPI）

## `api` 宣言構文

（BusinessPartnerApi の例: auth: Bearer、GET /partners、GET /partners/{id}）

## `fav serve` — ローカル REST サーバー

（起動コマンド例、Bearer 認証リクエスト例、ページネーションヘッダー例）

## Lambda ハンドラ自動生成

（fav build --target lambda-api コマンド例、生成ファイル一覧）

## OpenAPI スキーマ出力

（fav api-spec --format openapi コマンド例、出力 JSON 例）

## E2E デモ

（infra/e2e-demo/sap-odata/api.fav を使ったステップバイステップ手順）
```

---

### Step 4: `fav/src/driver.rs` — `mod v102800_tests` 追加 + バージョン文字列更新

- `mod v102700_tests` の直前に `mod v102800_tests { ... }` を追加（2 テスト）
- driver.rs 内の `102.7.0` を `102.8.0` に一括更新（`replace_all: true`）
- `grep "102\.7" fav/src/driver.rs` で旧バージョン文字列が残っていないことを確認

---

### Step 5: ロードマップ更新

- `roadmap-v102.1-v103.0.md`: v102.8.0 行を「完了 ✅」に更新
- `roadmap-v100.1-v105.0.md`: 同行を「完了 ✅」に更新

---

### Step 6: `versions/current.md` 更新

- 最終更新: `2026-09-08 (v102.8.0)`
- 最新安定版: `v102.8.0 — SAP API Exposure ガイド — 4,342 tests`
- 進行中バージョン: `v102.9.0`

---

### Step 7: ビルド & テスト

```bash
cargo build
cargo test -- --test-threads=1
# 期待: 4,342 tests, 0 failures
```

---

### Step 8: 最終 CI チェック

```bash
cargo clippy --locked -- -D warnings
./target/debug/fav fmt --check self/compiler.fav
./target/debug/fav fmt --check self/checker.fav
```
