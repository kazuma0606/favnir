# Tasks: v101.8.0 — SAP HTTP クライアント完全ガイド（サイトドキュメント）

Status: COMPLETE

---

## T0: 着手前確認

- [x] `fav/Cargo.toml` の version が `101.7.0` であることを確認する
- [x] 現在のテスト数が 4,317 であることを確認する（v101.7.0 完了ベースライン）
- [x] `fav/src/driver.rs` に `mod v101700_tests` が存在することを確認する
- [x] `site/content/docs/guides/` ディレクトリが存在することを確認する
- [x] `site/content/docs/guides/sap-http-client.mdx` が存在しないことを確認する（未作成を確認）

---

## T1: `fav/Cargo.toml` — バージョン更新（最初に実施）

- [x] `version = "101.7.0"` → `version = "101.8.0"` に変更する

---

## T2: `site/content/docs/guides/sap-http-client.mdx` — 新規作成

- [x] frontmatter を追加する（title / order / category / description）
- [x] **概要セクション** を作成する（v101.x スプリント成果物一覧テーブル）
- [x] **fav.toml 設定セクション** を作成する
  - [x] `[sap]` セクションの全フィールドを記載する（base_url / client / username / password / auth / timeout_ms / max_retry）
- [x] **認証セクション** を作成する
  - [x] Basic 認証の説明を記載する
  - [x] OAuth2 Bearer トークン（`acquire_oauth2_token` / `BtpCredential`）の説明を記載する
- [x] **CSRF トークンセクション** を作成する
  - [x] write 操作前の必須フローを説明する
  - [x] `fetch_csrf_token` / `odata_post_with_csrf` の使用例を記載する（`bind` 構文使用）
- [x] **OData ページネーションセクション** を作成する
  - [x] `@odata.nextLink` を使った全件取得ループを説明する
  - [x] `odata_next_link` / `odata_has_next_page` の使用例を記載する（`bind` 構文使用）
- [x] **タイムアウト / リトライセクション** を作成する
  - [x] `SapConfig.timeout_ms` / `SapConfig.max_retry` の設定方法を記載する
- [x] **write 操作セクション** を作成する
  - [x] `odata_create` / `odata_update` / `odata_delete` の使い方を記載する（`bind` 構文使用）
- [x] **fav sap ping セクション** を作成する
  - [x] コマンド実行例と出力例を記載する
- [x] **fav sap-mock セクション** を作成する
  - [x] コマンド実行例と出力例を記載する
- [x] Favnir コード例はすべて `bind` 構文を使用し `let` を使っていないことを確認する

---

## T3: `fav/src/driver.rs` — テストモジュール追加

- [x] `mod v101700_tests` の直後に `mod v101800_tests` を追加する
- [x] `sap_http_client_guide_exists` テストを追加する
  - [x] `std::path::Path::new("../site/content/docs/guides/sap-http-client.mdx").exists()` を確認する
- [x] `sap_http_client_guide_covers_key_topics` テストを追加する
  - [x] `src.contains("CSRF")` を確認する
  - [x] `src.contains("OAuth2") || src.contains("Bearer")` を確認する
  - [x] `src.contains("nextLink") || src.contains("ページネーション")` を確認する
  - [x] `src.contains("fav sap ping")` を確認する
  - [x] `src.contains("fav sap-mock")` を確認する
- [x] driver.rs 内の `contains("version = \"101.7.0\"")` を `contains("version = \"101.8.0\"")` に一括更新する
- [x] driver.rs 内の `contains("101.7.0")` を `contains("101.8.0")` に一括更新する（ベアパターン）
- [x] `grep "101\.7" fav/src/driver.rs` で旧バージョン文字列が残っていないことを確認する（コメント内履歴表記は除く）

---

## T4: `CHANGELOG.md` — v101.8.0 エントリ追加

- [x] 最上部に `## [v101.8.0]` ヘッダーでエントリを追加する
  - [x] `site/content/docs/guides/sap-http-client.mdx` 新規作成を記載する（各セクション一覧）
  - [x] `mod v101800_tests` の追加（2 テスト）を記載する
- [x] MILESTONE.md: 本バージョンでは更新しない（v102.0.0 宣言バージョンで実施）

---

## T5: `versions/current.md` — v101.8.0 に更新

- [x] 「最終更新」行を `2026-09-06 (v101.8.0)` に更新する
- [x] 「最新安定版」を `v101.8.0` に更新する

---

## T6: ビルド & テスト

- [x] `cargo build` が成功することを確認する
- [x] `cargo test -j 8 -- --test-threads=1` で 4,319 tests, 0 failures を確認する

---

## T7: 最終 CI チェック

- [x] `cargo clippy --locked -- -D warnings` が pass することを確認する（CI と同じフラグ）
- [x] `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- [x] `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する

---

## code-reviewer 指摘対応（実装後）

| 指摘 | 優先度 | 対応 |
|---|---|---|
| `order: 15` — 13/14 が欠番で連番不整合 | MED | `order: 13` に変更 ✅ |
| `default_config` 例で `ctx.env` エラー挙動が未説明 | LOW | NOTE コメントを追加（env 未設定時エラー・本番推奨方法）✅ |
| ページネーション例でループ継続方法が不明 | MED | `fetch_next_page(cfg, next_url)` 例を追加 + 高レベル API 推奨注記 ✅ |
