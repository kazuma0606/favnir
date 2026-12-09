# v105.6.0 Spec — SAP セッション管理

Date: 2026-09-12
Status: 計画中

---

## Background

SAP OData 接続では毎リクエストごとに Bearer トークンを取得するのが基本だが、
トークン取得には HTTP ラウンドトリップが発生し、大量リクエスト時にオーバーヘッドとなる。
セッション管理によってトークンを TTL（有効期限）内でキャッシュし、
再取得を抑制することでパフォーマンスを改善できる。

v105.5.0 までのスプリントで SAP 接続の基盤 Rune を整備してきた。
本バージョンでは Bearer トークンキャッシュと SAP セッション再利用を担う
`runes/sap-odata/session.fav` を新規作成する。

---

## Goals

- `runes/sap-odata/session.fav` を新規作成し、`session_create` / `session_get` 関数を公開する
- `mod v105600_tests` を `driver.rs` に追加し、2 テストで各関数の存在を確認する
- `CHANGELOG.md` に v105.6.0 エントリを追加する

---

## Syntax / API Examples

```favnir
import rune "sap-odata/session"

-- v105.6.0 スタブ: セッション識別子を作成し、セッション経由で GET を実行する
stage FetchWithSession {
  bind sess   <- session.session_create(ctx.sap, 3600)
  bind result <- session.session_get(sess, "/A_BusinessPartner?$top=100")
  Result.ok(result)
}

pipeline SessionFetch = FetchWithSession
```

**ロードマップ記述との差異**:
- ロードマップでは `session.create(ctx.sap, ttl_seconds: 3600)` という名前付き引数形式を使用しているが、v105.6.0 はスタブ実装のため `session_create(sap_client, ttl_seconds)` という関数形式・位置引数で提供する。
- ロードマップの `sess.get(path)` はメソッドチェーン形式だが、v105.6.0 は `session_get(sess, path)` という関数形式で提供する。
- `session_` プレフィックスは `batch.fav` の `batch_get` / `batch_execute` と同様のモジュール内命名規約に準拠。
- **型昇格マイグレーション方針**: v105.6.0 の `sap_client: String` は後続バージョンで `SapConfig` 型（または `SapClient` 相当）に昇格し、`session_create` の戻り値型も `String` から `SapSession` 型に変更される予定。この変更は破壊的変更となるため、呼び出し元の更新が必要になる。

### `session.fav` 公開 API（v105.6.0 スコープ）

```favnir
-- SAP セッション識別子を生成する（TTL 付きトークンキャッシュのスタブ）
-- sap_client: SAP 接続ベース URL
-- ttl_seconds: セッション有効期間（秒）
-- NOTE: v105.6.0 はスタブ実装。後続バージョンで Bearer トークンキャッシュを実装した SapSession 型に昇格予定。
public fn session_create(sap_client: String, ttl_seconds: Int) -> String

-- セッション経由で OData GET リクエストを実行する
-- session: session_create で生成したセッション識別子
-- path: OData エンティティパス（例: "/A_BusinessPartner?$top=100"）
-- NOTE: v105.6.0 はスタブ実装。後続バージョンでキャッシュ済みトークンを使用した実 HTTP GET に昇格予定。
public fn session_get(session: String, path: String) -> Result<String, String>
```

---

## Files to Modify

| ファイル | 変更種別 | 内容 |
|---|---|---|
| `runes/sap-odata/session.fav` | 新規作成 | `session_create` / `session_get` 関数実装 |
| `fav/src/driver.rs` | 更新 | `mod v105600_tests` 追加（2 テスト） |
| `CHANGELOG.md` | 更新 | v105.6.0 エントリ追加 |
| `versions/current.md` | 更新 | 進行中バージョンを v105.6.0 に更新 |

**Note**: `fav/Cargo.toml` の version は `105.0.0` のまま維持する。

---

## Success Criteria

- `cargo test v105600` で 2/2 PASS
- `cargo test -- --test-threads=1` で 4,404 passed, 0 failures
- `runes/sap-odata/session.fav` が存在し `public fn session_create` と `public fn session_get` を含む

---

## Error Codes

新規エラーコードなし。
