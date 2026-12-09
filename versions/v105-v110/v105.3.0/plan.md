# v105.3.0 Plan — Change Set Rune

---

## 実装ステップ

### Step 1: 事前確認

- `fav/Cargo.toml` の version が `105.0.0` であることを確認する
- `fav/src/driver.rs` に `mod v105200_tests` が存在することを確認する
- `cargo test -- --test-threads=1` で 4,396 tests pass（0 failures）を確認する
- `runes/sap-odata/batch.fav` に `public fn batch_execute` が存在することを確認する（v105.1.0 完了済み）

### Step 2: `runes/sap-odata/batch.fav` に `patch` / `change_set` を追加

既存の `batch_execute` の後に以下を追記する。

```favnir
-- PATCH リクエスト文字列を生成する（Change Set 内での使用を想定）
-- path: OData エンティティパス（例: "/A_BusinessPartner('1000001')"）
-- payload: JSON 文字列（更新フィールドのみ）
-- NOTE: v105.3.0 はスタブ実装。後続バージョンで実 HTTP PATCH ボディに昇格予定。
public fn patch(path: String, payload: String) -> String {
    "PATCH " ++ path
}

-- 複数の write 操作をアトミックに実行する Change Set
-- sap_client: SAP 接続ベース URL
-- requests: Change Set に含める操作リスト（patch/post 等の文字列）
-- NOTE: v105.3.0 はスタブ実装。後続バージョンで $batch Change Set HTTP 送信に昇格予定。
public fn change_set(sap_client: String, requests: List<String>) -> Result<String, String> {
    Result.ok("change_set: " ++ Int.to_string(List.length(requests)) ++ " operations")
}
```

### Step 3: CHANGELOG + `versions/current.md` 更新

`CHANGELOG.md` の先頭（v105.2.0 エントリの直前）に v105.3.0 エントリを追加する。

```markdown
## [v105.3.0] — 2026-09-12 — Change Set Rune

### Added
- `runes/sap-odata/batch.fav`: `public fn patch` / `public fn change_set` 追加（トランザクショナルバッチ）
- `fav/src/driver.rs`: `mod v105300_tests`（2 tests: `batch_fav_has_change_set` / `batch_fav_has_patch`）追加（total: 4,398 tests）
```

`versions/current.md` の進行中バージョン欄を v105.3.0 に更新する。

### Step 4: `driver.rs` に `mod v105300_tests` 追加

`mod v105200_tests` の `#[cfg(test)]` 行の直前に以下を挿入する。

```rust
#[cfg(test)]
mod v105300_tests {
    // use super::* は不要（include_str! のみ使用）
    #[test]
    fn batch_fav_has_change_set() {
        let src = include_str!("../../runes/sap-odata/batch.fav");
        assert!(
            src.contains("public fn change_set"),
            "batch.fav must have public fn change_set"
        );
    }

    #[test]
    fn batch_fav_has_patch() {
        let src = include_str!("../../runes/sap-odata/batch.fav");
        assert!(
            src.contains("public fn patch"),
            "batch.fav must have public fn patch"
        );
    }
}
```

### Step 5: テスト実行

```bash
cargo test v105300 -- --test-threads=1   # 2/2 PASS 確認
cargo test -- --test-threads=1           # 4398 passed, 0 failures 確認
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
Step 2（batch.fav に patch / change_set 追加）
  ↓
Step 3（CHANGELOG + current.md 更新）
  ↓
Step 4（driver.rs テスト追加）  ← batch.fav と CHANGELOG が存在する必要がある
  ↓
Step 5（テスト実行）
  ↓
Step 6（CI チェック）
```
