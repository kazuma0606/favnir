# Tasks: v102.4.0 — OpenAPI スキーマ自動出力

Status: COMPLETE

---

## T0: 着手前確認

- [x] `fav/Cargo.toml` の version が `102.3.0` であることを確認する
- [x] 現在のテスト数が 4,331 であることを確認する（v102.3.0 完了ベースライン）
- [x] `fav/src/driver.rs` に `mod v102300_tests` が存在することを確認する
- [x] `fav/src/main.rs` のサブコマンド分岐を確認し、`api-spec` の追加箇所を特定する

---

## T1: `fav/Cargo.toml` — バージョン更新

- [x] `version = "102.3.0"` → `version = "102.4.0"` に変更する

---

## T2: `CHANGELOG.md` — v102.4.0 エントリ追加（T5 より先に実施）

> **注意**: `changelog_has_v102_4_0` テスト（T5 で追加）がビルド時に通るよう、CHANGELOG 更新を先に実施する。

- [x] 最上部に `## [v102.4.0]` ヘッダーでエントリを追加する
  - [x] `fav api-spec --format openapi` コマンド追加・OpenAPI 3.0 JSON 生成を記載する
  - [x] `mod v102400_tests`（2 テスト）の追加を記載する

---

## T3: `fav/src/main.rs` — `api-spec` サブコマンド追加

- [x] `main.rs` のサブコマンド分岐を読んで正確な追加箇所を特定する
- [x] `"api-spec"` アームを追加する
  - [x] `file` 引数をパースする（`-` 以外の第3引数以降）
  - [x] `--format <fmt>` オプションをパースする（デフォルト: `"openapi"`）
  - [x] `--out <file>` オプションをパースする（省略時: None → stdout）
  - [x] `driver::cmd_api_spec(&file, format, out)` を呼び出す
- [x] ヘルプテキストに `api-spec` を追加する

---

## T4: `fav/src/driver.rs` — `cmd_api_spec` / `generate_openapi_json` 実装

- [x] `generate_openapi_json(decls: &[&crate::ast::ApiDecl]) -> String` を実装する
  - [x] `info.title` に最初の ApiDecl の name を使用する
  - [x] 全ルートを `paths` オブジェクトに変換する（path → method → operation）
  - [x] `{param: Type}` 形式のパスパラメータを `{param}` パスと `parameters` 配列に変換する
  - [x] `operationId` を `method_path_segments` 形式で生成する（例: `get_partners_id`）
  - [x] 2スペースインデントの JSON 文字列を返す
- [x] `pub fn cmd_api_spec(file: &str, format: &str, out: Option<&str>)` を実装する
  - [x] 未知の `format` に対してエラー終了する（`"error: unknown format '...'; supported: openapi"`）
  - [x] ファイル読み込み・パース・`ApiDecl` 収集
  - [x] `api` 宣言がなければエラー終了
  - [x] `generate_openapi_json` でスキーマ生成
  - [x] `out` が `Some` → ファイル書き出し + `"Generated: <file>"` 表示
  - [x] `out` が `None` → stdout に JSON 出力

---

## T5: `fav/src/driver.rs` — テストモジュール追加 + バージョン文字列更新

- [x] `mod v102300_tests` の直前に `mod v102400_tests` を追加する
  - [x] `cargo_toml_version_is_102_4_0` テスト（`version = \"102.4.0\"` を確認）
  - [x] `changelog_has_v102_4_0` テスト（`"102.4.0"` を確認）
- [x] driver.rs 内の `102.3.0` を `102.4.0` に一括更新する（replace_all: true）
- [x] `grep "102\.3" fav/src/driver.rs` で旧バージョン文字列が残っていないことを確認する（コメント内履歴表記は除く）

---

## T6: `versions/current.md` — v102.4.0 に更新

- [x] 「最終更新」行を `2026-09-08 (v102.4.0)` に更新する
- [x] 「最新安定版」を `v102.4.0 — OpenAPI スキーマ自動出力 — 4,333 tests` に更新する
- [x] 「進行中バージョン」を `v102.5.0` に更新する

---

## T7: ロードマップ — ステータス更新

- [x] `versions/roadmap/roadmap-v102.1-v103.0.md`: v102.4.0 行を「完了 ✅」に更新する
- [x] `versions/roadmap/roadmap-v100.1-v105.0.md`: v102.4.0 行を「完了 ✅」に更新する

---

## T8: ビルド & テスト

- [x] `cargo build` が成功することを確認する
- [x] `cargo test -- --test-threads=1` で **4,333 tests, 0 failures** を確認する

---

## T9: 最終 CI チェック

- [x] `cargo clippy --locked -- -D warnings` が pass することを確認する（CI と同じフラグ）
- [x] `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- [x] `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する

## code-reviewer 指摘対応

- [x] [BUG] 1 — `generate_openapi_json` の JSON 文字列エスケープなし → 既存の `json_escape` 関数を利用して `title` / `summary` / `operationId` / `openapi_path` / `name` をエスケープ（重複定義を削除）
- [BUG] 3/4 — 旧バージョンテストが現在バージョンをチェック: 確立されたプロジェクトパターンのため対応不要
- [STYLE] 5/6/7 — 軽微のため対応不要
