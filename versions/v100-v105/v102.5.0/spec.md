# Spec: v102.5.0 — Bearer トークン認証ミドルウェア

## Background

v102.4.0 で `fav api-spec` による OpenAPI スキーマ生成を実装した。
v102.5.0 では `fav serve` で起動したローカル REST サーバーに Bearer トークン認証を追加する。
`api` 宣言に `auth: Bearer` フィールドを追加し、`Authorization: Bearer <token>` ヘッダーを検証する。
不正なリクエストは HTTP 401 で返す。これにより SAP データを REST API として外部公開する際のセキュリティ基盤を提供する。

## Goals

1. `fav/src/ast.rs` の `ApiDecl` に `auth: Option<String>` フィールドを追加する
2. `fav/src/frontend/parser.rs` の `parse_api_decl` で `auth: Bearer` フィールドをパースする
3. `fav/src/main.rs` の `fav serve` に `--token <value>` オプションを追加する
4. `fav/src/driver.rs` の `cmd_serve` を変更して Bearer 認証チェックを実装する
5. `fav/src/driver.rs` に `mod v102500_tests`（+2 tests）を追加する
6. `CHANGELOG.md`・`versions/current.md`・ロードマップを更新する

## Syntax / API 仕様

### `api` 宣言の `auth:` フィールド

```favnir
-- auth: Bearer を指定すると fav serve がヘッダーを検証する
api BusinessPartnerApi {
    auth: Bearer
    GET  /partners                  -> Page<BusinessPartner>
    GET  /partners/{id: String}     -> BusinessPartner
    POST /partners                  -> BusinessPartner  with NewBusinessPartner
}
```

`auth:` フィールドは `api` ブロック先頭（ルートより前）に書く。
値は現時点で `Bearer` のみサポート。省略した場合は認証なし（既存動作と互換）。

### `fav serve` コマンドの変更

```bash
# トークンを指定して起動
$ fav serve api.fav --port 8080 --token mysecrettoken

# --token 省略時は FAV_API_TOKEN 環境変数を使用
$ FAV_API_TOKEN=mysecrettoken fav serve api.fav --port 8080

# 認証ありエンドポイントにアクセス
$ curl -H "Authorization: Bearer mysecrettoken" http://localhost:8080/partners
{"status":"ok","route":"GET /partners"}

# トークンなし → 401
$ curl http://localhost:8080/partners
{"status":"unauthorized","message":"Authorization: Bearer <token> header required"}

# 不正トークン → 401
$ curl -H "Authorization: Bearer wrongtoken" http://localhost:8080/partners
{"status":"unauthorized","message":"invalid token"}
```

### 起動時の表示

```
Starting Favnir API server...
  File: api.fav
  Port: 8080
  Auth: Bearer (token configured)

  Routes:
    GET  http://localhost:8080/partners
    ...
```

## 設計詳細

### `ApiDecl.auth` フィールド

```rust
pub struct ApiDecl {
    pub name: String,
    pub auth: Option<String>,  // "Bearer" など。None = 認証なし
    pub routes: Vec<ApiRoute>,
    pub span: Span,
}
```

既存コードで `ApiDecl` を構築している箇所（parser.rs の `parse_api_decl`）にデフォルト `auth: None` を追加する。

### `cmd_serve` シグネチャ変更

```rust
pub fn cmd_serve(file: &str, port: u16, token: Option<&str>)
```

`token` は `--token` CLI フラグまたは `FAV_API_TOKEN` 環境変数から取得。

### 認証チェックロジック

```rust
// api_decl.auth == Some("Bearer") のとき
// 1. Authorization ヘッダーを取得
// 2. "Bearer <token>" 形式かチェック
// 3. token 値が設定済みトークンと一致するかチェック
// 4. 不一致 → HTTP 401 + JSON エラーボディ
```

### トークン設定の優先順位

1. `--token <value>` CLI フラグ（最優先）
2. `FAV_API_TOKEN` 環境変数
3. なし（`auth: Bearer` を使用している場合は起動時エラー）

## New Tests（v102500_tests, +2）

```rust
mod v102500_tests {
    #[test]
    fn cargo_toml_version_is_102_5_0() {
        let src = include_str!("../Cargo.toml");
        assert!(src.contains("version = \"102.5.0\""));
    }

    #[test]
    fn changelog_has_v102_5_0() {
        let src = include_str!("../../CHANGELOG.md");
        assert!(src.contains("102.5.0"));
    }
}
```

## Success Criteria

- `cargo test -- --test-threads=1` で **4,335 tests, 0 failures**
- `cargo clippy --locked -- -D warnings` pass
- `./target/debug/fav fmt --check self/compiler.fav` pass
- `./target/debug/fav fmt --check self/checker.fav` pass
- `auth: Bearer` を持つ api 宣言のパースが成功する
- `auth:` フィールドなしの api 宣言が引き続き正常にパースされる（後方互換）
- `fav serve` に `--token` を渡すと Bearer 認証が有効になる
- 正しいトークンのリクエストが 200 を返す
- トークンなし・不正トークンのリクエストが 401 を返す
- `auth: Bearer` かつトークン未設定の場合、起動時にエラーメッセージで終了する

## Error Cases

新規エラーコードなし。エラーケース:

**auth あり api と auth なし api の混在**: 同一ファイル内に `auth: Bearer` の api と `auth:` なしの api が混在する場合、全ルートに認証を適用する（最も安全な実装）。
- `auth: Bearer` かつ `--token` も `FAV_API_TOKEN` も未設定 → `"error: auth: Bearer requires --token <value> or FAV_API_TOKEN env var"` で exit(1)
- リクエストに `Authorization` ヘッダーなし → HTTP 401 + `{"status":"unauthorized","message":"Authorization: Bearer <token> header required"}`
- トークン値不一致 → HTTP 401 + `{"status":"unauthorized","message":"invalid token"}`

## Files to Modify

| ファイル | 変更内容 |
|---|---|
| `fav/Cargo.toml` | `version = "102.4.0"` → `"102.5.0"` |
| `fav/src/ast.rs` | `ApiDecl` に `auth: Option<String>` 追加 |
| `fav/src/frontend/parser.rs` | `parse_api_decl` で `auth: Bearer` フィールドをパース |
| `fav/src/main.rs` | `fav serve` に `--token <value>` オプション追加、`cmd_serve` 呼び出しにトークン渡す |
| `fav/src/driver.rs` | `cmd_serve` シグネチャ変更 + Bearer 認証チェック実装 + `mod v102500_tests` 追加 |
| `CHANGELOG.md` | v102.5.0 エントリを最上部に追加 |
| `versions/current.md` | 最終更新日 + 最新安定版を更新 |
| `versions/roadmap/roadmap-v102.1-v103.0.md` | v102.5.0 行を「完了 ✅」に更新 |
| `versions/roadmap/roadmap-v100.1-v105.0.md` | v102.5.0 行を「完了 ✅」に更新 |

## 設計注記

- `auth:` フィールドは `api` ブロック内でルート行の前に置く。パーサーはルートの前に `auth:` が来たら `Option<String>` として記録し、ルートパースに進む
- `auth` はキーワードではなくただの識別子として扱う（ソフトキーワード）
- `fav serve` 以外（`fav api-spec` / `fav build --target lambda-api`）は `auth` フィールドを無視する（影響なし）
- `cmd_serve` の既存呼び出し箇所が 1 箇所（main.rs）のみであるため、シグネチャ変更の影響範囲は小さい
- HTTP 401 レスポンスのボディは JSON 形式（`Content-Type: application/json`）
- `Authorization: Bearer ` プレフィックス（大文字小文字区別なし）の後ろの値をトークンとして扱う
