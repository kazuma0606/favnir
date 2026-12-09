# Tasks: v102.5.0 — Bearer トークン認証ミドルウェア

Status: COMPLETE

---

## T0: 着手前確認

- [x] `fav/Cargo.toml` の version が `102.4.0` であることを確認する
- [x] 現在のテスト数が 4,333 であることを確認する（v102.4.0 完了ベースライン）
- [x] `fav/src/driver.rs` に `mod v102400_tests` が存在することを確認する
- [x] `fav/src/ast.rs` の `ApiDecl` 構造体を確認する（`auth` フィールドがまだないことを確認）
- [x] `fav/src/frontend/parser.rs` の `parse_api_decl` を読んで `auth:` の挿入箇所を特定する

---

## T1: `fav/Cargo.toml` — バージョン更新

- [x] `version = "102.4.0"` → `version = "102.5.0"` に変更する

---

## T2: `CHANGELOG.md` — v102.5.0 エントリ追加（T7 より先に実施）

> **注意**: `changelog_has_v102_5_0` テスト（T7 で追加）がビルド時に通るよう、CHANGELOG 更新を先に実施する。

- [x] 最上部に `## [v102.5.0]` ヘッダーでエントリを追加する
  - [x] `auth: Bearer` フィールド追加・`fav serve --token` オプション追加・401 認証チェック実装を記載する
  - [x] `mod v102500_tests`（2 テスト）の追加を記載する

---

## T3: `fav/src/ast.rs` — `ApiDecl` に `auth` フィールド追加

- [x] `ApiDecl` 構造体に `pub auth: Option<String>` フィールドを追加する（`routes` の前）
- [x] `ApiDecl` を struct literal で構築している箇所に `auth: None` を追加する（コンパイルエラーを修正）

---

## T4: `fav/src/frontend/parser.rs` — `parse_api_decl` に `auth:` パース追加

- [x] `parse_api_decl` の実装を読んで正確な挿入箇所を確認する
- [x] ルートパースループの前に `auth:` フィールドの検出を追加する
  - [x] `Ident("auth")` + `Colon` + `Ident(<type>)` のシーケンスを検出する
  - [x] 認証タイプを `auth: Some(type_string)` として記録する
- [x] `ApiDecl { ..., auth, ... }` に `auth` フィールドを追加する

---

## T5: `fav/src/main.rs` — `fav serve` に `--token` オプション追加

- [x] `serve` サブコマンドの引数パーサーに `--token <value>` を追加する
- [x] `driver::cmd_serve(&file, port, token)` の呼び出しにトークンを渡すよう変更する
- [x] ヘルプテキストの `serve` 行に `[--token <value>]` を追記する

---

## T6: `fav/src/driver.rs` — `cmd_serve` 修正

- [x] `grep "cmd_serve" fav/src/driver.rs` で既存テストコード内の呼び出し箇所を確認し、`token: None` を追加する
- [x] `cmd_serve` のシグネチャを `(file: &str, port: u16, token: Option<&str>)` に変更する
- [x] 起動時の auth チェックを追加する
  - [x] `ApiDecl.auth == Some("Bearer")` のとき `effective_token` を解決する（`--token` → `FAV_API_TOKEN` → なし）
  - [x] `auth: Bearer` かつトークン未設定の場合、エラーメッセージで exit(1)
- [x] 起動メッセージに auth ありの場合 `Auth: Bearer (token configured)` 行を追加する
- [x] リクエストループ内で Bearer 認証チェックを追加する
  - [x] `Authorization` ヘッダーを取得する（大文字小文字区別なし）
  - [x] `bearer ` プレフィックスを除いたトークン値を比較する
  - [x] 不正な場合は HTTP 401 + JSON エラーボディを返す（`{"status":"unauthorized","message":"..."}`）

---

## T7: `fav/src/driver.rs` — テストモジュール追加 + バージョン文字列更新

- [x] `mod v102400_tests` の直前に `mod v102500_tests` を追加する
  - [x] `cargo_toml_version_is_102_5_0` テスト（`version = \"102.5.0\"` を確認）
  - [x] `changelog_has_v102_5_0` テスト（`"102.5.0"` を確認）
- [x] driver.rs 内の `102.4.0` を `102.5.0` に一括更新する（replace_all: true）
- [x] `grep "102\.4" fav/src/driver.rs` で旧バージョン文字列が残っていないことを確認する

---

## T8: `versions/current.md` — v102.5.0 に更新

- [x] 「最終更新」行を `2026-09-08 (v102.5.0)` に更新する
- [x] 「最新安定版」を `v102.5.0 — Bearer トークン認証ミドルウェア — 4,335 tests` に更新する
- [x] 「進行中バージョン」を `v102.6.0` に更新する

---

## T9: ロードマップ — ステータス更新

- [x] `versions/roadmap/roadmap-v102.1-v103.0.md`: v102.5.0 行を「完了 ✅」に更新する
- [x] `versions/roadmap/roadmap-v100.1-v105.0.md`: v102.5.0 行を「完了 ✅」に更新する

---

## T10: ビルド & テスト

- [x] `cargo build` が成功することを確認する
- [x] `cargo test -- --test-threads=1` で **4,335 tests, 0 failures** を確認する

---

## T11: 最終 CI チェック

- [x] `cargo clippy --locked -- -D warnings` が pass することを確認する（CI と同じフラグ）
- [x] `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- [x] `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する

---

## code-reviewer 対応（実装後）

- [STYLE] `&v["bearer ".len()..]` → `v.to_lowercase().strip_prefix("bearer ")` に変更 → 修正済み
- [SECURITY] 404 ボディの `path_only` に `json_escape()` を適用 → 修正済み
- 修正後 `cargo test` → **4,335 tests, 0 failures** 確認済み
