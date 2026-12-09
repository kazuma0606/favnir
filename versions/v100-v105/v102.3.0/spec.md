# Spec: v102.3.0 — Lambda ハンドラ自動生成

## Background

v102.2.0 で `fav serve` によるローカル REST サーバーを実装した。v102.3.0 では `api` 宣言から
AWS Lambda ハンドラを自動生成する `fav build --target lambda-api` オプションを追加する。
「SAP → Favnir → 外部アプリ」を Lambda 経由でサーバーレスに公開する基盤を提供する。

## Goals

1. `fav/src/main.rs` に `fav build --target lambda-api <file> [--out <dir>]` ルーティングを追加する
2. `fav/src/driver.rs` に `cmd_build_lambda_api` 関数を実装する
   - 指定 Favnir ファイルをパースして `ApiDecl` を収集する
   - 出力ディレクトリに `src/main.rs` / `Cargo.toml` / `Makefile` を生成する
3. `fav/src/driver.rs` に `mod v102300_tests`（+2 tests）を追加する
4. `CHANGELOG.md`・`versions/current.md`・ロードマップを更新する

## CLI 仕様

```bash
# 基本形
$ fav build --target lambda-api api.fav --out ./lambda-handler/

# 実行例
Generating Lambda handler...
  File:   api.fav
  Output: ./lambda-handler/

  Generated:
    ./lambda-handler/src/main.rs    -- Lambda エントリポイント
    ./lambda-handler/Cargo.toml     -- 依存関係
    ./lambda-handler/Makefile       -- デプロイ用

$ cd lambda-handler && make deploy
```

`--out` 省略時はカレントディレクトリに `lambda-handler/` を作成する。

## 生成ファイル仕様

### `src/main.rs`

`api` 宣言の各ルートを `match` で振り分ける Lambda エントリポイントを生成する。

```rust
// 生成例（api BusinessPartnerApi { GET /partners -> Page<BusinessPartner> } から）
use lambda_http::{run, service_fn, Body, Error, Request, Response};

async fn function_handler(event: Request) -> Result<Response<Body>, Error> {
    let method = event.method().as_str().to_uppercase();
    let path = event.uri().path();
    let body = match (method.as_str(), path) {
        ("GET", "/partners") => r#"{"status":"ok","route":"GET /partners"}"#,
        ("GET", p) if p.starts_with("/partners/") => r#"{"status":"ok","route":"GET /partners/{id}"}"#,
        ("POST", "/partners") => r#"{"status":"ok","route":"POST /partners"}"#,
        _ => return Ok(Response::builder().status(404).body(r#"{"status":"not_found"}"#.into())?),
    };
    Ok(Response::builder().status(200)
        .header("Content-Type", "application/json")
        .body(body.into())?)
}

#[tokio::main]
async fn main() -> Result<(), Error> {
    run(service_fn(function_handler)).await
}
```

### `Cargo.toml`

```toml
[package]
name = "lambda-handler"
version = "0.1.0"
edition = "2021"

[[bin]]
name = "bootstrap"
path = "src/main.rs"

[dependencies]
lambda_http = "0.10"
tokio = { version = "1", features = ["full"] }
serde_json = "1"

[profile.release]
opt-level = "z"
lto = true
codegen-units = 1
strip = true
```

### `Makefile`

```makefile
.PHONY: build deploy clean

build:
	cargo build --release --target x86_64-unknown-linux-musl

deploy: build
	zip -j lambda.zip target/x86_64-unknown-linux-musl/release/bootstrap
	aws lambda update-function-code --function-name lambda-handler --zip-file fileb://lambda.zip

clean:
	cargo clean
	rm -f lambda.zip
```

## New Tests（v102300_tests, +2）

```rust
mod v102300_tests {
    #[test]
    fn cargo_toml_version_is_102_3_0() {
        let src = include_str!("../Cargo.toml");
        assert!(src.contains("version = \"102.3.0\""));
    }

    #[test]
    fn changelog_has_v102_3_0() {
        let src = include_str!("../../CHANGELOG.md");
        assert!(src.contains("102.3.0"));
    }
}
```

## Success Criteria

- `cargo test -- --test-threads=1` で **4,331 tests, 0 failures**
- `cargo clippy --locked -- -D warnings` pass
- `./target/debug/fav fmt --check self/compiler.fav` pass
- `./target/debug/fav fmt --check self/checker.fav` pass
- `fav build --target lambda-api` コマンドが存在し、3ファイルを生成する
- `api` 宣言のないファイルに対してエラーメッセージで終了する

## Error Codes

新規エラーコードなし。エラーケース:
- ファイルが読み込めない → `"error: cannot read <file>: <reason>"`
- `api` 宣言がない → `"error: no \`api\` declaration found in <file>"`
- 出力ディレクトリが作成できない → `"error: cannot create output directory <dir>: <reason>"`

## Files to Modify

| ファイル | 変更内容 |
|---|---|
| `fav/Cargo.toml` | `version = "102.2.0"` → `"102.3.0"` |
| `fav/src/main.rs` | `build --target lambda-api` の分岐を追加 |
| `fav/src/driver.rs` | `cmd_build_lambda_api` 関数実装 + `mod v102300_tests` 追加 |
| `CHANGELOG.md` | v102.3.0 エントリを最上部に追加 |
| `versions/current.md` | 最終更新日 + 最新安定版を更新 |
| `versions/roadmap/roadmap-v102.1-v103.0.md` | v102.3.0 行を「完了 ✅」+ テスト数修正 |
| `versions/roadmap/roadmap-v100.1-v105.0.md` | v102.3.0 行を「完了 ✅」+ テスト数修正 |

## 設計注記

- Lambda ハンドラの生成は `cmd_build_lambda_api` が文字列テンプレートで行う（コンパイラ出力ではない）
- `{param: Type}` 形式のパスパラメータは `p.starts_with("/prefix/")` パターンに変換する（簡略実装）
- 生成された Lambda ハンドラはスタブレスポンスを返す（v102.2.0 の `fav serve` と同様の設計）
- ハンドラ本体の実際のロジック実装は v102.x 将来バージョンに委ねる
- `fav build` の既存 `--target` 分岐（`lambda` / `docker` 等）に `lambda-api` を追加する形で実装する
- 生成ファイルへの AST/型チェックの影響なし（純粋なコード生成）
