# Plan: v102.1.0 — `api` キーワード定義

## 実装順序

### Step 1: `fav/Cargo.toml` — バージョン更新

`version = "102.0.0"` を `"102.1.0"` に変更する。

### Step 2: `fav/src/ast.rs` — `ApiDecl` / `ApiRoute` 追加

既存の `struct` / `type` などのトップレベル宣言の近くに追加する：

```rust
#[derive(Debug, Clone)]
pub struct ApiRoute {
    pub method: String,
    pub path: String,
    pub response_type: String,
    pub request_type: Option<String>,
}

#[derive(Debug, Clone)]
pub struct ApiDecl {
    pub name: String,
    pub routes: Vec<ApiRoute>,
}
```

`Program` 構造体の `decls` / `items` フィールドに `ApiDecl` を収容できるよう、トップレベル列挙型（`TopLevelItem` など）にバリアントを追加する。

### Step 3: `fav/src/frontend/lexer.rs` — `TkApi` 追加

キーワードテーブルに `"api"` → `TkApi` を追加する：

```rust
"api" => Token::TkApi,
```

`Token` enum に `TkApi` バリアントを追加する。

### Step 4: `fav/src/frontend/parser.rs` — `parse_api_decl` 追加

トップレベルのパース分岐（`TkStruct` / `TkFn` / `TkType` などを処理している場所）に `TkApi` を追加し、
`parse_api_decl` 関数を実装する：

```
parse_api_decl:
  consume TkApi
  name = parse_ident
  consume TkLBrace
  routes = []
  while not TkRBrace:
    method = parse_ident   // GET | POST | PUT | PATCH | DELETE
    path   = parse_path    // /partners/{id: String} のような文字列
    consume TkArrow (->)
    response_type = parse_type_str
    request_type = if TkWith: parse_type_str else None
    routes.push(ApiRoute { method, path, response_type, request_type })
  consume TkRBrace
  ApiDecl { name, routes }
```

パスは `/` で始まる文字列としてパースする。型は文字列として保持（AST 表現）。

### Step 5: `CHANGELOG.md` — v102.1.0 エントリ追加（T4 に対応、driver.rs テスト前に実施）

最上部に追加する。

### Step 6: `fav/src/driver.rs` — テストモジュール追加 + バージョン文字列更新

1. `mod v102000_tests` の直後に `mod v102100_tests` を追加する：
   - `lexer_has_api_token`: `include_str!("../src/frontend/lexer.rs")` に `"TkApi"` または `"\"api\""` が含まれることを確認
   - `ast_has_api_decl`: `include_str!("../src/ast.rs")` に `"ApiDecl"` が含まれることを確認

2. バージョン文字列一括更新：
   - `version = \"102.0.0\"` → `version = \"102.1.0\"`
   - ベアパターン `contains("102.0.0")` → `contains("102.1.0")`

3. `grep "102\.0" fav/src/driver.rs` で残存がないことを確認する（コメント内履歴は除く）。

### Step 7: `versions/current.md` — 更新

- 「最終更新」行を `2026-09-07 (v102.1.0)` に更新する
- 「最新安定版」を `v102.1.0` に更新する

### Step 8: ロードマップ — ステータス更新

- `roadmap-v102.1-v103.0.md`: v102.1.0 行を「完了 ✅」に更新する
- `roadmap-v100.1-v105.0.md`: v102.1.0 行を「完了 ✅」に更新する

### Step 9: ビルド & テスト

```bash
cargo build
cargo test -- --test-threads=1
```

4,327 tests, 0 failures を確認する。

### Step 10: CI チェック

```bash
cargo clippy --locked -- -D warnings
./target/debug/fav fmt --check self/compiler.fav
./target/debug/fav fmt --check self/checker.fav
```
