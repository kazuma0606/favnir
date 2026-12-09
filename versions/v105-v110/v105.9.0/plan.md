# v105.9.0 Plan — コードフリーズ・最終確認

---

## 実装ステップ

### Step 1: 事前確認

この確認は v105.8.0 が完了済みであることを前提とする（`metrics.fav` の存在・テスト数 4,408 を検証することで確認する）。

- `fav/Cargo.toml` の version が `105.0.0` であることを確認する
- `fav/src/driver.rs` に `mod v105800_tests` が存在することを確認する
- `cargo test -- --test-threads=1` で 4,408 tests pass（0 failures）を確認する
- `runes/sap-odata/metrics.fav` が存在することを確認する（v105.8.0 完了済み）
- Sprint 1 の全 Rune ファイルが存在することを確認する
  - `runes/sap-odata/batch.fav`
  - `runes/sap-odata/deep_insert.fav`
  - `runes/sap-odata/session.fav`
  - `runes/sap-odata/retry.fav`
  - `runes/sap-odata/metrics.fav`

### Step 2: ロードマップ更新

`roadmap-v105.1-v106.0.md` のバージョン一覧表で v105.1〜v105.8 の状態を「未着手」→「完了」に変更する。
また以下の関数名を実装名に合わせて修正する:
- v105.9.0 確認項目: `create` → `session_create`、`execute` → `batch_execute`、`change_set` → `batch_change_set`
- v106.0.0 完了条件: 同様に `execute`・`change_set` → `batch_execute`・`batch_change_set`、`create` → `session_create`（spec-reviewer [HIGH] 対応）

### Step 3: CHANGELOG + `versions/current.md` 更新

`CHANGELOG.md` の先頭（v105.8.0 エントリの直前）に v105.9.0 エントリを追加する。

```markdown
## [v105.9.0] — 2026-09-13 — コードフリーズ・最終確認

### Added
- `fav/src/driver.rs`: `mod v105900_tests`（2 tests: `sprint1_all_sap_runes_complete` / `sprint1_changelog_has_all_sprint1_versions`）追加（total: 4,410 tests）

### Changed
- `versions/roadmap/roadmap-v105.1-v106.0.md`: v105.1〜v105.8 の Status を「完了」に更新、確認項目の関数名を修正
```

`versions/current.md` の進行中バージョン欄を v105.9.0 に更新する。

### Step 4: `driver.rs` に `mod v105900_tests` 追加

`mod v105800_tests` の `#[cfg(test)]` 行の直前に以下を挿入する。

```rust
#[cfg(test)]
mod v105900_tests {
    // use super::* は不要（include_str! のみ使用）
    #[test]
    fn sprint1_all_sap_runes_complete() {
        let batch = include_str!("../../runes/sap-odata/batch.fav");
        assert!(batch.contains("public fn batch_execute"), "batch.fav must have batch_execute");
        assert!(batch.contains("public fn batch_change_set"), "batch.fav must have batch_change_set");
        let di = include_str!("../../runes/sap-odata/deep_insert.fav");
        assert!(di.contains("public fn post"), "deep_insert.fav must have post");
        let session = include_str!("../../runes/sap-odata/session.fav");
        assert!(session.contains("public fn session_create"), "session.fav must have session_create");
        let retry = include_str!("../../runes/sap-odata/retry.fav");
        assert!(retry.contains("public fn retry_with_backoff"), "retry.fav must have retry_with_backoff");
        assert!(retry.contains("public fn retry_with_fallback"), "retry.fav must have retry_with_fallback");
        let metrics = include_str!("../../runes/sap-odata/metrics.fav");
        assert!(metrics.contains("public fn metrics_tracked"), "metrics.fav must have metrics_tracked");
        assert!(metrics.contains("public fn metrics_observe_summary"), "metrics.fav must have metrics_observe_summary");
    }

    #[test]
    fn sprint1_changelog_has_all_sprint1_versions() {
        let cl = include_str!("../../CHANGELOG.md");
        assert!(cl.contains("v105.8.0"), "CHANGELOG must have v105.8.0");
        assert!(cl.contains("v105.7.0"), "CHANGELOG must have v105.7.0");
        assert!(cl.contains("v105.1.0"), "CHANGELOG must have v105.1.0");
        assert!(cl.contains("v105.9.0"), "CHANGELOG must have v105.9.0");
    }
}
```

### Step 5: テスト実行

```bash
cargo test v105900 -- --test-threads=1   # 2/2 PASS 確認
cargo test -- --test-threads=1           # 4410 passed, 0 failures 確認
cargo test -- --test-threads=8           # 並列テスト対応確認
```

### Step 6: CI チェック

```bash
cargo clippy --locked -- -D warnings
./target/debug/fav fmt --check self/compiler.fav
./target/debug/fav fmt --check self/checker.fav
```

---

## 依存関係図

```
Step 1（事前確認）
  ↓
Step 2（ロードマップ更新）
  ↓
Step 3（CHANGELOG + current.md 更新）  ← v105.9.0 エントリ追加後にテストが通る
  ↓
Step 4（driver.rs テスト追加）  ← CHANGELOG に v105.9.0 が含まれる必要がある
  ↓
Step 5（テスト実行）
  ↓
Step 6（CI チェック）
```

**重要**: `sprint1_changelog_has_all_sprint1_versions` テストが `cl.contains("v105.9.0")` を確認するため、**CHANGELOG の更新（Step 3）は driver.rs のテスト追加（Step 4）より前に行う必要がある**。
