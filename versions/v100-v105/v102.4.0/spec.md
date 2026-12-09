# Spec: v102.4.0 — OpenAPI スキーマ自動出力

## Background

v102.3.0 で `fav build --target lambda-api` による Lambda ハンドラ自動生成を実装した。
v102.4.0 では `api` 宣言から OpenAPI 3.0 スキーマを自動生成する `fav api-spec` コマンドを追加する。
これにより SAP データを外部公開した REST API のドキュメントを自動生成できる。

## Goals

1. `fav/src/main.rs` に `fav api-spec <file> --format openapi [--out <file>]` サブコマンドを追加する
2. `fav/src/driver.rs` に `cmd_api_spec` 関数を実装する
   - 指定 Favnir ファイルをパースして `ApiDecl` を収集する
   - OpenAPI 3.0 JSON を生成して出力する（ファイルまたは stdout）
3. `fav/src/driver.rs` に `mod v102400_tests`（+2 tests）を追加する
4. `CHANGELOG.md`・`versions/current.md`・ロードマップを更新する

## CLI 仕様

```bash
# 基本形
$ fav api-spec api.fav --format openapi --out openapi.json
Generated: openapi.json

# --out 省略時は stdout に出力
$ fav api-spec api.fav --format openapi
{ "openapi": "3.0.0", ... }
```

`--format` は現時点で `openapi` のみ対応（将来: `asyncapi` / `graphql` 等）。
`--out` 省略時は stdout に JSON を出力する。

## 生成ファイル仕様

### OpenAPI 3.0 JSON

```json
{
  "openapi": "3.0.0",
  "info": {
    "title": "BusinessPartnerApi",
    "version": "1.0.0"
  },
  "paths": {
    "/partners": {
      "get": {
        "summary": "GET /partners",
        "operationId": "get_partners",
        "responses": {
          "200": {
            "description": "Success"
          }
        }
      },
      "post": {
        "summary": "POST /partners",
        "operationId": "post_partners",
        "responses": {
          "200": {
            "description": "Success"
          }
        }
      }
    },
    "/partners/{id}": {
      "get": {
        "summary": "GET /partners/{id}",
        "operationId": "get_partners_id",
        "parameters": [
          {
            "name": "id",
            "in": "path",
            "required": true,
            "schema": { "type": "string" }
          }
        ],
        "responses": {
          "200": {
            "description": "Success"
          }
        }
      }
    }
  }
}
```

パスパラメータ（`{param: Type}` 形式）は OpenAPI の `{param}` パス変数に変換する。
パラメータ型の `String` → `"type": "string"`、`Int` → `"type": "integer"`、その他は `"type": "string"` にフォールバックする。
レスポンス型は現時点ではスタブ（`"description": "Success"`）のみとする（v102.x 将来版で詳細化）。

## New Tests（v102400_tests, +2）

```rust
mod v102400_tests {
    #[test]
    fn cargo_toml_version_is_102_4_0() {
        let src = include_str!("../Cargo.toml");
        assert!(src.contains("version = \"102.4.0\""));
    }

    #[test]
    fn changelog_has_v102_4_0() {
        let src = include_str!("../../CHANGELOG.md");
        assert!(src.contains("102.4.0"));
    }
}
```

## Success Criteria

- `cargo test -- --test-threads=1` で **4,333 tests, 0 failures**
- `cargo clippy --locked -- -D warnings` pass
- `./target/debug/fav fmt --check self/compiler.fav` pass
- `./target/debug/fav fmt --check self/checker.fav` pass
- `fav api-spec api.fav --format openapi` が有効な OpenAPI 3.0 JSON を stdout に出力する
- `fav api-spec api.fav --format openapi --out openapi.json` がファイルに書き出す
- `api` 宣言のないファイルに対してエラーメッセージで終了する
- 未知の `--format` 値に対してエラーメッセージで終了する

## Error Codes

新規エラーコードなし。エラーケース:
- ファイルが読み込めない → `"error: cannot read <file>: <reason>"`
- `api` 宣言がない → `"error: no \`api\` declaration found in <file>"`
- 未知のフォーマット → `"error: unknown format '<fmt>'; supported: openapi"`

## Files to Modify

| ファイル | 変更内容 |
|---|---|
| `fav/Cargo.toml` | `version = "102.3.0"` → `"102.4.0"` |
| `fav/src/main.rs` | `api-spec` サブコマンド追加 |
| `fav/src/driver.rs` | `cmd_api_spec` / `generate_openapi_json` 実装 + `mod v102400_tests` 追加 |
| `CHANGELOG.md` | v102.4.0 エントリを最上部に追加 |
| `versions/current.md` | 最終更新日 + 最新安定版を更新 |
| `versions/roadmap/roadmap-v102.1-v103.0.md` | v102.4.0 行を「完了 ✅」に更新 |
| `versions/roadmap/roadmap-v100.1-v105.0.md` | v102.4.0 行を「完了 ✅」に更新 |

## 設計注記

- `generate_openapi_json` は `serde_json` を使わずに文字列テンプレートで JSON を構築する（既存の Lambda ハンドラ生成と同方針）
- `{param: Type}` 形式のパスパラメータは `name` と `in: "path"` に変換する
- `--format` なしで `api-spec` を呼んだ場合は `openapi` をデフォルトとする（タスクでは省略なしを前提とするが実装上は任意）
- `fav api-spec` は既存の `fav build` / `fav serve` とは独立した新規サブコマンド
