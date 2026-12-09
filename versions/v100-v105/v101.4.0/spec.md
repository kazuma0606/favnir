# Spec: v101.4.0 — タイムアウト / リトライ設定

## Background

`SapConfig` は現在 `base_url` / `client` / `username` / `password` / `auth` の 5 フィールドのみを持つ。
本番 SAP 環境では接続タイムアウトやリトライ設定が必要だが、現状は設定手段が存在しない。

v101.4.0 では `SapConfig` に `timeout_ms: Int` と `max_retry: Int` を追加し、
デフォルト値付きのコンストラクタヘルパー `sap_config_default` を追加する。

**注意**: `timeout_ms` の実際の HTTP タイムアウト強制は VM の `Http.get_with_headers` に
タイムアウト引数を渡す新プリミティブが必要なため、本バージョンでは SapConfig フィールドとして
定義するにとどまる（実際の強制適用は将来版）。
`max_retry` についても同様にフィールド定義のみ（リトライループの VM サポートは将来版）。

## Goals

1. `runes/sap-odata/types.fav` の `SapConfig` 型に以下を追加する:
   - `timeout_ms: Int` — HTTP タイムアウト（ミリ秒）。デフォルト 30000
   - `max_retry: Int` — リトライ回数。デフォルト 3
2. `sap_config_from_env` を更新して新フィールドにデフォルト値を設定する
3. `sap_config_default` ヘルパー関数を追加する
4. `runes/sap-odata/sap_odata.fav` に `sap_config_default` の re-export を追加する
5. `fav/src/driver.rs` に `mod v101400_tests`（2 件）を追加する
6. `fav/Cargo.toml` のバージョンを `101.4.0` に更新する
7. `CHANGELOG.md` に v101.4.0 エントリを追加する
8. `versions/current.md` を v101.4.0 に更新する

## API 仕様

### SapConfig（拡張後）

```favnir
type SapConfig = {
    base_url:   String,
    client:     String,
    username:   String,
    password:   String,
    auth:       String,
    timeout_ms: Int,
    max_retry:  Int
}
```

### sap_config_from_env（更新）

```favnir
public fn sap_config_from_env() -> Result<SapConfig, String> {
    bind base_url <- Env.require("SAP_BASE_URL")
    bind username <- Env.require("SAP_USER")
    bind password <- Env.require("SAP_PASS")
    Result.ok(SapConfig {
        base_url,
        username,
        password,
        client:     Env.get_or("SAP_CLIENT", "100"),
        auth:       Env.get_or("SAP_AUTH", "basic"),
        timeout_ms: 30000,
        max_retry:  3
    })
}
```

### sap_config_default（新規）

```favnir
-- デフォルト設定（timeout_ms: 30000, max_retry: 3）で SapConfig を生成する
public fn sap_config_default(base_url: String, client: String, username: String, password: String) -> SapConfig {
    SapConfig {
        base_url,
        client,
        username,
        password,
        auth:       "basic",
        timeout_ms: 30000,
        max_retry:  3
    }
}
```

## Success Criteria

- `cargo test -j 8 -- --test-threads=1` で 4,311 tests, 0 failures
- `runes/sap-odata/types.fav` の `SapConfig` に `timeout_ms` フィールドが存在する
- `runes/sap-odata/types.fav` に `sap_config_default` 関数が存在する
- `runes/sap-odata/sap_odata.fav` に `sap_config_default` の re-export が存在する

## Files to Modify

- `runes/sap-odata/types.fav` — `SapConfig` 拡張 + `sap_config_from_env` 更新 + `sap_config_default` 追加
- `runes/sap-odata/sap_odata.fav` — `sap_config_default` re-export 追加
- `fav/src/driver.rs` — `mod v101400_tests` 追加
- `fav/Cargo.toml` — バージョン更新（101.3.0 → 101.4.0）
- `CHANGELOG.md` — v101.4.0 エントリ追加
- `versions/current.md` — v101.4.0 に更新

## Notes

- **SapConfig 破壊的変更の影響範囲**: `SapConfig { ... }` リテラル構築箇所を `runes/sap-odata/*.fav` および `infra/e2e-demo/sap-odata/*.fav` に対して grep 確認済み — `types.fav` の `sap_config_from_env` のみが該当。他ファイルは `sap_config_from_env()` 呼び出しのみのため破壊的変更の影響は最小。
- **ロードマップの `SapConfig` 定義との差異**: ロードマップのコードサンプルには `auth` フィールドが省略されているが、これは記述省略であり `auth` を削除する意図ではない。本バージョンでは既存の `auth: String` フィールドを保持した上で `timeout_ms` / `max_retry` を追加する。
- **ロードマップの `sap_config_default` に関する注記**:
  - ロードマップは `fn sap_config_default(...)` と記述しているが、re-export のため `public fn` が正しい。
  - ロードマップのパラメータ名は `user: String, pass: String` だが、`sap_config_from_env` と統一するため `username: String, password: String` を正式 API として採用する。
- **`client.fav` スコープ除外理由**: ロードマップには `client.fav`（タイムアウト付き HTTP 呼び出しに更新）が含まれるが、実際の HTTP タイムアウト強制には `Http.get_with_headers_timeout` 等の新 VM primitive が必要なため、本バージョンでは対象外とする。SapConfig フィールドとして定義するにとどまる。
- **`max_retry` テスト担保**: driver.rs テストは `contains("timeout_ms")` + `contains("public fn sap_config_default")` の 2 件。`sap_config_default` の実装コードに `max_retry: 3` が含まれるため `public fn sap_config_default` の存在確認で間接的に担保される。
- MILESTONE.md: 機能バージョンのため更新不要（v102.0.0 宣言バージョンで実施）
- site/ MDX: v101.8.0「SAP HTTP クライアント完全ガイド」で一括実施（本バージョンでは対象外）
