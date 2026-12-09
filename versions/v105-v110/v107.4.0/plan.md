# v107.4.0 Plan — SAP 接続プーリング（`ConnectionPool`）

Date: 2026-09-13

---

## 実装ステップ

### Step 1: 事前確認

- `fav/Cargo.toml` の version が `107.0.0` であることを確認する
- `cargo test -- --test-threads=1` で現在のベース数が 4,440 であることを確認する
- `versions/current.md` が v107.3.0 を指していることを確認する
- `fav/tmp/hello.fav` が存在することを確認する

### Step 2: `runes/sap-odata/pool.fav` 新規作成

以下の内容で作成する:

```favnir
-- SAP OData 接続プーリング Rune（v107.4.0）
-- 同時 SAP API コール数を制限するコネクションプールを提供する

-- NOTE: v107.4.0 はスタブ実装。後続バージョンで `fav.toml` の `[sap.pool]` セクション解析と
--       vm.rs のコネクション管理（同時接続数制限・idle タイムアウト）に昇格予定。
public fn pool_acquire(max_connections: Int) -> String {
    "Connection(pool_size=" ++ Int.to_string(max_connections) ++ ")"
}

-- ConnectionPool に接続を返却する（スタブ）
-- NOTE: v107.4.0 はスタブ実装。後続バージョンで実際のコネクション返却処理に昇格予定。
public fn pool_release(conn: String) -> String {
    "released: " ++ conn
}
```

### Step 3: `CHANGELOG.md` 更新（Step 4 より前に実施）

先頭に v107.4.0 エントリを追加する:

```markdown
## [v107.4.0] — 2026-09-13 — SAP 接続プーリング（`ConnectionPool`）

### Added
- `runes/sap-odata/pool.fav` 新規作成（`public fn pool_acquire` / `public fn pool_release`）
- `fav/src/driver.rs`: `mod v107400_tests`（2 tests: `pool_fav_has_pool_acquire` / `pool_fav_has_pool_release`）追加（total: 4,442 tests）
```

### Step 4: `fav/src/driver.rs` 更新

`mod v107400_tests` を `mod v107300_tests` の `#[cfg(test)]` 行の直前に挿入する:

```rust
#[cfg(test)]
mod v107400_tests {
    #[test]
    fn pool_fav_has_pool_acquire() {
        let src = include_str!("../../runes/sap-odata/pool.fav");
        assert!(src.contains("pool_acquire"), "pool.fav must contain pool_acquire");
    }

    #[test]
    fn pool_fav_has_pool_release() {
        let src = include_str!("../../runes/sap-odata/pool.fav");
        assert!(src.contains("pool_release"), "pool.fav must contain pool_release");
    }
}
```

### Step 5: テスト実行

- `cargo test v107400` で 2/2 PASS を確認する
- `cargo test -- --test-threads=1` で 4,442 passed, 0 failures を確認する

### Step 6: ドキュメント更新

- `versions/current.md` の「最終更新」を `v107.4.0` に更新する
- `versions/current.md` の「最新安定版」を v107.4.0 — SAP 接続プーリング — 4,442 tests に更新する
- `versions/current.md` の「進行中バージョン」を v107.5.0 に更新する
- `versions/roadmap/roadmap-v107.1-v108.0.md` の v107.4.0 行を「完了」に更新する
- `versions/roadmap/roadmap-v105.1-v110.0.md` の v107.4.0 行を「完了」に更新する

### Step 7: CI チェック

- `cargo clippy --locked -- -D warnings` が pass することを確認する
- `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する
