# v109.4.0 Tasks — `fav doctor --sap` E2E

Date: 2026-09-16
Status: COMPLETE

---

## T0: 事前確認

- [x] `fav/Cargo.toml` の version が `109.0.0` であることを確認する（非宣言バージョンのため Cargo.toml は更新しない）
- [x] `cargo test --bin fav -- --test-threads=1` で現在のベース数が 4,484 であることを確認する
- [x] `versions/current.md` の「最新安定版」が v109.3.0 を指していることを確認する
- [x] `fav/tmp/hello.fav` が存在することを確認する
- [x] `infra/e2e-demo/sap-odata/scripts/run-e2e-pipeline.sh` が存在することを確認する
- [x] `infra/e2e-demo/sap-odata/scripts/run-e2e-serve.sh` が存在することを確認する

## T1: `CHANGELOG.md` 更新（T3 より前に実施）

- [x] 先頭に v109.4.0 エントリを追加する（total: 4,486 tests）
  ```markdown
  ## [v109.4.0] — 2026-09-16 — `fav doctor --sap` E2E スクリプト整備

  ### Added
  - `infra/e2e-demo/sap-odata/scripts/run-e2e-doctor.sh` を新規作成（sap-mock 起動 → `fav doctor --sap` 実行 → 出力検証）
  - `e2e_doctor_script_path() -> &'static str` を `fav/src/driver.rs` に追加（doctor E2E スクリプトパス返却スタブ）
  - `mod v109400_tests` を `driver.rs` に追加（2 tests: e2e_doctor_script_exists / e2e_doctor_script_path_correct）

  Total: 4,486 tests
  ```

## T2: `run-e2e-doctor.sh` 新規作成

- [x] `infra/e2e-demo/sap-odata/scripts/run-e2e-doctor.sh` を新規作成し、`chmod +x` で実行権限を付与する
  - `set -euo pipefail`
  - `./target/debug/fav` 存在チェック（`[ ! -x "./target/debug/fav" ]`）
  - `cleanup()` 関数: `docker compose down`（FAV_PID 管理は不要）
  - `trap cleanup EXIT`
  - sap-mock 起動（`docker compose -f "$COMPOSE" up -d sap-mock`）
  - mock 起動待ち（最大 30 秒 / `curl -sf "$MOCK_URL"`）
  - `fav doctor --sap` を実行し出力を変数にキャプチャ（`OUTPUT="$(./target/debug/fav doctor --sap 2>&1)"`）
  - `grep -q "SAP Doctor Check"` で出力検証（実際の出力ヘッダーに合わせる。"checks passed" は出力に存在しない）

## T3: `fav/src/driver.rs` 更新

- [x] `e2e_doctor_script_path` 関数を `e2e_serve_script_path` の直後に追加する
  ```rust
  /// v109.4.0: `fav doctor --sap` E2E — doctor E2E スクリプトパスを返す（スタブ）
  pub fn e2e_doctor_script_path() -> &'static str {
      "infra/e2e-demo/sap-odata/scripts/run-e2e-doctor.sh"
  }
  ```
- [x] `mod v109400_tests` ブロック全体（`#[cfg(test)]` アノテーション行を含む）を `mod v109300_tests` の直前に挿入する
  - `e2e_doctor_script_exists`: `Path::new("../infra/e2e-demo/sap-odata/scripts/run-e2e-doctor.sh").exists()` を検証する
  - `e2e_doctor_script_path_correct`: `assert_eq!(path, "infra/e2e-demo/sap-odata/scripts/run-e2e-doctor.sh")` を使う
- [x] `#[cfg(test)]` を 1 つだけ付与する
- [x] `use super::*` は不要（`super::e2e_doctor_script_path` を直接呼び出す）
- [x] 挿入後、`mod v109400_tests` が `mod v109300_tests` の直前に位置していることを確認する

## T4: テスト実行

- [x] `cargo test v109400 --bin fav` で 2/2 PASS を確認する
- [x] `cargo test --bin fav -- --test-threads=1` で 4,486 passed, 0 failures を確認する

## T5: ドキュメント更新

- [x] `versions/current.md` の「最終更新」を `v109.4.0` に更新する
- [x] `versions/current.md` の「最新安定版」を v109.4.0 — `fav doctor --sap` E2E — 4,486 tests に更新する
- [x] `versions/current.md` の「進行中バージョン」を v109.5.0 に更新する
- [x] `versions/current.md` の「次に切る版」を v109.5.0 に更新する
- [x] `versions/current.md` のインストールコマンドは `"109.0.0"` のまま維持する（非宣言バージョンのため更新不要）
- [x] `versions/roadmap/roadmap-v109.1-v110.0.md` の v109.4.0 行を「完了」に更新する
- [x] `versions/roadmap/roadmap-v105.1-v110.0.md` の v109.4.0 行を「完了」に更新する

## T6: CI チェック

- [x] `cargo clippy --locked -- -D warnings` が pass することを確認する（CI と同じフラグ）
- [x] `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- [x] `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する

---

## 完了条件

- `infra/e2e-demo/sap-odata/scripts/run-e2e-doctor.sh` が存在する
- `e2e_doctor_script_path()` が `fav/src/driver.rs` に存在する
- `CHANGELOG.md` に `[v109.4.0]` エントリが存在する
- `cargo test v109400 --bin fav` が 2/2 PASS
- `cargo test --bin fav -- --test-threads=1` で 4,486 passed, 0 failures
- `versions/current.md` が v109.4.0 を指していること
- `versions/roadmap/roadmap-v109.1-v110.0.md` の v109.4.0 行が「完了」
- `versions/roadmap/roadmap-v105.1-v110.0.md` の v109.4.0 行が「完了」
- `cargo clippy --locked -- -D warnings` が pass する
- `./target/debug/fav fmt --check self/compiler.fav` が pass する
- `./target/debug/fav fmt --check self/checker.fav` が pass する

## コードレビュー指摘と対応

| 指摘（code-reviewer） | 対応 |
|---|---|
| [LOW] spec.md Goals の「"checks passed" が含まれることを検証」が古い記述のまま | spec.md Goals を `"SAP Doctor Check"` ヘッダー検証に修正 |
