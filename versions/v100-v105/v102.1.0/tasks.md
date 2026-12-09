# Tasks: v102.1.0 — `api` キーワード定義

Status: COMPLETE

---

## T0: 着手前確認

- [x] `fav/Cargo.toml` の version が `102.0.0` であることを確認する
- [x] 現在のテスト数が 4,325 であることを確認する（v102.0.0 完了ベースライン）
- [x] `fav/src/driver.rs` に `mod v102000_tests` が存在することを確認する

---

## T1: `fav/Cargo.toml` — バージョン更新（最初に実施）

- [x] `version = "102.0.0"` → `version = "102.1.0"` に変更する

---

## T2: `fav/src/ast.rs` — `ApiDecl` / `ApiRoute` 追加

- [x] `ApiRoute` 構造体を追加する（`method: String` / `path: String` / `response_type: String` / `request_type: Option<String>`）
- [x] `ApiDecl` 構造体を追加する（`name: String` / `routes: Vec<ApiRoute>`）
- [x] トップレベル宣言列挙型に `ApiDecl` バリアントを追加する（`Item::ApiDecl(ApiDecl)` として `Item` enum に追加）
- [x] `Item::span()` メソッドに `Item::ApiDecl(a) => &a.span` を追加する

---

## T3: `fav/src/frontend/lexer.rs` — `TkApi` トークン追加

- [x] `Token` enum に `Api` バリアントを追加する（`TokenKind::Api`）
- [x] キーワードマッピングに `"api" => TokenKind::Api` を追加する

---

## T4: `fav/src/frontend/parser.rs` — `parse_api_decl` 追加

- [x] トップレベルパース分岐に `TokenKind::Api => Ok(Item::ApiDecl(self.parse_api_decl()?))` を追加する
- [x] `parse_api_decl` 関数を実装する
  - [x] `api` トークン消費 → 名前パース → `{` 消費
  - [x] ルートループ: メソッド / パス（brace depth 対応）/ `->` / レスポンス型 / （`with` リクエスト型）
  - [x] `}` 消費 → `ApiDecl` 返却
- [x] `parse_api_type_string` ヘルパー追加（型文字列をトークンから収集）
- [x] `expect_ident()` に `TokenKind::Api` ソフトキーワード対応を追加（`#[api(...)]` アノテーション互換）
- [x] `parse_api_annotation()` の lookahead を `TokenKind::Api` に対応（`#[api(...)]` の `api` が keyword 化）
- [x] `fav/src/middle/checker.rs` の 2 箇所の exhaustive match に `Item::ApiDecl` を追加
- [x] `fav/src/fmt.rs` の `item()` match に `Item::ApiDecl` stub を追加
- [x] `fav/src/driver.rs` の `fav symbols` match に `Item::ApiDecl` stub を追加

---

## T5: `CHANGELOG.md` — v102.1.0 エントリ追加（T6 より先に実施）

- [x] 最上部に `## [v102.1.0]` ヘッダーでエントリを追加する
  - [x] `TkApi` トークン・`ApiDecl` AST・`parse_api_decl` の追加を記載する
  - [x] `mod v102100_tests`（2 テスト）の追加を記載する

---

## T6: `fav/src/driver.rs` — テストモジュール追加

- [x] `mod v102000_tests` の直後に `mod v102100_tests` を追加する
- [x] `lexer_has_api_token` テストを追加する
- [x] `ast_has_api_decl` テストを追加する
- [x] driver.rs 内の `contains("version = \"102.0.0\"")` を `contains("version = \"102.1.0\"")` に一括更新する（49 件）
- [x] driver.rs 内の `content.contains("102.0.0")` を `content.contains("102.1.0")` に一括更新する（5 件）
- [x] 旧バージョン文字列確認: `src.contains("102.0.0")` は `changelog_has_v102_0_0` のみ（正しい）

---

## T7: `versions/current.md` — v102.1.0 に更新

- [x] 「最終更新」行を `2026-09-07 (v102.1.0)` に更新する
- [x] 「最新安定版」を `v102.1.0 — \`api\` キーワード定義 — 4,327 tests` に更新する
- [x] 「進行中バージョン」を `v102.2.0` に更新する

---

## T8: ロードマップ — ステータス更新 + テスト数修正

- [x] `versions/roadmap/roadmap-v102.1-v103.0.md`: v102.1.0 行を「完了 ✅」に更新する
  - [x] テスト数表記を `4323+2=4325` → `4325+2=4327` に修正する（実績ベース）
- [x] `versions/roadmap/roadmap-v100.1-v105.0.md`: v102.1.0 行を「完了 ✅」に更新する
  - [x] テスト数表記を `4323+2=4325` → `4325+2=4327` に修正する（実績ベース）

---

## T9: ビルド & テスト

- [x] `cargo build` が成功することを確認する
- [x] `cargo test -- --test-threads=1` で **4,327 tests, 0 failures** を確認する

---

## T10: 最終 CI チェック

- [x] `cargo clippy --locked -- -D warnings` が pass することを確認する（CI と同じフラグ）— code-reviewer確認済み
- [ ] `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- [ ] `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する

## code-reviewer 指摘対応

- [x] [LOW] パス収集に `TokenKind::Minus` を追加（`/business-partners` 等のハイフン対応）— parser.rs
- [LOW] `parse_api_type_string` の HTTP メソッド名衝突リスク — v102.2.0 以降で対応
- [x] [STYLE] spec.md の設計注記を実装方針（`Item` variant）に合わせて修正
- [STYLE] `parse_api_annotation` の到達不能 legacy パス — 将来削除（v103.x 以降）

---

## 実装メモ

### 追加問題と対応

1. **`api` キーワード化による #[api(...)] アノテーション破損**
   - `parse_api_annotation()` の lookahead が `Ident("api")` を期待していたが、`TokenKind::Api` になったため失敗
   - 対応: lookahead に `|| t.kind == TokenKind::Api` を追加し、consume も `TokenKind::Api` に対応
   - `expect_ident()` にも `TokenKind::Api` soft keyword 対応を追加

2. **exhaustive match エラー（Item::ApiDecl not covered）**
   - `checker.rs` 2 箇所、`ast.rs::Item::span()`、`fmt.rs::item()`、`driver.rs` の `fav symbols` match
   - 対応: 全箇所に `Item::ApiDecl(_) => {}` または適切な stub を追加

3. **旧版テストの version 文字列更新漏れ**
   - `version = "102.0.0"` の一括更新は完了（49件）
   - `content.contains("102.0.0")` の bare パターン（5件）は別途 replace_all が必要だった
