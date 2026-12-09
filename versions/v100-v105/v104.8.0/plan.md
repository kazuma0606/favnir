# v104.8.0 Plan — OSS 公開準備

Date: 2026-09-10

---

## 実装ステップ（依存順）

### Step 1: examples/ 追加

1. `examples/sap-basic/main.fav` 作成
2. `examples/sap-basic/fav.toml` 作成
3. `examples/sap-api/api.fav` 作成
4. `examples/sap-api/README.md` 作成

### Step 2: CONTRIBUTING.md 更新

5. `CONTRIBUTING.md` を読み、SAP 統合への貢献ガイドセクションを末尾に追記する
   - mock 環境のセットアップ手順
   - 関連 Rune ファイル一覧
   - テスト実行コマンド

### Step 3: GitHub Issue テンプレート追加

6. `.github/ISSUE_TEMPLATE/sap-bug-report.md` 作成（`sap-bug.md` とは別）
7. `.github/ISSUE_TEMPLATE/feature-request.md` 作成（`feature_request.md` とは別）

### Step 4: CHANGELOG 更新

8. `CHANGELOG.md` 先頭に v104.8.0 エントリを追加する

### Step 5: driver.rs に v104800_tests 追加

9. `v104700_tests` の `#[cfg(test)]` 行の直前に `v104800_tests` を挿入する
10. テスト内容:
    - `sap_basic_example_exists`: `examples/sap-basic/main.fav` が存在する
    - `sap_api_example_exists`: `examples/sap-api/api.fav` が存在する

### Step 6: テスト実行・確認

11. `cargo test v104800` で 2/2 PASS を確認
12. `cargo test -- --test-threads=1` で 4386 passed を確認

### Step 7: versions/current.md 更新

13. `versions/current.md` の最新安定版を v104.8.0 に更新する

### Step 8: CI チェック

14. `cargo clippy --locked -- -D warnings` が pass することを確認する
15. `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
16. `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する
