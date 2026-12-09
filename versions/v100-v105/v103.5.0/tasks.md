# Tasks: v103.5.0 — データ製品バージョン管理（`fav catalog diff`）

Status: COMPLETE

---

## T0: 着手前確認

- [x] `fav/Cargo.toml` の version が `103.4.0` であることを確認する
- [x] 現在のテスト数が 4,356 であることを確認する（v103.4.0 完了ベースライン）
- [x] `fav/src/driver.rs` に `mod v103400_tests` が存在することを確認する
- [x] `fav/src/main.rs` の `Some("catalog")` アームに `"list"` ケースが存在することを確認する（`diff` を統合するため）

---

## T1: `fav/Cargo.toml` — バージョン更新

- [x] `version = "103.4.0"` → `version = "103.5.0"` に変更する

---

## T2: `CHANGELOG.md` — v103.5.0 エントリ追加（T7 より先に実施）

> **注意**: `changelog_has_v103_5_0` テスト（T7 で追加）がビルド時に通るよう、CHANGELOG 更新を先に実施する。

- [x] 最上部に `## [v103.5.0]` ヘッダーでエントリを追加する
  - [x] `DataProductDecl` への `version` フィールド追加を記載する
  - [x] `parse_data_product_decl` での `version:` 解析追加を記載する
  - [x] `type_expr_to_str` ヘルパー + `cmd_catalog_diff` 関数追加を記載する
  - [x] `catalog diff` サブコマンド dispatch 追加を記載する
  - [x] `mod v103500_tests`（2 tests）の追加を記載する

---

## T3: `fav/src/ast.rs` — `DataProductDecl.version` フィールド追加

- [x] `DataProductDecl` 構造体の `owner` の直後に `pub version: Option<String>` を追加する
- [x] `grep -rn "DataProductDecl {" fav/src/` で全初期化箇所を確認し、`version: None` を追加する
- [x] `fmt.rs` / `checker.rs` の `Item::DataProduct` ハンドラが `version` フィールドに触れないことを確認する（スタブ形式のため通常 No-op）

---

## T4: `fav/src/frontend/parser.rs` — `version:` キー解析

- [x] `parse_data_product_decl` の `while` ループ内の `"owner"` 処理の直後に `"version"` ケースを追加する
  - [x] `"version" => decl.version = Some(self.expect_str()?)` を追加する
- [x] `DataProductDecl { ... }` の初期化に `version: None` を追加する（コンパイルエラー対応）

---

## T5: `fav/src/driver.rs` — `type_expr_to_str` ヘルパー + `cmd_catalog_diff` 実装

- [x] `cmd_catalog_list` の直後に `type_expr_to_str` ヘルパーを追加する
  - [x] `TypeExpr::Named` / `TypeExpr::Option` / `TypeExpr::List` を文字列変換する
  - [x] その他のバリアントは `format!("{ty:?}")` でフォールバックする
- [x] `type_expr_to_str` の直後に `cmd_catalog_diff(product: &str, from_file: &str, to_file: &str)` を追加する
  - [x] 両ファイルの lex/parse を実施する
  - [x] 各ファイルから data_product を名前で検索する（見つからなければ exit(1)）
  - [x] `schema:` フィールドを取得する（なければ exit(1)）
  - [x] TypeDef を検索して `TypeBody::Record` のフィールドを `HashMap<String, String>` に変換する
    - [x] `Record` 以外（Alias/Sum/Wrapper）は `"not a record type"` エラーを出して exit(1)
  - [x] ADDED（compatible）/ REMOVED（BREAKING）/ CHANGED を計算する
    - [x] CHANGED で `from_type + "?"` == `to_type`（T → T? の optional 化）は **compatible** として扱う
    - [x] CHANGED でそれ以外の型変更は **BREAKING** として扱う
  - [x] BREAKING_CHANGE があれば exit(1)、`BACKWARD_COMPATIBLE` なら exit(0)

---

## T6: `fav/src/main.rs` — `catalog diff` dispatch 追加

- [x] 既存の `Some("catalog")` アームの `"list"` ケースの直後に `"diff"` ケースを追加する
  - [x] `--product` / `--from` / `--to` フラグを `args.windows(2)` で解析する
  - [x] いずれか欠落の場合は usage を出力して exit(1)
  - [x] `driver::cmd_catalog_diff(product, from_file, to_file)` を呼ぶ

---

## T7: `fav/src/driver.rs` — テストモジュール追加 + バージョン文字列更新

- [x] `mod v103400_tests` の直前に `mod v103500_tests` を追加する
  - [x] `cargo_toml_version_is_103_5_0` テスト（`version = "103.5.0"` を確認）
  - [x] `changelog_has_v103_5_0` テスト（`"103.5.0"` を確認）
- [x] driver.rs 内の `103.4.0` を `103.5.0` に一括更新する（`replace_all: true`）
- [x] `v103400_tests::changelog_has_v103_4_0` の `103.4.0` チェック行を復元する
- [x] `v103400_tests::cargo_toml_version_is_103_4_0` のエラーメッセージを `"Cargo.toml must be 103.4.0"` に修正する

---

## T8: ロードマップ — ステータス更新

- [x] `versions/roadmap/roadmap-v100.1-v105.0.md`: v103.5.0 行を「完了 ✅」に更新する
- [x] `versions/roadmap/roadmap-v103.1-v104.0.md`: v103.5.0 を「完了 ✅」に更新する
- [x] `versions/roadmap/roadmap-v103.1-v104.0.md`: v103.5.0 のコマンド例を `--from <old.fav> --to <new.fav>`（ファイルパス形式）に更新する

---

## T9: `versions/current.md` — v103.5.0 に更新

- [x] 「最終更新」行を `2026-09-09 (v103.5.0)` に更新する
- [x] 「最新安定版」を `v103.5.0 — fav catalog diff — 4,358 tests` に更新する
- [x] 「進行中バージョン」を `v103.6.0` に更新する

---

## T10: ビルド & テスト

- [x] `cargo build` が成功することを確認する
- [x] `cargo test -- --test-threads=1` で **4,358 tests, 0 failures** を確認する

---

## T11: 最終 CI チェック

- [x] `cargo clippy --locked -- -D warnings` が pass することを確認する（CI と同じフラグ）
- [x] `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- [x] `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する
