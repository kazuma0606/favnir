# Spec: v102.1.0 — `api` キーワード定義

## Background

Sprint 3（SAP API Exposure）の第一歩として、Favnir の型から REST エンドポイントを宣言する
`api` キーワードを言語に追加する。v102.2.0 以降の `fav serve`・Lambda 自動生成の基盤となる。

## Goals

1. `fav/src/frontend/lexer.rs` に `TkApi` トークンを追加する
2. `fav/src/ast.rs` に `ApiDecl` AST ノードを追加する
3. `fav/src/frontend/parser.rs` に `api` 宣言のパース処理を追加する
4. `fav/src/driver.rs` に `mod v102100_tests`（+2 tests）を追加する
5. `CHANGELOG.md`・`versions/current.md`・ロードマップを更新する

## 構文仕様

### 基本形（ルート宣言のみ）

```favnir
-- REST エンドポイント宣言（構文定義）
api BusinessPartnerApi {
    GET  /partners                  -> Page<BusinessPartner>
    GET  /partners/{id: String}     -> BusinessPartner
    POST /partners                  -> BusinessPartner  with NewBusinessPartner
}
```

### ハンドラ接続形（v102.2.0 以降で使用）

```favnir
api BusinessPartnerApi {
    GET /partners -> Page<BusinessPartner>
        = fn(ctx: AppCtx, page: Int, top: Int) -> Result<Page<BusinessPartner>, String> {
            bind partners <- ctx.sap.business_partners(BusinessPartnerFilter {
                country: Option.none(), category: Option.none(),
                changed_after: Option.none(), top: Option.some(top)
            })
            Result.ok(Page { value: partners, total: List.length(partners) })
        }
}
```

本バージョンでは基本形（ルート宣言のみ）のパースを実装する。ハンドラ接続は任意対応とする。

## AST 定義

```rust
// ast.rs に追加
pub struct ApiRoute {
    pub method: String,       // "GET" | "POST" | "PUT" | "PATCH" | "DELETE"
    pub path: String,         // "/partners/{id: String}" など
    pub response_type: String, // "Page<BusinessPartner>" など
    pub request_type: Option<String>, // POST with NewBusinessPartner など
}

pub struct ApiDecl {
    pub name: String,
    pub routes: Vec<ApiRoute>,
}
```

## トークン追加

```rust
// lexer.rs に追加
TkApi,  // "api" キーワード
```

## New Tests（v102100_tests, +2）

```rust
mod v102100_tests {
    #[test]
    fn lexer_has_api_token() {
        let src = include_str!("../src/frontend/lexer.rs");
        assert!(src.contains("TkApi") || src.contains("\"api\""),
            "lexer.rs should define the api keyword token");
    }

    #[test]
    fn ast_has_api_decl() {
        let src = include_str!("../src/ast.rs");
        assert!(src.contains("ApiDecl"),
            "ast.rs should define ApiDecl struct");
    }
}
```

## Success Criteria

- `cargo test -- --test-threads=1` で **4,327 tests, 0 failures**
- `cargo clippy --locked -- -D warnings` pass
- `./target/debug/fav fmt --check self/compiler.fav` pass
- `./target/debug/fav fmt --check self/checker.fav` pass
- `ast.rs` に `ApiDecl` と `ApiRoute` 構造体が定義されている
- `lexer.rs` に `TkApi` トークンが追加されている
- `parser.rs` が `api Name { ... }` 構文をパースできる（パーサーテストは driver.rs 内に記述）

## Error Codes

新規エラーコードなし（パーサー追加のみ）。`api` ブロック内の構文エラーは既存エラー体系（E0001〜）を流用する。

## Files to Modify

| ファイル | 変更内容 |
|---|---|
| `fav/Cargo.toml` | `version = "102.0.0"` → `"102.1.0"` |
| `fav/src/frontend/lexer.rs` | `TkApi` トークン + `"api"` キーワードマッピング追加 |
| `fav/src/ast.rs` | `ApiRoute` struct / `ApiDecl` struct 追加 |
| `fav/src/frontend/parser.rs` | `parse_api_decl` 関数追加、トップレベルパース分岐に `TkApi` を追加 |
| `fav/src/driver.rs` | `mod v102100_tests` 追加 + バージョン文字列更新 |
| `CHANGELOG.md` | v102.1.0 エントリを最上部に追加 |
| `versions/current.md` | 最終更新日 + 最新安定版を更新 |
| `versions/roadmap/roadmap-v102.1-v103.0.md` | v102.1.0 行を「完了 ✅」+ テスト数修正 |
| `versions/roadmap/roadmap-v100.1-v105.0.md` | v102.1.0 行を「完了 ✅」+ テスト数修正 |

> **設計注記（実装結果）**: `ApiDecl` は `Item::ApiDecl(ApiDecl)` variant として `Item` 列挙型に追加した。
> 当初の案（`Program` 独立フィールド）から変更した理由: `Item` variant として追加する方が既存の item 処理パイプライン（`fmt.rs` / `ast.rs::span()` 等）と一貫性が高い。
> exhaustive match が必要なファイル（`checker.rs` 2箇所 / `fmt.rs` / `driver.rs` の symbols match）にはすべて `Item::ApiDecl(_) => {}` stub を追加した。
> `compiler.rs` は `if let` パターンのみ使用で exhaustive match なし（対応不要）。

## テスト数備考

- v102.0.0 完了時点の実際のテスト数: **4,325**
- 本バージョン（+2 tests）後の目標: **4,327**
- ロードマップ表記（4323+2=4325）は v102.0.0 ベース数の誤差があるが、実績値を優先する
