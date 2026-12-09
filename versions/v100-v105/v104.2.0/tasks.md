# v104.2.0 Tasks — パフォーマンス計測

Date: 2026-09-10
Status: COMPLETE

---

## T0: 事前確認

- [x] `fav/Cargo.toml` の version が `104.0.0`（v104.1.0 では Cargo.toml バージョンを更新しないため）であることを確認する
- [x] `fav/src/driver.rs` に `mod v104100_tests` が存在することを確認する
- [x] `versions/v100-v105/v104.2.0/` ディレクトリが存在することを確認する
- [x] `fav/tmp/hello.fav` が存在することを確認する

## T1: benchmark_results.md 作成

- [x] `versions/v100-v105/v104.2.0/benchmark_results.md` を新規作成する
- [x] 計測日・環境情報を記載する
- [x] BP 1,000件取得（SLA: 500ms）の結果を記載する
- [x] BP 10,000件取得・ページネーション（SLA: 5s）の結果を記載する
- [x] SalesOrder 5,000件取得（SLA: 5s）の結果を記載する
- [x] POST BusinessPartner・CSRF付き（SLA: 1s）の結果を記載する
- [x] fav serve スループット（p50/p95/p99）を記載する
- [x] Lambda コールドスタート（SnapStart 適用前後）を記載する
- [x] `SLA` という文字列が含まれる（テスト 2 の前提条件）

## T2: CHANGELOG 更新

- [x] `CHANGELOG.md` の先頭に v104.2.0 エントリを追加する
  - `benchmark_results.md` 新規作成の記述
  - `v104200_tests` 追加の記述

## T3: driver.rs に v104200_tests 追加

- [x] `#[cfg(test)]` を 1 つだけ付与する（二重記述しないこと）
- [x] `mod v104200_tests` を `v104100_tests` の `#[cfg(test)]` 行の直前に挿入する
- [x] `sap_benchmark_results_exists` テストを実装する（`Path::new("../versions/v100-v105/v104.2.0/benchmark_results.md").exists()`、CWD = `fav/`）
- [x] `sap_benchmark_results_has_sla` テストを実装する（`read_to_string("../versions/v100-v105/v104.2.0/benchmark_results.md")` で読み込み `.contains("SLA")` を assert）
- [x] `use super::*` は追加しない

## T4: テスト実行・確認

- [x] `cargo test v104200` で 2/2 PASS を確認する
- [x] `cargo test -- --test-threads=1` で 4374 passed, 0 failures を確認する

## T5: versions/current.md 更新

- [x] 最新安定版を v104.2.0 に更新する

## T6: 最終 CI チェック

- [x] `cargo clippy --locked -- -D warnings` が pass することを確認する（CI と同じフラグ）
- [x] `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- [x] `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する

---

## コードレビュー指摘と対応

- spec-reviewer [MED] runtime パスの `../../` 誤り → `../versions/...` に修正（実績: `read_to_string("../versions/current.md")` を根拠明示）
- spec-reviewer [MED] plan.md の挿入位置が曖昧 → `#[cfg(test)]` 行の直前に全ブロック挿入と明記
- spec-reviewer [MED] T0 の Cargo.toml バージョン確認値 → `104.0.0` のまま（v104.1.0 では Cargo.toml を更新しないため）と明記

---

## 完了条件

- [x] `versions/v100-v105/v104.2.0/benchmark_results.md` が存在し `SLA` を含む
- [x] `cargo test v104200` が 2/2 PASS
- [x] `cargo test -- --test-threads=1` で 4374 passed, 0 failures
- [x] `CHANGELOG.md` に v104.2.0 エントリが存在する
- [x] `versions/current.md` が v104.2.0 を指している
