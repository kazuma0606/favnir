# Plan: v103.0.0 — SAP API Exposure 1.0 宣言 ★クリーンアップ

---

## 実装ステップ（依存順）

### Step 1: バージョン更新

`fav/Cargo.toml` の `version` を `102.9.0` → `103.0.0` に更新する。

---

### Step 2: CHANGELOG 更新（テストより先）

`CHANGELOG.md` 先頭に `## [v103.0.0]` エントリを追加する。

内容:
- SAP API Exposure 1.0 宣言
- `fav/src/driver.rs`: `mod v103000_tests`（4 tests）追加
- `cargo clean` クリーンアップ実施

---

### Step 3: `fav/src/driver.rs` — `mod v103000_tests` 追加 + バージョン文字列更新

- `mod v102900_tests` の直前に `mod v103000_tests { ... }` を追加（4 テスト）
  - `cargo_toml_version_is_103_0_0`
  - `changelog_has_v103_0_0`
  - `sap_api_exposure_guide_exists`
  - `sap_e2e_api_fav_exists`
- driver.rs 内の `102.9.0` を `103.0.0` に一括更新（`replace_all: true`）
  - ただし `v102900_tests::changelog_has_v102_9_0` の `102.9.0` は保持
- `grep "102\.9" fav/src/driver.rs` で確認（`v102900_tests` の `changelog_has_v102_9_0` の1件のみ残ること）

---

### Step 4: `MILESTONE.md` 更新

`MILESTONE.md` に v103.0.0 の宣言エントリを追加する。

内容:
- バージョン: v103.0.0
- 名称: SAP API Exposure 1.0
- 内容: `api` 宣言 / `fav serve` / Lambda ハンドラ / OpenAPI スキーマ / E2E デモ / ガイドドキュメント完成

---

### Step 5: ロードマップ更新

- `roadmap-v102.1-v103.0.md`:
  - v103.0.0 行を「完了 ✅」に更新
  - Sprint ステータスを「完了」に更新
- `roadmap-v100.1-v105.0.md`:
  - Sprint 3 テーブルの v103.0.0 行を「完了 ✅」に更新
  - Sprint 3 セクションヘッダーに「✅ 完了」を追加

---

### Step 6: `versions/current.md` 更新

- 最終更新: `2026-09-08 (v103.0.0)`
- 最新安定版: `v103.0.0 — SAP API Exposure 1.0 宣言 — 4,348 tests`
- 進行中バージョン: `v103.1.0`
- マイルストーン進捗テーブルに v103.0.0 を「完了」として追加

---

### Step 7: ビルド & テスト（クリーンアップ前）

```bash
cargo build
cargo test -p fav -- --test-threads=1
# 期待: 4,348 tests, 0 failures
```

---

### Step 8: `cargo clean` クリーンアップ

```bash
cargo clean
```

---

### Step 9: ビルド & テスト（クリーンアップ後）

```bash
cargo build
cargo test -p fav -- --test-threads=1
# 期待: 4,348 tests, 0 failures（cargo clean 後の再確認）
```

---

### Step 10: 最終 CI チェック

```bash
cargo clippy --locked -- -D warnings
./target/debug/fav fmt --check self/compiler.fav
./target/debug/fav fmt --check self/checker.fav
```
