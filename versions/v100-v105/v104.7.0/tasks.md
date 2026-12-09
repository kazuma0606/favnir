# v104.7.0 Tasks — 総合ドキュメント整備

Date: 2026-09-10
Status: COMPLETE

---

## T0: 事前確認

- [x] `fav/Cargo.toml` の version が `104.0.0` であることを確認する
- [x] `fav/src/driver.rs` に `mod v104600_tests` が存在することを確認する
- [x] `cargo test -- --test-threads=1` で現在のベース数が 4382 であることを確認する
- [x] `versions/current.md` が v104.6.0 を指していることを確認する
- [x] `fav/tmp/hello.fav` が存在することを確認する

## T1: MDX ガイド作成

- [x] `site/content/docs/guides/sap-real-world-platform.mdx` を新規作成する
- [x] フロントマター（title / description）を含む
- [x] 「はじめに」セクションを含む（`fav doctor --sap` による確認）
- [x] 「E2E セットアップ」セクションを含む（Docker + fav run + fav serve）
- [x] 「HTTP クライアント設定」セクションを含む（CSRF / OAuth2 / ページネーション）
- [x] 「REST API 公開」セクションを含む（api キーワード / fav serve / Lambda）
- [x] 「Data Product 管理」セクションを含む（data_product / catalog / mesh validate）
- [x] 「トラブルシューティング」セクションを含む（`fav doctor --sap` / `fav sap ping` / E0430〜E0439）
- [x] Favnir コードサンプルは `bind` を使う（`let` は使わない）

## T2: CHANGELOG 更新

- [x] `CHANGELOG.md` の先頭に v104.7.0 エントリを追加する

## T3: driver.rs に v104700_tests 追加

- [x] `#[cfg(test)]` を 1 つだけ付与する（二重記述しないこと）
- [x] `v104600_tests` の `#[cfg(test)]` 行の直前に挿入する
- [x] `use super::*;` は不要（`include_str!` のみ使用）
- [x] `sap_real_world_guide_exists`: `include_str!("../../site/content/docs/guides/sap-real-world-platform.mdx")` がコンパイル成功する
- [x] `sap_real_world_guide_has_troubleshooting`: ガイドが `"fav doctor --sap"` を含む

## T4: テスト実行・確認

- [x] `cargo test v104700` で 2/2 PASS を確認する
- [x] `cargo test -- --test-threads=1` で 4384 passed, 0 failures を確認する

## T5: versions/current.md 更新

- [x] 最新安定版を v104.7.0 に更新する

## T6: 最終 CI チェック

- [x] `cargo clippy --locked -- -D warnings` が pass することを確認する（CI と同じフラグ）
- [x] `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- [x] `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する

---

## コードレビュー指摘と対応

### [LOW] MDX の Favnir コードブロックに言語識別子がない
- **指摘**: 7 箇所の Favnir コードブロックが裸の ```` ``` ```` で開始されており、Syntax Highlight が無効
- **対応**: 他の SAP ガイド（`sap-http-client.mdx`）に合わせ、7 箇所の開始フェンスに `favnir` を追加

---

## 完了条件

- `cargo test v104700` が 2/2 PASS
- `cargo test -- --test-threads=1` で 4384 passed, 0 failures
- `CHANGELOG.md` に v104.7.0 エントリが存在する
- `versions/current.md` が v104.7.0 を指している
