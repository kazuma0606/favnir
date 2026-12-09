# v105.3.0 Spec — Change Set Rune

Date: 2026-09-12
Status: 計画中

---

## Background

SAP OData の $batch リクエストには「Change Set」という概念がある。
Change Set は複数の write 操作（POST / PATCH / DELETE）をひとつのトランザクションとしてまとめ、
いずれか 1 件でも失敗した場合はすべてロールバックされる。

v105.1.0 で `batch_get`（GET の一括送信）、v105.2.0 で `deep_insert`（ネスト POST）を実装した。
本バージョンでは Change Set — アトミックな複数 write — を `batch.fav` に追加し、
SAP write 系操作の基盤を完成させる。

---

## Goals

- `runes/sap-odata/batch.fav` に `patch` 関数と `change_set` 関数を追加する
- `mod v105300_tests` を `driver.rs` に追加し、2 テストで各関数の存在を確認する
- `CHANGELOG.md` に v105.3.0 エントリを追加する

---

## Syntax / API Examples

```favnir
import rune "sap-odata/batch"

-- v105.3.0: Change Set に含めるのは write 操作（PATCH 等）のみ
stage AtomicUpdate {
  bind patch_req <- batch.patch("/A_BusinessPartner('1000001')", "{\"BusinessPartnerName\":\"New Name\"}")
  bind result    <- batch.change_set(ctx.sap, [patch_req])
  Result.ok(result)
}

pipeline AtomicBatch = AtomicUpdate
```

**`batch.post` について**: ロードマップのコード例では `batch.post(path, { ... })` も `change_set` に渡しているが、
`batch.post` は v105.3.0 のスコープ外。後続バージョンで追加予定。
Change Set に含める操作は v105.3.0 時点では `patch` のみ。

### `batch.fav` 追加 API（v105.3.0 スコープ）

```favnir
-- PATCH リクエスト文字列を生成する（Change Set 内での使用を想定）
-- path: OData エンティティパス（例: "/A_BusinessPartner('1000001')"）
-- payload: JSON 文字列（更新フィールドのみ）
-- NOTE: v105.3.0 はスタブ実装。後続バージョンで実 HTTP PATCH ボディに昇格予定。
public fn patch(path: String, payload: String) -> String

-- 複数の write 操作をアトミックに実行する Change Set
-- sap_client: SAP 接続ベース URL
-- requests: Change Set に含める操作リスト（patch/post 等の文字列）
-- NOTE: v105.3.0 はスタブ実装。後続バージョンで $batch Change Set HTTP 送信に昇格予定。
public fn change_set(sap_client: String, requests: List<String>) -> Result<String, String>
```

**ロードマップ記述との差異**: ロードマップではレコードリテラル `{ BusinessPartnerName: "..." }` を
直接渡す形式で記述されているが、v105.3.0 はスタブ実装のため `payload: String`（JSON 文字列）を引数とする。
レコードリテラルから JSON 文字列への自動変換は後続バージョンで対応予定。

---

## Files to Modify

| ファイル | 変更種別 | 内容 |
|---|---|---|
| `runes/sap-odata/batch.fav` | 更新 | `patch` / `change_set` 関数追加 |
| `fav/src/driver.rs` | 更新 | `mod v105300_tests` 追加（2 テスト） |
| `CHANGELOG.md` | 更新 | v105.3.0 エントリ追加 |
| `versions/current.md` | 更新 | 進行中バージョンを v105.3.0 に更新 |

**Note**: `fav/Cargo.toml` の version は `105.0.0` のまま維持する。

---

## Success Criteria

- `cargo test v105300` で 2/2 PASS
- `cargo test -- --test-threads=1` で 4,398 passed, 0 failures
- `runes/sap-odata/batch.fav` に `public fn change_set` と `public fn patch` が含まれる

---

## Error Codes

新規エラーコードなし。
