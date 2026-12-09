# Spec: v101.5.0 — `fav sap ping` コマンド

## Background

本番 SAP 環境への接続確認は毎回パイプラインを実行しないと確認できない。
v101.5.0 では `fav sap ping` サブコマンドを追加し、`fav.toml` の `[sap]` セクションを読み込んで
実際に HTTP GET を送り、SAP への疎通・認証を確認できるようにする。

実装は Rust の `driver.rs` に `cmd_sap_ping` 関数を追加し、`main.rs` に `sap` サブコマンドを追加する。
Favnir 言語機能の変更なし（VM primitive / checker / compiler の変更なし）。

## Goals

1. `fav/src/driver.rs` に `pub fn cmd_sap_ping(cfg: &crate::toml::SapTomlConfig) -> String` を追加する
2. `fav/src/main.rs` に `Some("sap")` サブコマンドを追加する（`ping` サブサブコマンドで `cmd_sap_ping` を呼び出す）
3. `fav/src/driver.rs` に `mod v101500_tests`（2 件）を追加する
4. `fav/Cargo.toml` のバージョンを `101.5.0` に更新する
5. `CHANGELOG.md` に v101.5.0 エントリを追加する
6. `versions/current.md` を v101.5.0 に更新する

## API 仕様

### CLI インターフェース

```bash
$ fav sap ping
Checking SAP connection...
  URL:    https://my.sap.example.com/sap/opu/odata/sap
  Client: 100
  Auth:   Basic

  GET /A_BusinessPartner?$top=1 ... 200 OK (245ms)

SAP connection: OK
```

`fav.toml` に `[sap]` セクションが存在しない場合:
```
error: [sap] section not found in fav.toml
```

### cmd_sap_ping シグネチャ（Rust）

```rust
pub fn cmd_sap_ping(cfg: &crate::toml::SapTomlConfig) -> String
```

- `cfg.base_url` が `None` の場合は `"error: SAP base_url is not configured"` を返す
- テスト URL: `{base_url}/A_BusinessPartner?$top=1`
- Basic 認証ヘッダーを構築: `Authorization: Basic base64(username:password)`
- ureq を使って HTTP GET を送信（既存の Cargo 依存）
- レスポンスの HTTP ステータスコードと経過時間（ミリ秒）を出力に含める
- ureq が `Ok(resp)` を返した場合: `SAP connection: OK`（HTTP ステータスコードも出力）
- ureq が `Err(ureq::Error::Status(status, _))` を返した場合: `SAP connection: FAILED — HTTP {status}`
- ureq が `Err(e)` を返した場合（タイムアウト等）: `SAP connection: FAILED — {e}`

### main.rs サブコマンド構造

```rust
Some("sap") => {
    let sub = args.get(2).map(|s| s.as_str());
    match sub {
        Some("ping") => {
            // fav.toml の [sap] セクションを読み込んで cmd_sap_ping を呼ぶ
        }
        _ => {
            eprintln!("usage: fav sap ping");
            process::exit(1);
        }
    }
}
```

## Success Criteria

- `cargo test -j 8 -- --test-threads=1` で 4,313 tests, 0 failures
- `driver.rs` に `pub fn cmd_sap_ping` が存在する
- `main.rs` に `"sap"` サブコマンドが存在する

## Files to Modify

- `fav/src/driver.rs` — `cmd_sap_ping` 関数追加 + `mod v101500_tests` 追加
- `fav/src/main.rs` — `Some("sap")` サブコマンド追加
- `fav/Cargo.toml` — バージョン更新（101.4.0 → 101.5.0）
- `CHANGELOG.md` — v101.5.0 エントリ追加
- `versions/current.md` — v101.5.0 に更新

## Notes

- `SapTomlConfig` の各フィールドは `Option<String>` なので `unwrap_or_default()` / `unwrap_or_else(|| "100".into())` 等でデフォルト処理する
- `cmd_sap_ping` は文字列を返す（`println!` は main.rs 側で呼ぶ）
- ureq は既存の Cargo 依存（vm.rs が使用済み）— 新規 crate 追加不要
- HTTP タイムアウトは `.timeout(std::time::Duration::from_millis(10_000))` で 10 秒に設定する（ureq 2.x の `.timeout()` は接続・読み取りを統合管理する）
- Basic 認証は `base64::encode` ではなく `use base64::Engine as _; base64::engine::general_purpose::STANDARD.encode(...)` を使う（既存パターン）
- Favnir 言語機能の変更なし（VM primitive / checker / compiler / runes の変更なし）
- MILESTONE.md: 機能バージョンのため更新不要（v102.0.0 宣言バージョンで実施）
- site/ MDX: v101.8.0「SAP HTTP クライアント完全ガイド」で一括実施（本バージョンでは対象外）
