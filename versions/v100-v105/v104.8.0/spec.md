# v104.8.0 Spec — OSS 公開準備

Date: 2026-09-10

---

## Background

v104.7.0 で総合ドキュメント整備が完了した。v104.8.0 では GitHub Public 化・OSS コミュニティ向けの整備を行う。貢献者向けガイド・example プロジェクト・Issue テンプレートを整備し、OSS コミュニティが SAP 連携機能に参加しやすい環境を構築する。

`fav/Cargo.toml` の version は `104.0.0` のまま維持する。バージョン文字列の更新は v105.0.0（SAP Real-World Platform 1.0 宣言）でのみ実施する。

---

## Goals

1. `CONTRIBUTING.md` に SAP 統合への貢献ガイドを追記する（mock 環境セットアップ手順含む）
2. `examples/sap-basic/` に最小構成の SAP 連携 example を追加する
3. `examples/sap-api/` に REST API 公開 example を追加する
4. `.github/ISSUE_TEMPLATE/sap-bug-report.md` に SAP バグレポートテンプレートを追加する
5. `.github/ISSUE_TEMPLATE/feature-request.md` に機能要望テンプレートを追加する（ハイフン版）

---

## Deliverables

### CONTRIBUTING.md — SAP 貢献ガイド追記

既存の `CONTRIBUTING.md` に以下のセクションを追加する:

```markdown
## SAP 統合への貢献

### mock 環境のセットアップ

SAP S/4HANA mock サーバーを Docker で起動:

```bash
cd infra/e2e-demo/sap-odata
docker-compose up sap-mock
```

`http://localhost:3000/odata/v4/BusinessPartner` が返ることを確認してください。

### 関連 Rune ファイル

- `runes/sap-odata/sap_odata.fav` — メイン SAP OData クライアント
- `runes/sap-odata/csrf.fav` — CSRF トークン取得
- `runes/sap-odata/btp_auth.fav` — OAuth2 Bearer 認証

### テスト実行

```bash
cargo test sap -- --test-threads=1
```
```

### examples/sap-basic/

**`examples/sap-basic/main.fav`**:
```favnir
stage FetchPartners {
  bind result <- ctx.sap.get("/A_BusinessPartner?$top=5")
  Result.ok(result)
}

stage PrintPartners {
  bind partners <- input
  ctx.io.println(partners)
  Result.ok(partners)
}
```

**`examples/sap-basic/fav.toml`**:
```toml
[project]
name    = "sap-basic"
version = "0.1.0"

[sap]
base_url = "${SAP_BASE_URL}"
auth     = "basic"
```

### examples/sap-api/

**`examples/sap-api/api.fav`**:
```favnir
api BusinessPartnerApi {
  GET /business-partners      -> List[BusinessPartner]
  GET /business-partners/{id} -> BusinessPartner
}
```

**`examples/sap-api/README.md`**:
```markdown
# SAP API Example

SAP S/4HANA の BusinessPartner を REST API として公開する最小 example。

## 起動

```bash
export SAP_BASE_URL=http://localhost:3000
fav serve api.fav --port 8080
```

## エンドポイント

- `GET /business-partners` — BusinessPartner 一覧
- `GET /business-partners/{id}` — BusinessPartner 詳細
```

### .github/ISSUE_TEMPLATE/sap-bug-report.md

SAP 関連バグレポート専用テンプレート（`sap-bug.md` とは別ファイル）:

```markdown
---
name: SAP バグレポート
about: SAP S/4HANA / SAP BTP 連携に関するバグを報告する
labels: bug, sap
---

## バグの概要

## 再現手順

1. ...
2. ...

## 期待される動作

## 実際の動作

## 環境

- Favnir バージョン:
- SAP バージョン（S/4HANA / BTP）:
- OS:

## エラーコード・ログ

```
(エラー出力をここに貼り付け)
```

## `fav doctor --sap` の出力

```
(fav doctor --sap の出力をここに貼り付け)
```
```

### .github/ISSUE_TEMPLATE/feature-request.md

機能要望テンプレート（ハイフン版、`feature_request.md` とは別ファイル）:

```markdown
---
name: 機能要望
about: Favnir への新機能・改善要望
labels: enhancement
---

## 概要

## 背景・ユースケース

## 提案する解決策

## 代替案

## その他
```

---

## Files to Modify

| ファイル | 変更内容 |
|----------|----------|
| `CONTRIBUTING.md` | SAP 統合への貢献ガイドセクション追記 |
| `examples/sap-basic/main.fav` | 新規作成 |
| `examples/sap-basic/fav.toml` | 新規作成 |
| `examples/sap-api/api.fav` | 新規作成 |
| `examples/sap-api/README.md` | 新規作成 |
| `.github/ISSUE_TEMPLATE/sap-bug-report.md` | 新規作成 |
| `.github/ISSUE_TEMPLATE/feature-request.md` | 新規作成 |
| `fav/src/driver.rs` | `v104800_tests` 追加 |
| `CHANGELOG.md` | v104.8.0 エントリ追加 |
| `versions/current.md` | v104.8.0 に更新 |

---

## Success Criteria

- `cargo test v104800` で 2/2 PASS
- `cargo test -- --test-threads=1` で 4386 passed, 0 failures
- `examples/sap-basic/` と `examples/sap-api/` が存在する
- `CONTRIBUTING.md` に SAP 統合セクションが存在する
