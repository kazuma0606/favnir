# Plan: v101.9.0 — 安定化・コードフリーズ

## 実装順序

### Step 1: `fav/Cargo.toml` — バージョン更新

`version = "101.8.0"` を `"101.9.0"` に変更する。

### Step 2: `fav/src/driver.rs` — テストモジュール追加 + バージョン文字列更新

1. `mod v101800_tests` の直後に `mod v101900_tests` を追加する：
   - `cargo_toml_version_is_101_9_0`: `include_str!("../Cargo.toml")` に `"version = \"101.9.0\""` が含まれることを確認
   - `changelog_has_v101_9_0`: `include_str!("../../CHANGELOG.md")` に `"101.9.0"` が含まれることを確認

2. driver.rs 内の旧バージョン文字列を一括更新する：
   - `version = \"101.8.0\"` → `version = \"101.9.0\"`
   - ベアパターン `contains("101.8.0")` → `contains("101.9.0")`

3. `grep "101\.8" fav/src/driver.rs` で残存がないことを確認する（コメント内履歴は除く）。

### Step 3: `CHANGELOG.md` — v101.9.0 エントリ追加

最上部に以下を追加する：

```
## [v101.9.0] — 2026-09-06 — 安定化・コードフリーズ

### Changed
- `fav/Cargo.toml`: バージョンを `101.9.0` に更新
- `fav/src/driver.rs`: `mod v101900_tests`（`cargo_toml_version_is_101_9_0` / `changelog_has_v101_9_0`）
- CI 全チェック通過確認（cargo clippy / fav fmt）
```

### Step 4: `versions/current.md` — 更新

- 「最終更新」行を `2026-09-06 (v101.9.0)` に更新する
- 「最新安定版」を `v101.9.0` に更新する
- 「次に切る版」欄を `v102.0.0` に更新する

### Step 5: ロードマップ — ステータス更新

**`versions/roadmap/roadmap-v101.1-v102.0.md`**:
- v101.8.0 行: `未着手` → `完了 ✅`
- v101.9.0 行: `未着手` → `完了 ✅`

**`versions/roadmap/roadmap-v100.1-v105.0.md`**:
- v101.9.0 行: `未着手` → `完了 ✅`

### Step 6: ビルド & テスト

```bash
cd /c/Users/yoshi/favnir/fav && cargo build
cargo test -j 8 -- --test-threads=8
```

4,321 tests, 0 failures を確認する。

### Step 7: CI チェック

```bash
cargo clippy --locked -- -D warnings
./target/debug/fav fmt --check self/compiler.fav
./target/debug/fav fmt --check self/checker.fav
```
