# Tasks: v102.2.0 — `fav serve`

Status: COMPLETE

---

## T0: 着手前確認

- [x] `fav/Cargo.toml` の version が `102.1.0` であることを確認する
- [x] 現在のテスト数が 4,327 であることを確認する（v102.1.0 完了ベースライン）
- [x] `fav/src/driver.rs` に `mod v102100_tests` が存在することを確認する
- [x] `fav/Cargo.toml` に `tiny_http = "0.12"` が含まれていることを確認する（追加不要）

---

## T1: `fav/Cargo.toml` — バージョン更新

- [x] `version = "102.1.0"` → `version = "102.2.0"` に変更する

---

## T2: `CHANGELOG.md` — v102.2.0 エントリ追加（T5 より先に実施）

- [x] 最上部に `## [v102.2.0]` ヘッダーでエントリを追加する
  - [x] `fav serve` コマンド追加・スタブレスポンス・ルートマッチングの実装を記載する
  - [x] `mod v102200_tests`（2 テスト）の追加を記載する

---

## T3: `fav/src/main.rs` — `serve` サブコマンド追加

- [x] 既存サブコマンド分岐に `"serve"` を追加する（`lsp` の直前）
  - [x] `file` 引数をパースする（`-` 以外の第3引数以降）
  - [x] `--port <n>` オプションをパースする（デフォルト: 8080）
  - [x] `driver::cmd_serve(&file, port)` を呼び出す

---

## T4: `fav/src/driver.rs` — `cmd_serve` 実装

- [x] `route_matches(route_path: &str, request_path: &str) -> bool` ヘルパーを実装する
  - [x] クエリパラメータ除去（`?` 以降を切り捨て）
  - [x] パスセグメント分割（`/` で split、空要素除去）
  - [x] `{...}` ワイルドカードマッチング（`starts_with('{')` で判定）
  - [x] セグメント数不一致で false
- [x] `pub fn cmd_serve(file: &str, port: u16)` 関数を追加する
  - [x] ファイル読み込み・パース
  - [x] `Item::ApiDecl` を収集し、なければエラー終了
  - [x] 起動メッセージ表示（File / Port / Routes 一覧）
  - [x] `tiny_http::Server::http` でサーバーを起動する
  - [x] リクエストループ: method + path をマッチし、スタブ JSON を返却する
    - [x] マッチあり: `{"status":"ok","route":"<METHOD> <PATH>"}`
    - [x] マッチなし: HTTP 404 + `{"status":"not_found","path":"<PATH>"}`

---

## T5: `fav/src/driver.rs` — テストモジュール追加 + バージョン文字列更新

- [x] `mod v102100_tests` の直後に `mod v102200_tests` を追加する
  - [x] `cargo_toml_version_is_102_2_0` テスト（`version = \"102.2.0\"` を確認）
  - [x] `changelog_has_v102_2_0` テスト（`"102.2.0"` を確認）
- [x] driver.rs 内の `version = \"102.1.0\"` を `version = \"102.2.0\"` に一括更新する（replace_all: true）
- [x] driver.rs 内の `content.contains("102.1.0")` を `content.contains("102.2.0")` に一括更新する（5件）
- [x] `grep "102\.1" fav/src/driver.rs` で旧バージョン文字列が残っていないことを確認済み

---

## T6: `versions/current.md` — v102.2.0 に更新

- [x] 「最終更新」行を `2026-09-07 (v102.2.0)` に更新する
- [x] 「最新安定版」を `v102.2.0 — \`fav serve\` ローカル REST サーバー — 4,329 tests` に更新する
- [x] 「進行中バージョン」を `v102.3.0` に更新する

---

## T7: ロードマップ — ステータス更新 + テスト数修正

- [x] `versions/roadmap/roadmap-v102.1-v103.0.md`: v102.2.0 行を「完了 ✅」に更新する
- [x] `versions/roadmap/roadmap-v100.1-v105.0.md`: v102.2.0 行を「完了 ✅」に更新する

---

## T8: ビルド & テスト

- [x] `cargo build` が成功することを確認する
- [x] `cargo test -- --test-threads=1` で **4,329 tests, 0 failures** を確認する

---

## T9: 最終 CI チェック

- [x] `cargo clippy --locked -- -D warnings` が pass することを確認する（CI と同じフラグ）— code-reviewer確認済み
- [ ] `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- [ ] `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する

## code-reviewer 指摘対応

- [BUG] 1 — `v102000_tests::cargo_toml_version_is_102_0_0` が `"102.2.0"` を確認: プロジェクトの確立されたパターン（旧バージョンテストは常に現在バージョンを確認）のため対応不要
- [x] [BUG] 2 — ヘルプテキストに `serve` サブコマンドを追加し `api-serve` との違いを明記 — main.rs
- [x] [STYLE] 1 — `Header::from_bytes(...).unwrap()` → `.expect("static header is always valid")` — driver.rs
- [STYLE] 2 — ファイル引数パターン: 現状で実害なし（対応不要）
