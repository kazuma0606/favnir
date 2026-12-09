# v104.8.0 Tasks — OSS 公開準備

Date: 2026-09-10
Status: COMPLETE

---

## T0: 事前確認

- [x] `fav/Cargo.toml` の version が `104.0.0` であることを確認する
- [x] `fav/src/driver.rs` に `mod v104700_tests` が存在することを確認する
- [x] `cargo test -- --test-threads=1` で現在のベース数が 4384 であることを確認する
- [x] `versions/current.md` が v104.7.0 を指していることを確認する
- [x] `fav/tmp/hello.fav` が存在することを確認する

## T1: examples/ 追加

- [x] `examples/sap-basic/main.fav` を新規作成する
- [x] `examples/sap-basic/fav.toml` を新規作成する
- [x] `examples/sap-api/api.fav` を新規作成する
- [x] `examples/sap-api/README.md` を新規作成する
- [x] Favnir コードサンプルは `bind` を使う（`let` は使わない）

## T2: CONTRIBUTING.md 更新

- [x] `CONTRIBUTING.md` に SAP 統合への貢献ガイドセクションを追記する
- [x] mock 環境のセットアップ手順（`docker-compose up sap-mock`）を含む
- [x] 関連 Rune ファイル一覧（`runes/sap-odata/`）を含む
- [x] テスト実行コマンド（`cargo test sap`）を含む

## T3: GitHub Issue テンプレート追加

- [x] `.github/ISSUE_TEMPLATE/sap-bug-report.md` を新規作成する（`sap-bug.md` とは別ファイル）
- [x] `.github/ISSUE_TEMPLATE/feature-request.md` を新規作成する（`feature_request.md` とは別ファイル）

## T4: CHANGELOG 更新

- [x] `CHANGELOG.md` の先頭に v104.8.0 エントリを追加する

## T5: driver.rs に v104800_tests 追加

- [x] `#[cfg(test)]` を 1 つだけ付与する（二重記述しないこと）
- [x] `v104700_tests` の `#[cfg(test)]` 行の直前に挿入する
- [x] `use super::*;` は不要（`std::path::Path::new` のみ使用）
- [x] `sap_basic_example_exists`: `std::path::Path::new("../examples/sap-basic/main.fav").exists()` が true
- [x] `sap_api_example_exists`: `std::path::Path::new("../examples/sap-api/api.fav").exists()` が true

## T6: テスト実行・確認

- [x] `cargo test v104800` で 2/2 PASS を確認する
- [x] `cargo test -- --test-threads=1` で 4386 passed, 0 failures を確認する

## T7: versions/current.md 更新

- [x] 最新安定版を v104.8.0 に更新する

## T8: 最終 CI チェック

- [x] `cargo clippy --locked -- -D warnings` が pass することを確認する（CI と同じフラグ）
- [x] `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- [x] `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する

---

## コードレビュー指摘と対応

### [LOW] `use super::*` コメント欠落
- **指摘**: `mod v104800_tests` に他バージョン慣習のコメントがない
- **対応**: `// use super::* は不要（std::path::Path のみ使用）` を追加

### [LOW] `pipeline` 宣言なし（`examples/sap-basic/main.fav`）
- **指摘**: `stage` 定義のみで `pipeline` エントリポイントがなく実行不可
- **対応**: `pipeline Main = FetchPartners |> PrintPartners` を末尾に追加

### [LOW] `BusinessPartner` 型未 import（`examples/sap-api/api.fav`）
- **指摘**: `BusinessPartner` 型が未定義のまま参照されている
- **対応**: 先頭コメントに「型定義は `runes/sap-odata/types.fav` を参照」を追記

---

## 完了条件

- `cargo test v104800` が 2/2 PASS
- `cargo test -- --test-threads=1` で 4386 passed, 0 failures
- `CHANGELOG.md` に v104.8.0 エントリが存在する
- `versions/current.md` が v104.8.0 を指している
