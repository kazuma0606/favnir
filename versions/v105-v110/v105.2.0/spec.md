# v105.2.0 Spec — Deep Insert Rune

Date: 2026-09-12
Status: 計画中

---

## Background

SAP OData の Deep Insert は、ヘッダーエンティティと明細エンティティを
1 回の POST リクエストで同時作成するプロトコルである。
例えば `A_SalesOrder`（受注ヘッダー）と `to_Item`（受注明細）を
個別に 2 回 POST するのではなく、ネストした JSON ボディで 1 回の HTTP で完結させる。

v105.1.0 で `$batch`（複数 GET の一括送信）を実装した。
本バージョンでは「ネストした POST」である Deep Insert を `deep_insert.fav` として実装し、
SAP write 系操作のパターンを拡充する。

---

## Goals

- `runes/sap-odata/deep_insert.fav` を新規作成し、`post` 関数を公開する
- `mod v105200_tests` を `driver.rs` に追加し、2 テストで `deep_insert.fav` の存在を確認する
- `CHANGELOG.md` に v105.2.0 エントリを追加する

---

## Syntax / API Examples

```favnir
import rune "sap-odata/deep_insert"

-- v105.2.0: payload は JSON 文字列として渡す（スタブ実装）
stage CreateOrderWithItems {
  bind payload <- "{\"SoldToParty\":\"1000001\",\"to_Item\":[{\"Material\":\"MAT-001\",\"OrderQuantity\":10.0}]}"
  bind order   <- deep_insert.post(ctx.sap, "/A_SalesOrder", payload)
  Result.ok(order)
}

pipeline DeepInsertOrder = CreateOrderWithItems
```

**ロードマップ記述との差異**: ロードマップではレコードリテラルを直接渡す形式で記述されているが、
v105.2.0 はスタブ実装のため `payload: String`（JSON 文字列）を引数とする。
レコードリテラルから JSON 文字列への自動変換は後続バージョンで対応予定。

### `deep_insert.fav` 公開 API（v105.2.0 スコープ）

```favnir
-- ネストしたエンティティを 1 回の POST で作成する
-- sap_client: SAP 接続ベース URL
-- entity_set: OData エンティティセットパス（例: "/A_SalesOrder"）
-- payload: ネストした JSON ボディ（JSON 文字列）
-- NOTE: v105.2.0 はスタブ実装。v105.3.0 で CSRF トークン取得込みの実 HTTP POST に昇格予定。
public fn post(sap_client: String, entity_set: String, payload: String) -> Result<String, String>
```

---

## Files to Modify

| ファイル | 変更種別 | 内容 |
|---|---|---|
| `runes/sap-odata/deep_insert.fav` | 新規作成 | `post` 関数実装 |
| `fav/src/driver.rs` | 更新 | `mod v105200_tests` 追加（2 テスト） |
| `CHANGELOG.md` | 更新 | v105.2.0 エントリ追加 |

**Note**: `fav/Cargo.toml` の version は `105.0.0` のまま維持する。

---

## Success Criteria

- `cargo test v105200` で 2/2 PASS
- `cargo test -- --test-threads=1` で 4,396 passed, 0 failures
- `runes/sap-odata/deep_insert.fav` が存在し `public fn post` を含む

---

## Error Codes

新規エラーコードなし。
