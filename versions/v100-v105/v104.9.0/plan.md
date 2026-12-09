# v104.9.0 Plan — コードフリーズ・最終確認

Date: 2026-09-10

---

## 実装ステップ（依存順）

### Step 1: CHANGELOG 更新

1. `CHANGELOG.md` 先頭に v104.9.0 エントリを追加する

### Step 2: driver.rs に v104900_tests 追加

2. `v104800_tests` の `#[cfg(test)]` 行の直前に `v104900_tests` を挿入する
3. テスト内容:
   - `showcase_script_all_passed_exists`: `run-showcase.sh` が `"SAP Real-World Platform showcase: ALL PASSED"` を含む
   - `sap_doctor_nine_checks_documented`: `sap-real-world-platform.mdx` が `"9 項目"` を含む

### Step 3: テスト実行・確認

4. `cargo test v104900` で 2/2 PASS を確認する
5. `cargo test -- --test-threads=1` で 4388 passed を確認する

### Step 4: ロードマップ Status 更新

6. `versions/roadmap/roadmap-v104.1-v105.0.md` のバージョン一覧表で v104.1.0〜v104.8.0 の `未着手` を `完了` に変更する

### Step 5: versions/current.md 更新

7. 最新安定版を v104.9.0 に更新する
8. 「進行中バージョン」欄を `v104.9.0` に、「次に切る版」欄を `v105.0.0` に更新する

### Step 6: CI チェック

9. `cargo clippy --locked -- -D warnings` が pass することを確認する
10. `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
11. `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する
