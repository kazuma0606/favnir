# v105.4.0 Spec — マルチシステム接続

Date: 2026-09-12
Status: 計画中

---

## Background

SAP 環境は通常、開発（DEV）・品質保証（QA）・本番（PRD）など複数のシステムランドスケープで構成される。
v105.4.0 では、複数の SAP 環境を `fav.toml` の `[sap.systems.*]` セクションで定義し、
パイプライン内で名前指定で切り替えられる基盤を構築する。

`sap_odata.fav` の既存関数群（`sap_config_from_env` / `odata_get` 等）は単一 SapConfig を想定している。
本バージョンでは `sap_system(sap_client, system_name)` を追加し、
名前付きシステムの接続文字列（スタブ）を返す窓口を設ける。

---

## Goals

- `runes/sap-odata/sap_odata.fav` に `sap_system` 関数を追加する
- `mod v105400_tests` を `driver.rs` に追加し、2 テストで `sap_system` 関数の存在を確認する
- `CHANGELOG.md` に v105.4.0 エントリを追加する

---

## Syntax / API Examples

`fav.toml` 設定（参考）:

```toml
[sap.systems.dev]
base_url = "${SAP_DEV_URL}"
auth     = "basic"

[sap.systems.prod]
base_url = "${SAP_PROD_URL}"
auth     = "bearer"
```

Favnir パイプライン（v105.4.0 スタブ）:

```favnir
import rune "sap-odata/sap_odata"

stage FetchFromDev {
  bind dev_conn <- sap_odata.sap_system(ctx.sap, "dev")
  bind result   <- sap_odata.odata_get(dev_conn, "/A_BusinessPartner", "?$top=5")
  Result.ok(result)
}

pipeline MultisystemFetch = FetchFromDev
```

**ロードマップ記述との差異**: ロードマップでは `ctx.sap.system("dev").get(...)` というメソッドチェーン形式で記述されているが、
v105.4.0 はスタブ実装のため、関数形式 `sap_system(sap_client, system_name) -> String` を提供する。
メソッドチェーン形式への対応は後続バージョンで予定。

### `sap_odata.fav` 追加 API（v105.4.0 スコープ）

```favnir
-- 名前付き SAP システムの接続識別子を返す
-- sap_client: ベース SAP 接続（デフォルト環境）
-- system_name: fav.toml [sap.systems.*] で定義したシステム名（例: "dev" / "prod"）
-- NOTE: v105.4.0 はスタブ実装。後続バージョンで fav.toml [sap.systems.*] を読み込む実装に昇格予定。
public fn sap_system(sap_client: String, system_name: String) -> String
```

---

## Files to Modify

| ファイル | 変更種別 | 内容 |
|---|---|---|
| `runes/sap-odata/sap_odata.fav` | 更新 | `sap_system` 関数追加 |
| `fav/src/driver.rs` | 更新 | `mod v105400_tests` 追加（2 テスト） |
| `CHANGELOG.md` | 更新 | v105.4.0 エントリ追加 |
| `versions/current.md` | 更新 | 進行中バージョンを v105.4.0 に更新 |

**Note**: `fav/Cargo.toml` の version は `105.0.0` のまま維持する。

---

## Success Criteria

- `cargo test v105400` で 2/2 PASS
- `cargo test -- --test-threads=1` で 4,400 passed, 0 failures
- `runes/sap-odata/sap_odata.fav` に `public fn sap_system` が含まれる

---

## Error Codes

新規エラーコードなし。
