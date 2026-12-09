# v105.7.0 Spec — SAP エラーリカバリ基礎

Date: 2026-09-12
Status: 計画中

---

## Background

SAP OData API はネットワーク障害や一時的なサーバーエラー（HTTP 429/503 等）が発生することがある。
本格的なリトライポリシーは Sprint 3（v108.0）で完成させる計画だが、
本バージョンでは「指数バックオフ付きリトライ」と「フォールバック処理」の基礎 Rune を
`runes/sap-odata/retry.fav` として実装する。

v105.6.0 でセッション管理（`session.fav`）を追加した。
本バージョンでは SAP API 呼び出しの堅牢性を高めるエラーリカバリ基盤を構築する。

---

## Goals

- `runes/sap-odata/retry.fav` を新規作成し、`retry_with_backoff` / `retry_with_fallback` 関数を公開する
- `mod v105700_tests` を `driver.rs` に追加し、2 テストで各関数の存在を確認する
- `CHANGELOG.md` に v105.7.0 エントリを追加する

---

## Syntax / API Examples

```favnir
import rune "sap-odata/retry"

-- v105.7.0 スタブ: パスと設定を渡してリトライ付き GET を実行する
stage FetchWithRetry {
  bind result <- retry.retry_with_backoff("/A_BusinessPartner?$top=10", 3, 500)
  Result.ok(result)
}

stage FetchWithFallback {
  bind result <- retry.retry_with_fallback("/A_BusinessPartner?$top=10", "[]")
  Result.ok(result)
}

pipeline RetryFetch    = FetchWithRetry
pipeline FallbackFetch = FetchWithFallback
```

**ロードマップ記述との差異**:
- ロードマップ（v105.7.0 コードサンプル）はクロージャ + 名前付き引数形式（`fn { ctx.sap.get(...) }`, `max_attempts: 3`）を記述していたが、v105.7.0 はスタブ実装のため文字列パス + 位置引数形式（`retry_with_backoff(path, max_attempts, base_delay_ms)`）で提供する。ロードマップのサンプルコードは関数名・シグネチャ含めて本 spec に合わせて修正済み。
- `retry_` プレフィックスは `batch.fav` の `batch_*` / `session.fav` の `session_*` と同様のモジュール内命名規約に準拠。
- クロージャ引数への対応は後続バージョン（Sprint 3 / v108.0）で実装予定。
- **型昇格マイグレーション方針**: `retry_with_fallback` の `fallback: String` 引数は v108.0 昇格時にクロージャ `fn { Result.ok("[]") }` 形式に破壊的変更する予定。後方互換は保たずバージョン間の移行ガイドを CHANGELOG に記載する。

### `retry.fav` 公開 API（v105.7.0 スコープ）

```favnir
-- 指数バックオフ付きリトライで OData パスに GET リクエストを送る
-- path: OData エンティティパス（例: "/A_BusinessPartner?$top=10"）
-- max_attempts: 最大試行回数
-- base_delay_ms: 初回リトライ待機時間（ミリ秒）
-- NOTE: v105.7.0 はスタブ実装。後続バージョンでクロージャ引数を受け取る実リトライロジックに昇格予定。
public fn retry_with_backoff(path: String, max_attempts: Int, base_delay_ms: Int) -> Result<String, String>

-- フォールバック付きで OData パスに GET リクエストを送る（失敗時は fallback を返す）
-- path: OData エンティティパス
-- fallback: 失敗時に返すデフォルト値（JSON 文字列等）
-- NOTE: v105.7.0 はスタブ実装。後続バージョンでクロージャ引数を受け取る実フォールバックロジックに昇格予定。
public fn retry_with_fallback(path: String, fallback: String) -> Result<String, String>
```

---

## Files to Modify

| ファイル | 変更種別 | 内容 |
|---|---|---|
| `runes/sap-odata/retry.fav` | 新規作成 | `retry_with_backoff` / `retry_with_fallback` 関数実装 |
| `fav/src/driver.rs` | 更新 | `mod v105700_tests` 追加（2 テスト） |
| `CHANGELOG.md` | 更新 | v105.7.0 エントリ追加 |
| `versions/current.md` | 更新 | 進行中バージョンを v105.7.0 に更新 |

**Note**: `fav/Cargo.toml` の version は `105.0.0` のまま維持する。

---

## Success Criteria

- `cargo test v105700` で 2/2 PASS
- `cargo test -- --test-threads=1` で 4,406 passed, 0 failures
- `runes/sap-odata/retry.fav` が存在し `public fn retry_with_backoff` と `public fn retry_with_fallback` を含む
- `versions/current.md` が v105.7.0 を指していること

---

## Error Codes

新規エラーコードなし。
