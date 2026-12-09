# Tasks: v102.6.0 — レスポンスページネーション

Status: COMPLETE

---

## T0: 着手前確認

- [x] `fav/Cargo.toml` の version が `102.5.0` であることを確認する
- [x] 現在のテスト数が 4,335 であることを確認する（v102.5.0 完了ベースライン）
- [x] `fav/src/driver.rs` に `mod v102500_tests` が存在することを確認する
- [x] `cmd_serve` の `routes` が現在 `Vec<(String, String)>` タプルであることを確認する（grep で確認）
- [x] `fav/src/ast.rs` の `ApiRoute` 構造体に `response_type: String` フィールドがあることを確認する（`starts_with("Page<")` 判定の前提）
- [x] `runes/sap-odata/types.fav` に `PagedResult` 型定義が存在することを確認する

---

## T1: `fav/Cargo.toml` — バージョン更新

- [x] `version = "102.5.0"` → `version = "102.6.0"` に変更する

---

## T2: `CHANGELOG.md` — v102.6.0 エントリ追加（T6 より先に実施）

> **注意**: `changelog_has_v102_6_0` テスト（T6 で追加）がビルド時に通るよう、CHANGELOG 更新を先に実施する。

- [x] 最上部に `## [v102.6.0]` ヘッダーでエントリを追加する
  - [x] `Link:` / `X-Total-Count:` ヘッダー付与・`parse_query_param` ヘルパー追加を記載する
  - [x] `routes` タプルを `(method, path, response_type)` 3-tuple に拡張したことを記載する
  - [x] `mod v102600_tests`（2 テスト）の追加を記載する

---

## T3: `fav/src/driver.rs` — `routes` タプル拡張

- [x] `grep "let routes" fav/src/driver.rs` で現在の収集ロジックの行番号を確認する
- [x] `routes` の型を `Vec<(String, String, String)>` に変更する
  - [x] `flat_map` で `r.response_type.clone()` を 3 番目の要素として追加する
- [x] `route_matches` 呼び出し部分を修正する
  - [x] `find` クロージャ内は `|(m, p, _rt)|` のまま維持する（クロージャ内では `rt` を使わないため `_rt` が正しい）
  - [x] `if let Some((m, p, rt)) = matched` の側で `rt` として受け取る（T5 で使用）

---

## T4: `fav/src/driver.rs` — `parse_query_param` ヘルパー追加

- [x] `cmd_serve` 関数の直前に `parse_query_param` ヘルパー関数を追加する

---

## T5: `fav/src/driver.rs` — Page<T> ヘッダー付与ロジック追加

- [x] リクエストループ内のマッチルート処理を修正する
  - [x] `if let Some((m, p)) = matched` → `if let Some((m, p, rt)) = matched` に変更する
  - [x] `is_page` フラグを `rt.starts_with("Page<")` で設定する
  - [x] `(status_code, body)` タプルを `(status_code, body, is_page)` に拡張する
  - [x] 404 ブランチでは `is_page: false` を設定する
- [x] `let mut response = ...` に変更する（`let response` から `let mut response` へ）
- [x] `if is_page { ... }` ブロックを追加する
  - [x] `parse_query_param(&url, "top").unwrap_or(20)` で `top` を取得する
  - [x] `parse_query_param(&url, "skip").unwrap_or(0)` で `skip` を取得する
  - [x] `next_skip = skip + top` を計算する
  - [x] `link_val` を `format!("<http://localhost:{}/...>; rel=\"next\"", port, ...)` で構築する
  - [x] `response = response.with_header(Link: link_val)` を追加する
  - [x] `response = response.with_header(X-Total-Count: 0)` を追加する

---

## T6: `fav/src/driver.rs` — テストモジュール追加 + バージョン文字列更新

- [x] `mod v102500_tests` の直前に `mod v102600_tests` を追加する
  - [x] `cargo_toml_version_is_102_6_0` テスト（`version = \"102.6.0\"` を確認）
  - [x] `changelog_has_v102_6_0` テスト（`\"102.6.0\"` を確認）
- [x] driver.rs 内の `102.5.0` を `102.6.0` に一括更新する（`replace_all: true`）
- [x] `grep "102\.5" fav/src/driver.rs` で旧バージョン文字列が残っていないことを確認する

---

## T7: `versions/current.md` — v102.6.0 に更新

- [x] 「最終更新」行を `2026-09-08 (v102.6.0)` に更新する
- [x] 「最新安定版」を `v102.6.0 — レスポンスページネーション — 4,337 tests` に更新する
- [x] 「進行中バージョン」を `v102.7.0` に更新する

---

## T8: ロードマップ — ステータス更新

- [x] `versions/roadmap/roadmap-v102.1-v103.0.md`: v102.6.0 行を「完了 ✅」に更新する
- [x] `versions/roadmap/roadmap-v100.1-v105.0.md`: v102.6.0 行を「完了 ✅」に更新する

---

## T9: ビルド & テスト

- [x] `cargo build` が成功することを確認する
- [x] `cargo test -- --test-threads=1` で **4,337 tests, 0 failures** を確認する

---

## T10: 最終 CI チェック

- [x] `cargo clippy --locked -- -D warnings` が pass することを確認する（CI と同じフラグ）
- [x] `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- [x] `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する

---

## code-reviewer 対応（実装後）

- [BUG] `v.to_lowercase().strip_prefix("bearer ")` → 小文字化後のスライスと元のトークンを比較するバグ → `v.to_ascii_lowercase().starts_with("bearer ")` で判定後、元の `v["bearer ".len()..]` でトークン抽出に修正
- [BUG] `X-Total-Count: 0` がスタブ値であることが不明 → `// TODO: スタブ実装につき 0 固定。` コメントを追加
- 修正後 `cargo test -- --test-threads=1` → **4,337 tests, 0 failures** 確認済み
