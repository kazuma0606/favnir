# Tasks: v102.8.0 — サイトドキュメント（SAP API Exposure ガイド）

Status: COMPLETE

---

## T0: 着手前確認

- [x] `fav/Cargo.toml` の version が `102.7.0` であることを確認する
- [x] 現在のテスト数が 4,340 であることを確認する（v102.7.0 完了ベースライン＋code-reviewer 追加 1 件）
- [x] `fav/src/driver.rs` に `mod v102700_tests` が存在することを確認する
- [x] `site/content/docs/guides/sap-api-exposure.mdx` がまだ存在しないことを確認する
- [x] `infra/e2e-demo/sap-odata/api.fav` が存在することを確認する（v102.7.0 完了の証拠）

---

## T1: `fav/Cargo.toml` — バージョン更新

- [x] `version = "102.7.0"` → `version = "102.8.0"` に変更する

---

## T2: `CHANGELOG.md` — v102.8.0 エントリ追加（T4 より先に実施）

> **注意**: `changelog_has_v102_8_0` テスト（T4 で追加）がビルド時に通るよう、CHANGELOG 更新を先に実施する。

- [x] 最上部に `## [v102.8.0]` ヘッダーでエントリを追加する
  - [x] `site/content/docs/guides/sap-api-exposure.mdx` 新規作成を記載する
  - [x] `mod v102800_tests`（2 tests）の追加を記載する

---

## T3: `site/content/docs/guides/sap-api-exposure.mdx` — 新規作成

- [x] フロントマターを設定する（title / order: 13 / category: "Guide" / description）
- [x] 「全体像」セクションを作成する
  - [x] `api` 宣言 → `fav serve` → Lambda → OpenAPI の流れを表で示す
- [x] 「`api` 宣言構文」セクションを作成する
  - [x] `auth: Bearer` フィールドの説明
  - [x] GET / POST ルート定義の例（`infra/e2e-demo/sap-odata/api.fav` と同内容）
- [x] 「`fav serve` — ローカル REST サーバー」セクションを作成する
  - [x] 起動コマンド例（`fav serve api.fav --port 8080 --token secret`）
  - [x] Bearer 認証リクエスト例（`curl -H "Authorization: Bearer secret" ...`）
  - [x] ページネーションヘッダーの例（`Link: <next>`, `X-Total-Count`）
- [x] 「Lambda ハンドラ自動生成」セクションを作成する
  - [x] `fav build --target lambda-api api.fav --out ./lambda-handler/` コマンド例
  - [x] 生成ファイル一覧（`src/main.rs`, `Cargo.toml`, `Makefile`）
- [x] 「OpenAPI スキーマ出力」セクションを作成する
  - [x] `fav api-spec api.fav --format openapi` コマンド例
  - [x] 出力 JSON の一部例
- [x] 「E2E デモ」セクションを作成する
  - [x] `infra/e2e-demo/sap-odata/api.fav` を参照したステップバイステップ手順

---

## T4: `fav/src/driver.rs` — テストモジュール追加 + バージョン文字列更新

- [x] `mod v102700_tests` の直前に `mod v102800_tests` を追加する
  - [x] `cargo_toml_version_is_102_8_0` テスト（`version = \"102.8.0\"` を確認）
  - [x] `changelog_has_v102_8_0` テスト（`\"102.8.0\"` を確認）
- [x] driver.rs 内の `102.7.0` を `102.8.0` に一括更新する（`replace_all: true`）
- [x] `grep "102\.7" fav/src/driver.rs` で旧バージョン文字列が残っていないことを確認する

---

## T5: `versions/current.md` — v102.8.0 に更新

- [x] 「最終更新」行を `2026-09-08 (v102.8.0)` に更新する
- [x] 「最新安定版」を `v102.8.0 — SAP API Exposure ガイド — 4,342 tests` に更新する
- [x] 「進行中バージョン」を `v102.9.0` に更新する

---

## T6: ロードマップ — ステータス更新 + テスト数実績反映

- [x] `versions/roadmap/roadmap-v102.1-v103.0.md`: v102.8.0 行を「完了 ✅」に更新する
- [x] `versions/roadmap/roadmap-v100.1-v105.0.md`: v102.8.0 行を「完了 ✅」に更新する

> **注意**: ロードマップのテスト数は v102.7.0 のコードレビュー対応（+1 件）により実績が
> 計画値（4,339）より 1 件多い（4,340）。これを受けて v102.8.0 以降の全行を修正済み（spec-reviewer 対応）。
> 追加修正が必要な場合のみ実施すること。

---

## T7: ビルド & テスト

- [x] `cargo build` が成功することを確認する
- [x] `cargo test -- --test-threads=1` で **4,342 tests, 0 failures** を確認する

---

## T8: 最終 CI チェック

- [x] `cargo clippy --locked -- -D warnings` が pass することを確認する（CI と同じフラグ）
- [x] `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- [x] `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する
