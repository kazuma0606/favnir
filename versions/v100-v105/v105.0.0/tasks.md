# v105.0.0 Tasks — SAP Real-World Platform 1.0 宣言

Date: 2026-09-11
Status: COMPLETE

---

## T0: 事前確認

- [x] `fav/Cargo.toml` の version が `104.0.0` であることを確認する
- [x] `fav/src/driver.rs` に `mod v104900_tests` が存在することを確認する
- [x] `cargo test -- --test-threads=1` で現在のベース数が 4388 であることを確認する
- [x] `versions/current.md` が v104.9.0 を指していることを確認する
- [x] `fav/tmp/hello.fav` が存在することを確認する

## T1: Cargo.toml バージョン更新

- [x] `fav/Cargo.toml` の `version = "104.0.0"` を `version = "105.0.0"` に変更する

## T2: MILESTONE.md 更新

- [x] `MILESTONE.md` の先頭に v105.0.0 エントリを追加する
- [x] 宣言文全文（「Favnir SAP Platform が、実際に動くプラットフォームになった...」）を含む
- [x] テスト数（4,392 tests, 0 failures）を含む
- [x] 達成内容（v104.1.0〜v104.9.0 の成果一覧）を含む

## T3: CHANGELOG 更新

- [x] `CHANGELOG.md` の先頭に v105.0.0 エントリを追加する

## T4: driver.rs に v105000_tests 追加

- [x] `#[cfg(test)]` を 1 つだけ付与する（二重記述しないこと）
- [x] `v104900_tests` の `#[cfg(test)]` 行の直前に挿入する
- [x] `cargo_toml_version_is_105_0_0`: `include_str!("../Cargo.toml")` に `"version = \"105.0.0\""` が含まれる
- [x] `changelog_has_v105_0_0`: `include_str!("../../CHANGELOG.md")` に `"[v105.0.0]"` が含まれる
- [x] `milestone_has_sap_real_world_platform`: `include_str!("../../MILESTONE.md")` に `"SAP Real-World Platform 1.0 宣言"` が含まれる
- [x] `sap_showcase_script_exists`: `include_str!("../../infra/e2e-demo/favnir4-showcase/scripts/run-showcase.sh")` がコンパイル成功する
- [x] 旧バージョンの `cargo_toml_version_is_XXX` テスト（69 件）が `"104.0.0"` → `"105.0.0"` に更新されていること（`replace_all`で一括更新）
- [x] `content.contains("104.0.0")` パターン（5 件）も `"105.0.0"` に更新されていること

## T5: テスト実行・確認

- [x] `cargo test v105000` で 4/4 PASS を確認する
- [x] `cargo test -- --test-threads=1` で 4392 passed, 0 failures を確認する

## T6: versions/current.md 更新

- [x] 最新安定版を v105.0.0 に更新する
- [x] 「進行中バージョン」欄を v106.0.0（次スプリント未定）に更新する

## T7: ロードマップ Status 更新

- [x] `roadmap-v100.1-v105.0.md` のファイル冒頭 Status を「完了」に更新する
- [x] `roadmap-v100.1-v105.0.md` の v105.0.0 行を「完了」に更新する
- [x] `roadmap-v104.1-v105.0.md` のファイル冒頭 Status を「完了」に更新する
- [x] `roadmap-v104.1-v105.0.md` の v105.0.0 行を「完了」に更新する

## T8: 大クリーンアップ

- [x] `cargo clean` を実施する（target/ 11.1GiB 削除）
- [x] `fav/tmp/hello.fav` が存在することを確認する（cargo clean 後も残っていること）
- [x] `cargo test -- --test-threads=1` で 4392 passed, 0 failures を再確認する（clean ビルド後）
- [x] `cargo build` で `./target/debug/fav` を再生成する

## T9: 最終 CI チェック（clean ビルド後）

- [x] `cargo clippy --locked -- -D warnings` が pass することを確認する（CI と同じフラグ）
- [x] `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- [x] `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する

---

## コードレビュー指摘と対応

（実装後に記入）

---

## 完了条件

- `cargo test v105000` が 4/4 PASS ✓
- `cargo test -- --test-threads=1` で 4392 passed, 0 failures（大クリーンアップ後）✓
- `CHANGELOG.md` に v105.0.0 エントリが存在する ✓
- `MILESTONE.md` に `SAP Real-World Platform 1.0 宣言` が存在する ✓
- `fav/Cargo.toml` の version が `105.0.0` である ✓
- `roadmap-v100.1-v105.0.md` の Status が「完了」✓
- `roadmap-v104.1-v105.0.md` の Status が「完了」✓
- `versions/current.md` が v105.0.0 を指している ✓
