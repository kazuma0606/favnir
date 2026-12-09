# Tasks: v102.3.0 — Lambda ハンドラ自動生成

Status: COMPLETE

---

## T0: 着手前確認

- [x] `fav/Cargo.toml` の version が `102.2.0` であることを確認する
- [x] 現在のテスト数が 4,329 であることを確認する（v102.2.0 完了ベースライン）
- [x] `fav/src/driver.rs` に `mod v102200_tests` が存在することを確認する
- [x] `fav/src/main.rs` の `build` サブコマンド内の `--target` 分岐を確認し、追加箇所を特定する

---

## T1: `fav/Cargo.toml` — バージョン更新

- [x] `version = "102.2.0"` → `version = "102.3.0"` に変更する

---

## T2: `CHANGELOG.md` — v102.3.0 エントリ追加（T5 より先に実施）

> **注意**: `changelog_has_v102_3_0` テスト（T5 で追加）がビルド時に通るよう、CHANGELOG 更新を先に実施する。

- [x] 最上部に `## [v102.3.0]` ヘッダーでエントリを追加する
  - [x] `fav build --target lambda-api` コマンド追加・3ファイル生成・スタブ実装を記載する
  - [x] `mod v102300_tests`（2 テスト）の追加を記載する

---

## T3: `fav/src/main.rs` — `build --target lambda-api` 分岐を追加

- [x] `build` サブコマンドの `--target` 分岐を読み、`"lambda-api"` アームを追加する
  - [x] `--out <dir>` オプションをパースする（デフォルト: `"lambda-handler"`）
  - [x] `driver::cmd_build_lambda_api(&file, &out)` を呼び出す

---

## T4: `fav/src/driver.rs` — `cmd_build_lambda_api` 実装

- [x] `generate_lambda_main_rs(decls: &[&crate::ast::ApiDecl]) -> String` を実装する
  - [x] 各ルートを `match (method.as_str(), path)` のアームに変換する
  - [x] `{param}` 形式のパスは `p.starts_with("/prefix/")` 形式に変換する
  - [x] Lambda エントリポイントの定型コードを前後に付加する
- [x] `generate_lambda_cargo_toml() -> String` を実装する（固定テンプレート）
- [x] `generate_lambda_makefile() -> String` を実装する（固定テンプレート）
- [x] `pub fn cmd_build_lambda_api(file: &str, out_dir: &str)` を実装する
  - [x] ファイル読み込み・パース・`ApiDecl` 収集
  - [x] `api` 宣言がなければエラー終了
  - [x] `<out_dir>/src/` ディレクトリを作成する
  - [x] `src/main.rs` / `Cargo.toml` / `Makefile` を書き出す
  - [x] 生成メッセージを表示する（File / Output / Generated files 一覧）

---

## T5: `fav/src/driver.rs` — テストモジュール追加 + バージョン文字列更新

- [x] `mod v102200_tests` の直後に `mod v102300_tests` を追加する
  - [x] `cargo_toml_version_is_102_3_0` テスト（`version = \"102.3.0\"` を確認）
  - [x] `changelog_has_v102_3_0` テスト（`"102.3.0"` を確認）
- [x] driver.rs 内の `version = \"102.2.0\"` を `version = \"102.3.0\"` に一括更新する（replace_all: true）
- [x] driver.rs 内の `content.contains("102.2.0")` を `content.contains("102.3.0")` に一括更新する（replace_all: true）
- [x] `grep "102\.2" fav/src/driver.rs` で旧バージョン文字列が残っていないことを確認する（コメント内履歴表記は除く）

---

## T6: `versions/current.md` — v102.3.0 に更新

- [x] 「最終更新」行を `2026-09-08 (v102.3.0)` に更新する
- [x] 「最新安定版」を `v102.3.0 — Lambda ハンドラ自動生成 — 4,331 tests` に更新する
- [x] 「進行中バージョン」を `v102.4.0` に更新する

---

## T7: ロードマップ — ステータス更新 + テスト数修正

- [x] `versions/roadmap/roadmap-v102.1-v103.0.md`: v102.3.0 行を「完了 ✅」に更新する
  - [x] テスト数表記を `4329+2=4331` に修正する（実績ベース）
- [x] `versions/roadmap/roadmap-v100.1-v105.0.md`: v102.3.0 行を「完了 ✅」に更新する
  - [x] テスト数表記を `4329+2=4331` に修正する（実績ベース）

---

## T8: ビルド & テスト

- [x] `cargo build` が成功することを確認する
- [x] `cargo test -- --test-threads=1` で **4,331 tests, 0 failures** を確認する

---

## T9: 最終 CI チェック

- [x] `cargo clippy --locked -- -D warnings` が pass することを確認する（CI と同じフラグ）
- [x] `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- [x] `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する
