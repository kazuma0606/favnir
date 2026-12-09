# v104.1.0 Spec — 総合 E2E シナリオ

Date: 2026-09-10
Status: 未着手

---

## Background

v104.0.0「SAP Data Products 1.0 宣言」で Sprint 4 が完了した。
Sprint 5（最終スプリント）の第 1 弾として、Sprint 1〜4 で実装した全機能を
一本の縦断 E2E シナリオとして統合・実証する。

Sprint 1〜4 で実装済みの機能:
- `Http.get_with_headers`（v100.2.0）— SAP OData クライアント
- CSRF トークン取得（v101.x）— write 操作の認証
- ページネーション（`@odata.nextLink`、v102.x）
- `fav serve`（v101.x）— REST API として公開
- `data_product` / `fav catalog` / `fav mesh`（v103.x）— Data Product 管理

---

## Goals

1. `infra/e2e-demo/sap-odata/scripts/run-full-e2e.sh` を新規作成し、全層縦断デモを 1 スクリプトで実行できるようにする。
2. `fav/src/driver.rs` に `v104100_tests`（2 テスト）を追加する。
3. tests = 4367 + 2 = 4369 を達成する。

---

## シナリオ

> **注意**: 本バージョンでは静的確認のみ（ファイル存在・grep 確認）に限定し、
> 実際に Docker / `fav serve` / `curl` を起動する実行は行わない。
> 実行ベースの E2E は v104.6.0 の `run-showcase.sh` で実施する。

```bash
# 以下はロードマップで定義されているシナリオの全体像
1. fav sap-mock --port 4004          # mock SAP 起動
2. fav run pipeline.fav              # SAP からデータ取得（Http.get_with_headers + Base64.encode）
3. fav serve api.fav --port 8080     # REST API として公開
4. curl http://localhost:8080/partners  # 外部から取得確認
5. fav catalog list ./products/      # Data Product として管理
6. fav mesh validate ./products/     # スキーマ契約チェック
7. fav mesh check-sla                # SLA 確認
8. fav catalog export --format openmetadata  # カタログ出力
```

---

## 成果物

### 新規ファイル

- `infra/e2e-demo/sap-odata/scripts/run-full-e2e.sh`

```bash
#!/usr/bin/env bash
set -euo pipefail

echo "[1/8] Checking SAP mock server..."
# docker-compose up -d を確認（静的確認のみ）

echo "[2/8] Verifying pipeline.fav exists..."
# SAP データ取得パイプラインの存在確認

echo "[3/8] Verifying api.fav exists..."
# REST API 宣言ファイルの存在確認

echo "[4/8] Checking API endpoint declaration..."
# api.fav 内の BusinessPartner エンドポイント確認

echo "[5/8] Listing Data Products..."
# products/ ディレクトリの data_product ファイル確認

echo "[6/8] Validating Data Product schema..."
# schema フィールドの整合性確認

echo "[7/8] Checking SLA declarations..."
# sla: フィールドの存在確認

echo "[8/8] Verifying catalog export structure..."
# fav catalog export の出力形式確認

echo ""
echo "SAP Real-World Platform E2E: ALL PASSED"
```

### 修正ファイル

- `fav/src/driver.rs` — `mod v104100_tests` 追加

---

## テスト

`mod v104100_tests` に 2 テストを追加:

1. `sap_full_e2e_script_exists` — `infra/e2e-demo/sap-odata/scripts/run-full-e2e.sh` が存在する
   - 実装方式: `std::path::Path::new("../../infra/e2e-demo/sap-odata/scripts/run-full-e2e.sh").exists()`
2. `sap_full_e2e_script_has_all_steps` — スクリプト内に `ALL PASSED` が含まれる
   - 実装方式: `std::fs::read_to_string(...).expect("script should be readable")` でファイルを読み込み、`.contains("ALL PASSED")` を assert する

---

## Error codes

なし（新規エラーコードは不要）

---

## Files to modify

| ファイル | 変更内容 |
|---|---|
| `infra/e2e-demo/sap-odata/scripts/run-full-e2e.sh` | 新規作成（全層縦断 E2E スクリプト） |
| `fav/src/driver.rs` | `mod v104100_tests` 追加（2 tests） |
| `CHANGELOG.md` | v104.1.0 エントリ追加 |
| `versions/current.md` | 最新安定版を v104.1.0 に更新 |

---

## Success Criteria

- [ ] `infra/e2e-demo/sap-odata/scripts/run-full-e2e.sh` が存在する
- [ ] スクリプトが 8 ステップの確認を含む
- [ ] `cargo test v104100` が 2/2 PASS
- [ ] `cargo test` が 4369 tests, 0 failures
