# v110.0.0 Tasks — SAP Platform 2.0 宣言

Date: 2026-09-16
Status: COMPLETE

---

## T0: 事前確認

- [x] `fav/Cargo.toml` の version が `109.0.0` であることを確認する
- [x] `cargo test --bin fav -- --test-threads=1` で現在のベース数が 4,496 であることを確認する
      （4,496 でない場合は v109.9.0 が未完了の可能性があるため先に対処すること）
- [x] `versions/current.md` の「最新安定版」が v109.9.0 を指していることを確認する
- [x] `fav/tmp/hello.fav` が存在することを確認する
- [x] `fav/src/driver.rs` に `mod v109900_tests` が存在することを確認する（v109.9.0 完了の前提）

## T1: `CHANGELOG.md` 更新（T4 より前に実施）

- [x] 先頭に v110.0.0 エントリを追加する（total: 4,500 tests）
  ```markdown
  ## [v110.0.0] — 2026-09-16 — SAP Platform 2.0 宣言

  ### Declaration
  - SAP Platform Expansion Era（v105.0.0〜v110.0.0）完成宣言
  - `fav/Cargo.toml` version: `109.0.0` → `110.0.0`

  ### Added
  - `MILESTONE.md` に v110.0.0「SAP Platform 2.0 宣言」エントリを追加
  - `mod v110000_tests` を `driver.rs` に追加（4 tests: cargo_toml_version_is_110_0_0 / changelog_has_v110_0_0 / milestone_has_sap_platform_2 / e2e_workflow_exists）

  Total: 4,500 tests
  ```

## T2: `MILESTONE.md` 更新（T4 より前に実施）

- [x] 既存の最新エントリの前に v110.0.0 エントリを追加する
  ```markdown
  ## v110.0.0 — SAP Platform 2.0 宣言（2026-09-16）

  > 「Favnir SAP Platform が、検証済みのプラットフォームになった。
  >
  >  Docker Compose が SAP mock を起動し、
  >  `fav run` が OData エンドポイントに接続し、
  >  `fav serve` が REST API を公開し、
  >  `fav doctor --sap` が 9/9 チェックをパスし、
  >  `run-showcase.sh` が実際に全層を走り抜ける。
  >
  >  そして GitHub Actions が、PR のたびにそれを証明する。
  >
  >  設計だけでなく、動作が保証される——
  >  これが、SAP Platform 2.0 である。」

  - SAP Platform Expansion Era（v105.0.0〜v110.0.0）完成
  - tests: 4,500
  ```

## T3: `fav/Cargo.toml` 更新

- [x] `version = "109.0.0"` を `version = "110.0.0"` に変更する

## T4: `fav/src/driver.rs` 更新

- [x] `cargo_toml_version_is_XXX` テスト全件の `"109.0.0"` を `"110.0.0"` に一括更新する
  - `"version = \"109.0.0\""` → `"version = \"110.0.0\""` を `replace_all: true` で置換する
  - `"Cargo.toml must be 109.0.0"` → `"Cargo.toml must be 110.0.0"` を `replace_all: true` で置換する
- [x] `mod v110000_tests` ブロック全体（`#[cfg(test)]` アノテーション行を含む）を `mod v109900_tests` の直前に挿入する
  挿入後の順序:
  ```
  [新規] #[cfg(test)] mod v110000_tests
  [既存] #[cfg(test)] mod v109900_tests
  [既存] #[cfg(test)] mod v109800_tests
  ```
  ```rust
  #[cfg(test)]
  mod v110000_tests {
      use std::path::Path;

      #[test]
      fn cargo_toml_version_is_110_0_0() {
          let src = include_str!("../Cargo.toml");
          assert!(src.contains("version = \"110.0.0\""), "Cargo.toml must be 110.0.0");
      }

      #[test]
      fn changelog_has_v110_0_0() {
          let src = include_str!("../../CHANGELOG.md");
          assert!(src.contains("[v110.0.0]"), "CHANGELOG.md must have [v110.0.0]");
      }

      #[test]
      fn milestone_has_sap_platform_2() {
          let src = include_str!("../../MILESTONE.md");
          assert!(src.contains("SAP Platform 2.0"), "MILESTONE.md must have SAP Platform 2.0");
      }

      #[test]
      fn e2e_workflow_exists() {
          assert!(
              Path::new("../.github/workflows/e2e.yml").exists(),
              "e2e.yml が存在しない"
          );
      }
  }
  ```
- [x] `#[cfg(test)]` を 1 つだけ `mod v110000_tests` に付与する
- [x] `mod v110000_tests` が `mod v109900_tests` の直前に位置していることを確認する

## T5: テスト実行（cargo clean 前）

- [x] `cargo test v110000 --bin fav` で 4/4 PASS を確認する
- [x] `cargo test --bin fav -- --test-threads=1` で 4,500 passed, 0 failures を確認する

## T6: `cargo clean` + 再ビルド + クリーンテスト

- [x] `cargo clean` を実施する（target/ 削除）
- [x] `fav/tmp/hello.fav` が存在することを確認する（cargo clean 後）
  - 消えていた場合は `fn add(a: Int, b: Int) -> Int { a + b }` + `fn main() -> Bool { add(1, 2) == 3 }` で復元する
- [x] `cargo build` で `./target/debug/fav` を再生成する
- [x] `cargo test --bin fav -- --test-threads=1` でクリーンビルド後も 4,500 passed, 0 failures を確認する

## T7: ドキュメント更新

- [x] `versions/current.md` の「最終更新」を `v110.0.0` に更新する
- [x] `versions/current.md` の「最新安定版」を v110.0.0 — SAP Platform 2.0 宣言 — 4,500 tests に更新する
- [x] `versions/current.md` の「進行中バージョン」を v111.0.0 に更新する（または次スプリント開始時に設定）
- [x] `versions/current.md` の「次に切る版」を v111.0.0 に更新する
- [x] `versions/current.md` のインストールコマンドを `"110.0.0"` に更新する（宣言バージョンのため更新必要）
- [x] `versions/roadmap/roadmap-v109.1-v110.0.md` の v110.0.0 完了条件中の `4,502` を `4,500` に修正する（ロードマップ表との整合）
- [x] `versions/roadmap/roadmap-v109.1-v110.0.md` の Status を「完了」に更新する
- [x] `versions/roadmap/roadmap-v105.1-v110.0.md` の v110.0.0 行を「完了」に更新する
- [x] `versions/roadmap/roadmap-v105.1-v110.0.md` 内の `4,502` を `4,500` に修正する（ロードマップ表との整合）
- [x] `versions/roadmap/roadmap-v105.1-v110.0.md` の Status（ファイル先頭）を「完了」に更新する

## T8: CI チェック

- [x] `cargo clippy --locked -- -D warnings` が pass することを確認する（CI と同じフラグ）
- [x] `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- [x] `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する

---

## 完了条件

- `fav/Cargo.toml` の version が `110.0.0` である
- `CHANGELOG.md` に `[v110.0.0]` エントリが存在する
- `MILESTONE.md` に `SAP Platform 2.0` が存在する
- `cargo test v110000 --bin fav` が 4/4 PASS
- `cargo test --bin fav -- --test-threads=1` で 4,500 passed, 0 failures（クリーンビルド後）
- `versions/current.md` が v110.0.0 を指していること
- `versions/roadmap/roadmap-v109.1-v110.0.md` の Status が「完了」
- `versions/roadmap/roadmap-v105.1-v110.0.md` の v110.0.0 行および Status が「完了」
- `cargo clippy --locked -- -D warnings` が pass する
- `./target/debug/fav fmt --check self/compiler.fav` が pass する
- `./target/debug/fav fmt --check self/checker.fav` が pass する
