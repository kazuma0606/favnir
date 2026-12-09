# v109.0.0 Tasks — Developer Experience 3.0 宣言 ★クリーンアップ

Date: 2026-09-15
Status: COMPLETE

---

## T0: 事前確認

- [x] `fav/Cargo.toml` の version が `108.0.0` であることを確認する
- [x] `cargo test --bin fav -- --test-threads=1` で現在のベース数が 4,474 であることを確認する
- [x] `versions/current.md` の「最新安定版」が v108.9.0 を指していることを確認する
- [x] `fav/tmp/hello.fav` が存在することを確認する

## T1: `fav/Cargo.toml` バージョン更新

- [x] `version = "108.0.0"` を `version = "109.0.0"` に変更する

## T2: `MILESTONE.md` 更新（T4 より前に実施）

- [x] 先頭に v109.0.0 エントリを追加する
  ```
  ## v109.0.0（2026-09-15）— Developer Experience 3.0 宣言
  ```
  宣言文・スプリント成果（LSP v3 / fav doctor v2 / fav repl SAP / Playground / ミニスモーク）を記載する

## T3: `CHANGELOG.md` 更新（T4 より前に実施）

- [x] 先頭に v109.0.0 エントリを追加する（total: 4,478 tests）

## T4: `fav/src/driver.rs` 更新

- [x] `mod v109000_tests` ブロック全体（`#[cfg(test)]` アノテーション行を含む）を `mod v108900_tests` の直前に挿入する（4 テスト）
  - `cargo_toml_version_is_109_0_0`: `include_str!("../Cargo.toml")` で `"version = \"109.0.0\""` を確認
  - `changelog_has_v109_0_0`: `include_str!("../../CHANGELOG.md")` で `"[v109.0.0]"` を確認
  - `milestone_has_developer_experience_3`: `include_str!("../../MILESTONE.md")` で `"Developer Experience 3.0"` を確認
  - `mini_smoke_script_exists`: `Path::new("../infra/e2e-demo/sap-odata/scripts/run-mini-smoke.sh").exists()` を確認
- [x] 既存の `cargo_toml_version_is_XXX` テスト（全件 — `grep -c cargo_toml_version_is src/driver.rs` で件数確認）の `"108.0.0"` を `"109.0.0"` に一括置換する
- [x] `#[cfg(test)]` を 1 つだけ付与する
- [x] `use super::*` は不要（外部シンボル未使用）

## T5: テスト実行

- [x] `cargo test v109000 --bin fav` で 4/4 PASS を確認する
- [x] `site/content/docs/playground/sap-samples.mdx` が存在することを確認する
- [x] `infra/e2e-demo/sap-odata/scripts/run-mini-smoke.sh` を手動実行し終了コード 0 を確認する（Docker が利用可能な場合）
- [x] `cargo clean` を実施する（target/ 削除）
- [x] `cargo test -- --test-threads=1` で 4,478 passed, 0 failures を確認する（クリーンビルド後）

## T6: ドキュメント更新

- [x] `versions/current.md` の「最終更新」を `v109.0.0` に更新する
- [x] `versions/current.md` の「最新安定版」を v109.0.0 — Developer Experience 3.0 宣言 — 4,478 tests に更新する
- [x] `versions/current.md` の「進行中バージョン」を v109.1.0 に更新する
- [x] `versions/current.md` の「次に切る版」を v109.1.0 に更新する
- [x] `versions/current.md` のインストールコマンドを `"109.0.0"` に更新する
- [x] `versions/roadmap/roadmap-v108.1-v109.0.md` の Status を「完了」に更新する
- [x] `versions/roadmap/roadmap-v105.1-v110.0.md` の v109.0.0 行を「完了」に更新する
- [x] `versions/roadmap/roadmap-v105.1-v110.0.md` の v108.8.0 行が「完了」になっていることを確認する（v108.8.0 実装済み）

## T7: CI チェック

- [x] `cargo clippy --locked -- -D warnings` が pass することを確認する（CI と同じフラグ）
- [x] `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- [x] `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する

---

## 完了条件

- `fav/Cargo.toml` の version が `109.0.0` である
- `MILESTONE.md` に `Developer Experience 3.0` の記述が存在する
- `CHANGELOG.md` に `[v109.0.0]` エントリが存在する
- `cargo test v109000 --bin fav` が 4/4 PASS
- `cargo test -- --test-threads=1` で 4,478 passed, 0 failures（`cargo clean` 後）
- `versions/current.md` が v109.0.0 を指していること
- `versions/roadmap/roadmap-v108.1-v109.0.md` の Status が「完了」
- `versions/roadmap/roadmap-v105.1-v110.0.md` の v109.0.0 行が「完了」
- `cargo clippy --locked -- -D warnings` が pass する
- `./target/debug/fav fmt --check self/compiler.fav` が pass する
- `./target/debug/fav fmt --check self/checker.fav` が pass する
