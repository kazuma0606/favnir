# v106.2.0 Tasks — スキーマ進化（`migrate` ブロック）

Date: 2026-09-13
Status: COMPLETE

---

## T0: 事前確認

- [x] `fav/Cargo.toml` の version が `106.0.0` であることを確認する（v106.x スプリント中は v107.0.0 宣言まで更新しないため `106.0.0` のままが正しい）
- [x] `cargo test -- --test-threads=1` で現在のベース数が 4,416 であることを確認する
- [x] `versions/current.md` が v106.1.0 を指していることを確認する
- [x] `fav/tmp/hello.fav` が存在することを確認する

## T1: `runes/sap-odata/migrate.fav` 新規作成

- [x] ファイルヘッダーコメント（`-- SAP OData スキーマ進化 Rune（v106.2.0）`）を含める
- [x] `public fn migrate_plan(entity: String, from_version: String, to_version: String) -> String` を実装する
  - [x] スタブ NOTE コメントを付与する
  - [x] 戻り値: `"migrate " ++ entity ++ " from " ++ from_version ++ " to " ++ to_version`
- [x] `public fn migrate_execute(entity: String, plan: String) -> Result<String, String>` を実装する
  - [x] スタブ NOTE コメントを付与する
  - [x] 戻り値: `Result.ok("executed: " ++ entity ++ " | " ++ plan)`

## T2: `CHANGELOG.md` 更新（T3 より前に実施）

- [x] `CHANGELOG.md` の先頭に v106.2.0 エントリを追加する
- [x] Added: `runes/sap-odata/migrate.fav`（`migrate_plan` / `migrate_execute`）を含む
- [x] Added: `mod v106200_tests`（2 tests）を含む

## T3: `fav/src/driver.rs` 更新

- [x] `mod v106200_tests` を `mod v106100_tests` の `#[cfg(test)]` 行の直前に挿入する
- [x] `#[cfg(test)]` を 1 つだけ付与する
- [x] `migrate_fav_has_migrate_plan`: `migrate.fav` に `"public fn migrate_plan"` が含まれる
- [x] `migrate_fav_has_migrate_execute`: `migrate.fav` に `"public fn migrate_execute"` が含まれる
- [x] `use super::*` は不要（`include_str!` のみ使用）

## T4: テスト実行・確認

- [x] `cargo test v106200` で 2/2 PASS を確認する
- [x] `cargo test -- --test-threads=1` で 4,418 passed, 0 failures を確認する

## T5: CI チェック

- [x] `cargo clippy --locked -- -D warnings` が pass することを確認する（CI と同じフラグ）
- [x] `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- [x] `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する

---

## コードレビュー指摘と対応

- code-reviewer [HIGH]: `versions/current.md` の最終更新日・最新安定版・進行中バージョンが v106.1.0 のまま → v106.2.0 / 4,418 tests に更新
- code-reviewer [HIGH]: `roadmap-v106.1-v107.0.md` の v106.2.0 行が「未着手」のまま → 「完了」に更新
- code-reviewer [HIGH]: `roadmap-v105.1-v110.0.md` の v106.2.0 行が「未着手」のまま → 「完了」に更新

---

## 完了条件

- `cargo test v106200` が 2/2 PASS
- `cargo test -- --test-threads=1` で 4,418 passed, 0 failures
- `runes/sap-odata/migrate.fav` に `public fn migrate_plan` が存在する
- `runes/sap-odata/migrate.fav` に `public fn migrate_execute` が存在する
- `CHANGELOG.md` に v106.2.0 エントリが存在する
- `cargo clippy --locked -- -D warnings` が pass する
- `./target/debug/fav fmt --check self/compiler.fav` が pass する
- `./target/debug/fav fmt --check self/checker.fav` が pass する
