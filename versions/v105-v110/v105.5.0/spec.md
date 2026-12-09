# v105.5.0 Spec — マルチテナント対応

Date: 2026-09-12
Status: 計画中

---

## Background

SAP SaaS 環境では、単一の SAP システムに複数の顧客（テナント）が同居し、
各テナントに `sap-client` コード（3 桁の数値: 例 `100`、`200`）が割り当てられる。
同一のパイプラインを異なるテナントで実行するには、`sap-client` コードを動的に切り替える必要がある。

v105.4.0 で複数 SAP 環境（DEV/PRD 等）の切り替え基盤を追加した。
本バージョンでは「同一環境・異なるテナント」の切り替えを担う関数を `sap_odata.fav` に追加し、
マルチテナント運用の基礎を構築する。

---

## Goals

- `runes/sap-odata/sap_odata.fav` に `sap_tenant_client_code` 関数と `sap_with_client` 関数を追加する
- `mod v105500_tests` を `driver.rs` に追加し、2 テストで各関数の存在を確認する
- `CHANGELOG.md` に v105.5.0 エントリを追加する

---

## Syntax / API Examples

```favnir
import rune "sap-odata/sap_odata"

-- v105.5.0 スタブ: tenant_id からクライアントコードを解決し、接続文字列を切り替える
stage FetchForTenant {
  bind client_code <- sap_odata.sap_tenant_client_code("TENANT_001")
  bind tenant_conn <- sap_odata.sap_with_client(ctx.sap, client_code)
  bind result      <- sap_odata.odata_get(tenant_conn, "/A_BusinessPartner", "?$top=5")
  Result.ok(result)
}

pipeline MultitenantFetch = FetchForTenant
```

**ロードマップ記述との差異**: ロードマップでは `ctx.sap.tenant_client_code(tenant_id)` / `ctx.sap.with_client(client_code).get(...)` というメソッドチェーン形式で記述されているが、v105.5.0 はスタブ実装のため関数形式で提供する。メソッドチェーン形式への対応は後続バージョンで予定。

### `sap_odata.fav` 追加 API（v105.5.0 スコープ）

```favnir
-- テナント ID から SAP クライアントコードを解決する
-- tenant_id: テナント識別子（例: "TENANT_001"）
-- NOTE: v105.5.0 はスタブ実装。後続バージョンで fav.toml または環境変数からテナントマップを読み込む実装に昇格予定。
public fn sap_tenant_client_code(tenant_id: String) -> String

-- SAP クライアントコードを差し替えた接続識別子を返す
-- sap_client: ベース SAP 接続
-- client_code: テナント固有の SAP クライアントコード（例: "100"）
-- NOTE: v105.5.0 はスタブ実装。後続バージョンで sap-client ヘッダーを注入する実 HTTP 接続に昇格予定。
public fn sap_with_client(sap_client: String, client_code: String) -> String
```

---

## Files to Modify

| ファイル | 変更種別 | 内容 |
|---|---|---|
| `runes/sap-odata/sap_odata.fav` | 更新 | `sap_tenant_client_code` / `sap_with_client` 関数追加 |
| `fav/src/driver.rs` | 更新 | `mod v105500_tests` 追加（2 テスト） |
| `CHANGELOG.md` | 更新 | v105.5.0 エントリ追加 |
| `versions/current.md` | 更新 | 進行中バージョンを v105.5.0 に更新 |

**Note**: `fav/Cargo.toml` の version は `105.0.0` のまま維持する。

---

## Success Criteria

- `cargo test v105500` で 2/2 PASS
- `cargo test -- --test-threads=1` で 4,402 passed, 0 failures
- `runes/sap-odata/sap_odata.fav` に `public fn sap_tenant_client_code` と `public fn sap_with_client` が含まれる

---

## Error Codes

新規エラーコードなし。
