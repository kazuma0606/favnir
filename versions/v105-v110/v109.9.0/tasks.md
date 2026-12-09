# v109.9.0 Tasks — コードフリーズ・最終確認

Date: 2026-09-16
Status: COMPLETE

---

## T0: 事前確認

- [x] `fav/Cargo.toml` の version が `109.0.0` であることを確認する（非宣言バージョンのため Cargo.toml は更新しない）
- [x] `cargo test --bin fav -- --test-threads=1` で現在のベース数が 4,494 であることを確認する
      （4,494 でない場合は v109.8.0 が未完了の可能性があるため先に対処すること）
- [x] `versions/current.md` の「最新安定版」が v109.8.0 を指していることを確認する
- [x] `fav/tmp/hello.fav` が存在することを確認する
- [x] `infra/e2e-demo/sap-odata/scripts/run-full-e2e.sh` が存在することを確認する
- [x] `fav/src/driver.rs` に `mod v109800_tests` が存在することを確認する（v109.8.0 完了の前提）
- [x] v109.1〜v109.9 の全 `mod vXXXXX_tests` ブロックに `#[cfg(test)]` が付与されていることを確認する
- [x] 以下の E2E スクリプトが全て存在することを確認する（コードフリーズ前提条件）
  - [x] `infra/e2e-demo/sap-odata/scripts/run-e2e-pipeline.sh`
  - [x] `infra/e2e-demo/sap-odata/scripts/run-e2e-serve.sh`
  - [x] `infra/e2e-demo/sap-odata/scripts/run-e2e-csrf.sh`
  - [x] `infra/e2e-demo/sap-odata/scripts/run-e2e-pagination.sh`
  - [x] `.github/workflows/e2e.yml`

## T1: `CHANGELOG.md` 更新（T3 より前に実施）

- [x] 先頭に v109.9.0 エントリを追加する（total: 4,496 tests）
  ```markdown
  ## [v109.9.0] — 2026-09-16 — コードフリーズ・最終確認

  ### Changed
  - `infra/e2e-demo/sap-odata/scripts/run-full-e2e.sh` を更新
    （`# Requires: cargo build` コメント・`=== SAP Full E2E ===` ヘッダー・`=== Full E2E PASS ===` フッター追加）

  ### Added
  - `e2e_full_script_path() -> &'static str` を `fav/src/driver.rs` に追加（Full E2E スクリプトパス返却スタブ）
  - `mod v109900_tests` を `driver.rs` に追加（2 tests: e2e_full_script_exists / e2e_full_script_path_correct）

  Total: 4,496 tests
  ```

## T2: `run-full-e2e.sh` 更新

- [x] `infra/e2e-demo/sap-odata/scripts/run-full-e2e.sh` を以下の変更で更新する
  - `# Run from repository root: ...` 行は **既に Line 3 に存在するため追加しない**
  - Line 3（`# Run from repository root:...`）の直後に追加:
    - `# Requires: cargo build (./target/debug/fav must exist before running)`
  - 既存の `# Full E2E verification for SAP Real-World Platform` コメント行はそのまま維持する
  - `ROOT="..."` 定義の直後に追加:
    - `cleanup() { true; }  # Docker は起動しないため no-op`
    - `trap cleanup EXIT`
    - fav 存在チェック（`[ ! -x "./target/debug/fav" ]`）
  - 既存の `echo "=== SAP Real-World Platform — Full E2E Verification ==="` を
    `echo "=== SAP Full E2E ==="` に **置換**する（新規追加ではない）
  - ファイル末尾の `echo "SAP Real-World Platform E2E: ALL PASSED"` の直後に追加:
    - `echo ""`
    - `echo "=== Full E2E PASS ==="`
  - 内部の 8 ステップ（test -f / grep -q / echo）はそのまま維持する

## T3: `fav/src/driver.rs` 更新

- [x] `e2e_full_script_path` 関数と `mod v109900_tests` をセットで `mod v109800_tests` の直前に挿入する
  挿入後の順序:
  ```
  [既存] e2e_workflow_path()
  [新規] e2e_full_script_path()
  [新規] #[cfg(test)] mod v109900_tests
  [既存] #[cfg(test)] mod v109800_tests
  ```
  ```rust
  /// v109.9.0: コードフリーズ最終確認 — Full E2E スクリプトパスを返す（スタブ）
  pub fn e2e_full_script_path() -> &'static str {
      "infra/e2e-demo/sap-odata/scripts/run-full-e2e.sh"
  }
  ```
- [x] `mod v109900_tests` に `e2e_full_script_exists` と `e2e_full_script_path_correct` テストを追加する
- [x] `#[cfg(test)]` を 1 つだけ付与する
- [x] `use super::*` は不要（`super::e2e_full_script_path` を直接呼び出す）
- [x] 挿入後、`mod v109900_tests` が `mod v109800_tests` の直前に位置していることを確認する

## T4: テスト実行

- [x] `cargo test v109900 --bin fav` で 2/2 PASS を確認する
- [x] `cargo test --bin fav -- --test-threads=1` で 4,496 passed, 0 failures を確認する

## T5: ドキュメント更新

- [x] `versions/current.md` の「最終更新」を `v109.9.0` に更新する
- [x] `versions/current.md` の「最新安定版」を v109.9.0 — コードフリーズ・最終確認 — 4,496 tests に更新する
- [x] `versions/current.md` の「進行中バージョン」を v110.0.0 に更新する
- [x] `versions/current.md` の「次に切る版」を v110.0.0 に更新する
- [x] `versions/current.md` のインストールコマンドは `"109.0.0"` のまま維持する（非宣言バージョンのため更新不要）
- [x] `versions/roadmap/roadmap-v109.1-v110.0.md` の v109.9.0 行を「完了」に更新する
- [x] `versions/roadmap/roadmap-v109.1-v110.0.md` の v109.9.0 セクション本文「4,498 tests pass」を「4,496 tests pass」に修正する（ロードマップ表との整合）
- [x] `versions/roadmap/roadmap-v105.1-v110.0.md` の v109.9.0 行を「完了」に更新する

## T6: CI チェック

- [x] `cargo clippy --locked -- -D warnings` が pass することを確認する（CI と同じフラグ）
- [x] `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- [x] `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する

---

## 完了条件

- `infra/e2e-demo/sap-odata/scripts/run-full-e2e.sh` が更新されている
- `e2e_full_script_path()` が `fav/src/driver.rs` に存在する
- `CHANGELOG.md` に `[v109.9.0]` エントリが存在する
- `cargo test v109900 --bin fav` が 2/2 PASS
- `cargo test --bin fav -- --test-threads=1` で 4,496 passed, 0 failures
- `versions/current.md` が v109.9.0 を指していること
- `versions/roadmap/roadmap-v109.1-v110.0.md` の v109.9.0 行が「完了」
- `versions/roadmap/roadmap-v105.1-v110.0.md` の v109.9.0 行が「完了」
- `cargo clippy --locked -- -D warnings` が pass する
- `./target/debug/fav fmt --check self/compiler.fav` が pass する
- `./target/debug/fav fmt --check self/checker.fav` が pass する
