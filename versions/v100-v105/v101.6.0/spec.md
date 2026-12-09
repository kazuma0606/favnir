# Spec: v101.6.0 — `fav sap-mock` コマンド

## Background

ローカル開発時に実際の SAP システムへの接続なしに sap-odata Rune を開発・テストできる環境が必要。
`json-server`（Node.js）を使い、`infra/e2e-demo/sap-odata/mock/db.json` を自動的にサーブする
`fav sap-mock` コマンドをワンコマンドで起動する。

現時点で `infra/e2e-demo/sap-odata/mock/db.json` には `BusinessPartnerCollection` / `SalesOrderCollection`
の 2 コレクションが格納されている。

## Goals

1. `fav sap-mock [--port <PORT>]` コマンドを追加する（デフォルトポート: 4004）
2. `db.json` のトップレベルキーからエンドポイント一覧を自動生成して表示する
3. `json-server` を子プロセスとして起動し、Ctrl+C まで待機する
4. `json-server` が未インストールの場合はインストール手順を表示してエラー終了する

## CLI インターフェース

```bash
$ fav sap-mock --port 4004
Starting SAP mock server...
  Data: infra/e2e-demo/sap-odata/mock/db.json
  Port: 4004

  Endpoints:
    GET  http://localhost:4004/BusinessPartnerCollection
    POST http://localhost:4004/BusinessPartnerCollection
    GET  http://localhost:4004/SalesOrderCollection
    POST http://localhost:4004/SalesOrderCollection

SAP mock server running. Press Ctrl+C to stop.
```

エラー（json-server 未インストール）:
```bash
$ fav sap-mock
error: json-server is not installed.
Install it with: npm install -g json-server
```

## 実装方針

### `cmd_sap_mock` 関数（driver.rs）

```rust
pub fn cmd_sap_mock(port: u16, data_path: &str) -> String
```

1. `data_path` のファイルが存在しなければ `"error: db.json not found: {data_path}"` を返す
2. ファイルを読み込み `serde_json::from_str` でパース、トップレベルキーを列挙する
3. 起動メッセージ（Data: / Port: / Endpoints:）を出力する
4. `std::process::Command::new("npx")` で `json-server --port {port} --watch {data_path}` を起動
   - `npx` が失敗した場合は `json-server` を直接試す
   - 子プロセス spawn に失敗した場合は `"error: json-server is not installed.\nInstall it with: npm install -g json-server"` を返す
5. 子プロセスの終了を `child.wait()` で待機する
6. 終了後 `""` を返す（出力は既に print 済み）

### `main.rs` — `Some("sap-mock")` 追加

```rust
Some("sap-mock") => {
    let port = args.iter()
        .position(|a| a == "--port")
        .and_then(|i| args.get(i + 1))
        .and_then(|s| s.parse::<u16>().ok())
        .unwrap_or(4004);
    let data_path = "infra/e2e-demo/sap-odata/mock/db.json";
    let result = cmd_sap_mock(port, data_path);
    if !result.is_empty() {
        eprintln!("{}", result);
        process::exit(1);
    }
}
```

## Success Criteria

- `fav sap-mock --port 4004` を実行すると起動メッセージが表示され `json-server` が起動する
- `db.json` のキー名がエンドポイント一覧に正しく反映される
- `json-server` 未インストール時は適切なエラーと install 手順が表示される
- `cargo test` で `mod v101600_tests` の 2 テストが pass する
- `cargo build` が成功し `cargo clippy` が無警告で pass する

## Files to Modify

| ファイル | 変更内容 |
|---|---|
| `fav/src/driver.rs` | `cmd_sap_mock` 関数追加 + `mod v101600_tests` 追加 |
| `fav/src/main.rs` | `cmd_sap_mock` use 追加 + `Some("sap-mock")` サブコマンド追加 |
| `fav/Cargo.toml` | version `101.5.0` → `101.6.0` |
| `CHANGELOG.md` | v101.6.0 エントリ追加 |
| `versions/current.md` | 最新安定版を v101.6.0 に更新 |
| `MILESTONE.md` | 本バージョンでは更新しない（v102.0.0 宣言バージョンで実施） |
| `site/` MDX | 本バージョンでは対象外（v101.8.0「SAP HTTP クライアント完全ガイド」で一括実施） |

## Notes

- `json-server` の起動は `npx json-server` を優先し、失敗時に `json-server` 直接呼び出しにフォールバックする
- `data_path` はプロジェクトルートからの相対パスとして扱う（`fav sap-mock` は fav.toml があるディレクトリから実行することを前提とする）
- Favnir 言語機能・VM・Rune の変更なし（Rust CLI 拡張のみ）
- `serde_json` は既に `Cargo.toml` の dependencies に含まれている
- **エンドポイント表示仕様**: ロードマップの CLI 出力例は概略であり、実装では db.json のトップレベルキーを走査して全コレクションに GET/POST を両方表示する（json-server がデフォルトで全コレクションに CRUD エンドポイントを提供するため）
- **json-server 未インストール時のユニットテスト**: 実行時副作用（プロセス起動）を伴うため `mod v101600_tests` での自動テスト対象外。db.json not found ケースは返り値文字列で検証可能だが、テスト追加は v101.9.0 安定化スプリントのスコープとする
