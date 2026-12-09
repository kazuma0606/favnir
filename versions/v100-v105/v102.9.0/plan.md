# Plan: v102.9.0 — 安定化・コードフリーズ

---

## 実装ステップ（依存順）

### Step 1: バージョン更新

`fav/Cargo.toml` の `version` を `102.8.0` → `102.9.0` に更新する。

---

### Step 2: CHANGELOG 更新（テストより先）

`CHANGELOG.md` 先頭に `## [v102.9.0]` エントリを追加する。

内容:
- 安定化・コードフリーズ（v102.1〜v102.8 の全機能の最終確認）
- `fav/src/driver.rs`: `mod v102900_tests`（2 tests）追加

---

### Step 3: `fav/src/driver.rs` — `mod v102900_tests` 追加 + バージョン文字列更新

- `mod v102800_tests` の直前に `mod v102900_tests { ... }` を追加（2 テスト）
- driver.rs 内の `102.8.0` を `102.9.0` に一括更新（`replace_all: true`）
  - ただし `v102800_tests` の `changelog_has_v102_8_0` が `102.8.0` を確認する行は除く
- `grep "102\.8" fav/src/driver.rs` で確認（`v102800_tests` 内の 1 件のみ残る）

---

### Step 4: `versions/current.md` 更新

- 最終更新: `2026-09-08 (v102.9.0)`
- 最新安定版: `v102.9.0 — 安定化・コードフリーズ — 4,344 tests`
- 進行中バージョン: `v103.0.0`

---

### Step 5: ロードマップ更新

- `roadmap-v102.1-v103.0.md`: v102.9.0 行を「完了 ✅」に更新
- `roadmap-v100.1-v105.0.md`: 同行を「完了 ✅」に更新

---

### Step 6: ビルド & テスト

```bash
cargo build
cargo test -p fav -- --test-threads=1
# 期待: 4,344 tests, 0 failures
```

---

### Step 7: 最終 CI チェック

```bash
cargo clippy --locked -- -D warnings
./target/debug/fav fmt --check self/compiler.fav
./target/debug/fav fmt --check self/checker.fav
```
