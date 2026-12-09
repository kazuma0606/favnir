# v105.0.0 Plan — SAP Real-World Platform 1.0 宣言

Date: 2026-09-11

---

## 実装ステップ（依存順）

### Step 1: Cargo.toml バージョン更新

1. `fav/Cargo.toml` の `version = "104.0.0"` → `version = "105.0.0"` に変更する

### Step 2: MILESTONE.md 更新

2. `MILESTONE.md` の先頭に v105.0.0 エントリを追加する
   - 宣言文全文
   - テスト数: 4,392 tests, 0 failures
   - 達成内容（v104.1.0〜v104.9.0 の成果を列挙）

### Step 3: CHANGELOG 更新

3. `CHANGELOG.md` の先頭に v105.0.0 エントリを追加する

### Step 4: driver.rs に v105000_tests 追加

4. `v104900_tests` の `#[cfg(test)]` 行の直前に `v105000_tests` を挿入する
5. 4 テスト:
   - `cargo_toml_version_is_105_0_0`: `include_str!("../Cargo.toml")` に `"version = \"105.0.0\""` が含まれる
   - `changelog_has_v105_0_0`: `include_str!("../../CHANGELOG.md")` に `"[v105.0.0]"` が含まれる
   - `milestone_has_sap_real_world_platform`: `include_str!("../../MILESTONE.md")` に `"SAP Real-World Platform 1.0 宣言"` が含まれる
   - `sap_showcase_script_exists`: `include_str!("../../infra/e2e-demo/favnir4-showcase/scripts/run-showcase.sh")` がコンパイル成功する

### Step 5: テスト実行・確認

6. `cargo test v105000` で 4/4 PASS を確認する
7. `cargo test -- --test-threads=1` で 4392 passed を確認する

### Step 6: versions/current.md 更新

8. 最新安定版を v105.0.0 に更新する
9. `versions/current.md` の「進行中バージョン」欄を v105.0.0 に、「次に切る版」欄を「次スプリント未定（v106.0.0 へ）」に更新する

### Step 7: ロードマップ Status 更新

10. `roadmap-v100.1-v105.0.md`: ファイル冒頭 Status を「完了」に、v105.0.0 行を「完了」に更新
11. `roadmap-v104.1-v105.0.md`: ファイル冒頭 Status を「完了」に、v105.0.0 行を「完了」に更新

### Step 8: 大クリーンアップ

12. `cargo clean` を実施する（target/ ディレクトリを削除）
13. `fav/tmp/hello.fav` が存在することを確認する（cargo clean 後も残ることを確認）
14. `cargo test -- --test-threads=1` で 4392 passed を再確認する（clean ビルド後）
15. `cargo build` で `./target/debug/fav` を再生成する

### Step 9: CI チェック（clean ビルド後）

16. `cargo clippy --locked -- -D warnings` が pass することを確認する
17. `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
18. `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する
