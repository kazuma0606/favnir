# Spec: v102.7.0 — E2E デモ

Date: 2026-09-08
Status: 計画中

---

## Background

v102.1.0〜v102.6.0 で SAP API Exposure の機能実装が完了した:
- `api` キーワード宣言・`fav serve` ローカル REST サーバー
- `fav build --target lambda-api` Lambda ハンドラ自動生成
- `fav api-spec --format openapi` OpenAPI スキーマ出力
- Bearer トークン認証・レスポンスページネーション

v102.7.0 では、これらすべてを縦断する E2E デモを
`infra/e2e-demo/sap-odata/` に追加する。
「SAP mock → `fav serve` → curl → Lambda デプロイ」の完全なフローを
1 ファイルで示す `api.fav` と、手順を記述したスクリプト更新が主な成果物。

> **注意**: ロードマップには「`fav sap-mock --port 4004` でモック起動」とあるが、
> `fav sap-mock` コマンドは v102.7.0 時点で未実装。
> モック起動は既存の Docker Compose（`docker compose up -d sap-mock`）を使用する。
> `run-e2e.sh` はすでにこの起動を処理しているため、API Exposure デモ手順のみ追記する。
> `fav check api.fav` は `api` 宣言を checker.fav がスキップするため通過する（型チェック対象外）。

---

## Goals

1. `infra/e2e-demo/sap-odata/api.fav` を新規作成する
   - `BusinessPartnerApi` の `api` 宣言（GET /partners, GET /partners/{id}）
   - `auth: Bearer` による認証設定
2. `infra/e2e-demo/sap-odata/scripts/run-e2e.sh` に API Exposure デモ手順を追記する
3. `fav/src/driver.rs` に `mod v102700_tests`（2 tests）を追加する

---

## Deliverables

### `infra/e2e-demo/sap-odata/api.fav`（新規作成）

```favnir
-- SAP BusinessPartner API 宣言（v102.7.0 E2E デモ）
-- fav serve api.fav --port 8080 --token secret で起動する

api BusinessPartnerApi {
    auth: Bearer
    GET /partners               -> Page<BusinessPartner>
    GET /partners/{id: String}  -> BusinessPartner
}
```

### `infra/e2e-demo/sap-odata/scripts/run-e2e.sh`（既存ファイルに追記）

既存スクリプトはモック起動（`docker compose up -d sap-mock`）を処理済み。
末尾に API Exposure デモ手順を追記する:

```bash
echo ""
echo "=== SAP API Exposure E2E Demo ==="
echo "以下のコマンドで SAP データを REST API として公開できます:"
echo ""
echo "  # API サーバー起動（モック停止後に別ターミナルで実行）"
echo "  fav serve infra/e2e-demo/sap-odata/api.fav --port 8080 --token secret"
echo ""
echo "  # リクエスト確認（さらに別ターミナルで実行）"
echo "  curl -H 'Authorization: Bearer secret' http://localhost:8080/partners"
echo ""
echo "  # Lambda ハンドラ生成"
echo "  fav build --target lambda-api infra/e2e-demo/sap-odata/api.fav --out /tmp/lambda-handler/"
echo ""
echo "  # OpenAPI スキーマ出力"
echo "  fav api-spec infra/e2e-demo/sap-odata/api.fav --format openapi"
```

### `fav/src/driver.rs` — `mod v102700_tests`

```rust
#[cfg(test)]
mod v102700_tests {
    #[test]
    fn cargo_toml_version_is_102_7_0() {
        let s = include_str!("../Cargo.toml");
        assert!(s.contains("version = \"102.7.0\""), "Cargo.toml must be 102.7.0");
    }
    #[test]
    fn changelog_has_v102_7_0() {
        let s = include_str!("../../CHANGELOG.md");
        assert!(s.contains("102.7.0"), "CHANGELOG must mention 102.7.0");
    }
}
```

---

## Files to Modify / Create

| ファイル | 変更種別 | 内容 |
|---|---|---|
| `infra/e2e-demo/sap-odata/api.fav` | **新規作成** | BusinessPartnerApi `api` 宣言 |
| `infra/e2e-demo/sap-odata/scripts/run-e2e.sh` | 追記 | API Exposure デモ手順を末尾に追加 |
| `fav/src/driver.rs` | 修正 | `mod v102700_tests` 追加・バージョン文字列更新 |
| `fav/Cargo.toml` | 修正 | `version = "102.7.0"` |
| `CHANGELOG.md` | 修正 | v102.7.0 エントリ追加 |
| `versions/current.md` | 修正 | 最新安定版・進行中バージョン更新 |
| `versions/roadmap/roadmap-v102.1-v103.0.md` | 修正 | v102.7.0 行を「完了 ✅」 |
| `versions/roadmap/roadmap-v100.1-v105.0.md` | 修正 | 同上 |

---

## Success Criteria

- `cargo build` 成功
- `cargo test -- --test-threads=1` で **4,339 tests, 0 failures**
- `cargo_toml_version_is_102_7_0` テストが通る
- `changelog_has_v102_7_0` テストが通る
- `infra/e2e-demo/sap-odata/api.fav` が存在し、`api BusinessPartnerApi` を含む
- `run-e2e.sh` に API Exposure デモ手順が含まれる

---

## Error Codes

新規エラーコードなし。
