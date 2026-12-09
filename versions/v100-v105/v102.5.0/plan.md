# Plan: v102.5.0 — Bearer トークン認証ミドルウェア

## 実装ステップ（依存順）

### Step 1: `fav/Cargo.toml` — バージョン更新

`version = "102.4.0"` → `"102.5.0"` に変更する。新規 Cargo 依存なし。

### Step 2: `CHANGELOG.md` — エントリ追加（テスト追加より先）

`changelog_has_v102_5_0` テストが driver.rs に追加される前に CHANGELOG を更新する。
最上部に `## [v102.5.0]` エントリを追加する。

### Step 3: `fav/src/ast.rs` — `ApiDecl` に `auth` フィールド追加

```rust
pub struct ApiDecl {
    pub name: String,
    pub auth: Option<String>,  // v102.5.0: "Bearer" など。None = 認証なし
    pub routes: Vec<ApiRoute>,
    pub span: Span,
}
```

`ApiDecl` を構築しているすべての箇所に `auth: None` を追加する（主に driver.rs のテスト内、parser.rs）。

### Step 4: `fav/src/frontend/parser.rs` — `parse_api_decl` で `auth:` をパース

`parse_api_decl` 内で、ルートをパースするループの前に `auth:` フィールドの検出を追加する。
実装前に `parse_api_decl` の現在の実装を読んで正確な挿入箇所を確認する。

```rust
// ルートパースループの前に挿入
let mut auth: Option<String> = None;
// ピーク: Ident("auth") + Colon の場合
if self.peek_ident("auth") {
    self.advance(); // consume "auth"
    self.expect(TokenKind::Colon)?;
    // 次の識別子が認証タイプ（"Bearer" 等）
    let auth_type = self.expect_ident()?;
    auth = Some(auth_type);
}
```

`ApiDecl { name, auth, routes, span }` として返す。

### Step 5: `fav/src/main.rs` — `fav serve` に `--token` オプション追加

`serve` サブコマンドの引数パーサーに `--token` を追加する。

```rust
Some("serve") => {
    let file = ...;
    let port = ...;
    let token = args.iter().position(|a| a == "--token")
        .and_then(|i| args.get(i + 1))
        .map(String::as_str);
    driver::cmd_serve(&file, port, token);
}
```

ヘルプテキストにも `--token` オプションを追記する。

### Step 6: `fav/src/driver.rs` — `cmd_serve` 修正

`cmd_serve` のシグネチャを `(file: &str, port: u16, token: Option<&str>)` に変更する。

実装前に `driver.rs` 内で `cmd_serve` を直接呼び出している既存テストコード（`v102200_tests` 等）を
`grep "cmd_serve"` で確認し、シグネチャ変更に合わせて `token: None` を追加してコンパイルエラーを解消する。

起動時の auth チェック:
```rust
// api_decl に auth: Some("Bearer") がある場合
// NG（コンパイルエラー: env_var の String が一時的に drop される）:
//   token.or_else(|| std::env::var("FAV_API_TOKEN").ok().as_deref())
// 正しい実装:
let env_token = std::env::var("FAV_API_TOKEN").ok();
let effective_token = token.or(env_token.as_deref());
if auth_required && effective_token.is_none() {
    eprintln!("error: auth: Bearer requires --token <value> or FAV_API_TOKEN env var");
    std::process::exit(1);
}
```

`auth_required` の判定: ファイル内の **いずれかの** `ApiDecl` に `auth: Some("Bearer")` があれば認証必須とする
（混在ファイルでは全ルートに認証を適用する最も安全な実装とする）。

起動メッセージに `Auth:` 行を追加（auth あり: `Bearer (token configured)` / なし: 非表示）。

リクエストループ内での認証チェック:
```rust
if auth_required {
    let auth_header = request.headers().iter()
        .find(|h| h.field.equiv("Authorization"))
        .map(|h| h.value.as_str());
    let valid = match auth_header {
        Some(v) if v.to_lowercase().starts_with("bearer ") => {
            &v["bearer ".len()..] == expected_token
        }
        _ => false,
    };
    if !valid {
        // 401 レスポンスを返して continue
    }
}
```

### Step 7: `fav/src/driver.rs` — `mod v102500_tests` 追加 + バージョン文字列更新

`mod v102400_tests` の直前に追加する。

```rust
#[cfg(test)]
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

バージョン文字列一括更新:
- `102.4.0` を `102.5.0` に replace_all: true

### Step 8: `versions/current.md` — v102.5.0 に更新

- 「最終更新」を `2026-09-08 (v102.5.0)` に更新
- 「最新安定版」を `v102.5.0 — Bearer トークン認証ミドルウェア — 4,335 tests` に更新
- 「進行中バージョン」を `v102.6.0` に更新

### Step 9: ロードマップ更新

`roadmap-v102.1-v103.0.md` / `roadmap-v100.1-v105.0.md` の v102.5.0 行を「完了 ✅」に更新。

### Step 10: ビルド & テスト

```bash
cargo build
cargo test -- --test-threads=1
# 期待: 4,335 tests, 0 failures
```

### Step 11: CI チェック

```bash
cargo clippy --locked -- -D warnings
./target/debug/fav fmt --check self/compiler.fav
./target/debug/fav fmt --check self/checker.fav
```
