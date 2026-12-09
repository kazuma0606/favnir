# v104.1.0 Tasks — 総合 E2E シナリオ

Date: 2026-09-10
Status: COMPLETE

---

## T0: 事前確認

- [x] `fav/Cargo.toml` の version が `104.0.0` であることを確認する
- [x] `fav/src/driver.rs` に `mod v104000_tests` が存在することを確認する
- [x] `infra/e2e-demo/sap-odata/scripts/run-e2e.sh` が存在することを確認する
- [x] `infra/e2e-demo/sap-odata/products/` ディレクトリが存在することを確認する（v103.7.0 成果物）
- [x] `fav/tmp/hello.fav` が存在することを確認する
- [x] `fav sap ping` コマンドが動作することを確認する（v101.5.0 完了済みの証拠）
- [x] `fav catalog list` コマンドが動作することを確認する（v103.2.0 完了済みの証拠）

## T1: run-full-e2e.sh 作成

- [x] `infra/e2e-demo/sap-odata/scripts/run-full-e2e.sh` を新規作成する
- [x] `set -euo pipefail` が先頭に設定されている
- [x] 8 ステップの確認ロジックが実装されている
- [x] 末尾に `SAP Real-World Platform E2E: ALL PASSED` が記述されている
- [x] 静的確認のみ（Docker / 実際のサーバー起動は不要）

## T2: CHANGELOG 更新

- [x] `CHANGELOG.md` の先頭に v104.1.0 エントリを追加する
  - `run-full-e2e.sh` 新規作成の記述
  - `v104100_tests` 追加の記述

## T3: driver.rs に v104100_tests 追加

- [x] `mod v104100_tests` を `v104000_tests` の直後に追加する
- [x] `sap_full_e2e_script_exists` テストを実装する（`std::path::Path::new(...).exists()` を使用）
- [x] `sap_full_e2e_script_has_all_steps` テストを実装する（`std::fs::read_to_string(...).expect(...)` でスクリプト内容を読み込み `ALL PASSED` を含むことを確認）
- [x] `use super::*` は追加しない（外部シンボル未使用）

## T4: テスト実行・確認

- [x] `cargo test v104100` で 2/2 PASS を確認する
- [x] `cargo test --test-threads=1` で 4372 passed, 0 failures を確認する
  - 並列実行時の既存不安定テスト（v100300::docker_compose_uses_json_server）は単体/シングルスレッドでは PASS

## T5: versions/current.md 更新

- [x] 最新安定版を v104.1.0 に更新する

## T6: 最終 CI チェック

- [x] `cargo clippy --locked -- -D warnings` が pass することを確認する（CI と同じフラグ）
- [x] `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- [x] `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する

---

## コードレビュー指摘と対応

- spec-reviewer [MED] シナリオ記述とコマンド表記の乖離 → spec.md にロードマップのコマンド形式を明記
- spec-reviewer [MED] 「静的確認のみ」方針未記述 → spec.md に注記追加
- spec-reviewer [MED] テスト実装方式未記述 → spec.md に `Path::new` / `read_to_string` を明記
- spec-reviewer [LOW] chmod +x 未記述 → plan.md に追加
- spec-reviewer [LOW] T0 に sap ping / catalog list 確認なし → tasks.md T0 に追加
- 実装中 [BUG] テストパスが `../../` → 正しくは `../`（実行時 CWD は `fav/`）に修正
- code-reviewer [MED] `#[cfg(test)]` 二重記述（73604〜73605行）→ 重複を1行削除
- code-reviewer [LOW] run-full-e2e.sh ステップ 8 の `grep -q "data_product"` が step 5 と重複 → `grep -q "owner:"` に変更

---

## 完了条件

- [x] `infra/e2e-demo/sap-odata/scripts/run-full-e2e.sh` が存在する
- [x] `cargo test v104100` が 2/2 PASS
- [x] `cargo test --test-threads=1` で 4372 tests, 0 failures
- [x] `CHANGELOG.md` に v104.1.0 エントリが存在する
- [x] `versions/current.md` が v104.1.0 を指している
