# Plan: v101.4.0 — タイムアウト / リトライ設定

## 実装順序

### Step 1: `runes/sap-odata/types.fav` — SapConfig 拡張 + sap_config_default 追加

#### 1a. `SapConfig` 型定義に 2 フィールド追加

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

#### 1b. `sap_config_from_env` を更新してデフォルト値を設定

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

#### 1c. `sap_config_default` を追加（`sap_config_from_env` の直後）

```favnir
-- デフォルト設定（timeout_ms: 30000, max_retry: 3）で SapConfig を生成する（v101.4.0）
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

### Step 2: `runes/sap-odata/sap_odata.fav` — sap_config_default re-export 追加

既存の `sap_config_from_env` re-export の直後に追加する:

```favnir
public fn sap_config_default(base_url: String, client: String, username: String, password: String) -> SapConfig {
    types.sap_config_default(base_url, client, username, password)
}
```

### Step 3: `CHANGELOG.md` — v101.4.0 エントリ追加

最上部に追加する。

### Step 4: `fav/Cargo.toml` — バージョン更新

`version = "101.3.0"` → `version = "101.4.0"` に変更する。

### Step 5: `fav/src/driver.rs` — テストモジュール追加

`mod v101300_tests { ... }` の直後に `mod v101400_tests` を追加する。
driver.rs 内の全 `101.3.0` 文字列を `101.4.0` に一括置換する。

- テスト 1: `types_fav_has_sap_config_timeout_ms`
  - `include_str!("../../runes/sap-odata/types.fav").contains("timeout_ms")`
- テスト 2: `types_fav_has_sap_config_default`
  - `include_str!("../../runes/sap-odata/types.fav").contains("public fn sap_config_default")`

### Step 6: `versions/current.md` — v101.4.0 に更新

- 「最終更新」行を `2026-09-06 (v101.4.0)` に更新する
- 「最新安定版」を `v101.4.0` に更新する

### Step 7: `cargo build` + `cargo test` — 全テスト通過確認

`cargo build` が成功することを確認する（SapConfig の型変更による破壊的コンパイルエラーを検出）。
`cargo test -j 8 -- --test-threads=1` で 4,311 tests, 0 failures を確認する。

### Step 8: CI チェック

- `cargo clippy --locked -- -D warnings` が pass することを確認する
- `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する
