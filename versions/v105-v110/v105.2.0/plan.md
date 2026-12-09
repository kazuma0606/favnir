# v105.2.0 Plan — Deep Insert Rune

---

## 実装ステップ

### Step 1: 事前確認

- `fav/Cargo.toml` の version が `105.0.0` であることを確認する
- `fav/src/driver.rs` に `mod v105100_tests` が存在することを確認する
- `cargo test -- --test-threads=1` で 4,394 tests pass（0 failures）を確認する
- `runes/sap-odata/batch.fav` に `public fn batch_execute` が存在することを確認する（v105.1.0 完了済み）

### Step 2: `runes/sap-odata/deep_insert.fav` 作成

`runes/sap-odata/deep_insert.fav` を新規作成する。

実装内容:
- `public fn post(sap_client: String, entity_set: String, payload: String) -> Result<String, String>`
  ネストした JSON ペイロードを OData エンティティセットに POST する。
  v105.2.0 はスタブ実装（`Result.ok("deep_insert: " ++ entity_set)` 相当）。
  CSRF トークン取得込みの実 HTTP POST は v105.3.0 で完成させる。

### Step 3: CHANGELOG + `versions/current.md` 更新

`CHANGELOG.md` の先頭（v105.1.0 エントリの直前）に v105.2.0 エントリを追加する。

```markdown
## [v105.2.0] — 2026-09-12 — Deep Insert Rune

### Added
- `runes/sap-odata/deep_insert.fav` 新規作成（`public fn post` — ネストエンティティの 1 回 POST）
- `fav/src/driver.rs`: `mod v105200_tests`（2 tests: `deep_insert_fav_has_post` / `deep_insert_fav_exists`）追加（total: 4,396 tests）
```

`versions/current.md` の「前バージョン」欄を v105.1.0 に更新する（最新安定版は v105.0.0 のまま）。

### Step 4: `driver.rs` に `mod v105200_tests` 追加

`mod v105100_tests` の `#[cfg(test)]` 行の直前に以下を挿入する。

```rust
#[cfg(test)]
mod v105200_tests {
    // use super::* は不要（include_str! のみ使用）
    #[test]
    fn deep_insert_fav_exists() {
        let src = include_str!("../../runes/sap-odata/deep_insert.fav");
        assert!(
            src.contains("deep_insert"),
            "deep_insert.fav must exist and contain deep_insert"
        );
    }

    #[test]
    fn deep_insert_fav_has_post() {
        let src = include_str!("../../runes/sap-odata/deep_insert.fav");
        assert!(
            src.contains("public fn post"),
            "deep_insert.fav must have public fn post"
        );
    }
}
```

### Step 5: テスト実行

```bash
cargo test v105200 -- --test-threads=1   # 2/2 PASS 確認
cargo test -- --test-threads=1           # 4396 passed, 0 failures 確認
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
Step 2（deep_insert.fav 作成）
  ↓
Step 3（CHANGELOG 更新）
  ↓
Step 4（driver.rs テスト追加）  ← deep_insert.fav と CHANGELOG が存在する必要がある
  ↓
Step 5（テスト実行）
  ↓
Step 6（CI チェック）
```
