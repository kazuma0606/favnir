# v107.4.0 Spec — SAP 接続プーリング（`ConnectionPool`）

Date: 2026-09-13
Status: 計画中

---

## Background

v107.3.0 でタイムアウト管理スタブ Rune を実装した。
v107.4.0 では同時 SAP API コール数を制限する `ConnectionPool` を Rune レベルで提供する。
過負荷防止と SAP 側のコネクション枯渇を防ぐため、`pool.acquire` / `pool.release` パターンを採用する。

> **注**: v107.4.0 はスタブ実装。`fav.toml` の `[sap.pool]` セクション解析と
> vm.rs のコネクション管理（同時接続数制限・idle タイムアウト）は後続バージョンで本実装予定。
> 本バージョンでは `runes/sap-odata/pool.fav` に 2 つの public stub 関数を実装する。

**テスト数**: 4,440（v107.3.0 実績）+ 2 = **4,442**

---

## Goals

1. `runes/sap-odata/pool.fav` を新規作成する
   - `public fn pool_acquire(max_connections: Int) -> String`
   - `public fn pool_release(conn: String) -> String`
2. `fav/src/driver.rs` に `mod v107400_tests`（2 tests）を追加する
3. `CHANGELOG.md` に v107.4.0 エントリを追加する
4. 両ロードマップの v107.4.0 行を「完了」に更新する

---

## Syntax / API（スタブ実装）

```favnir
-- runes/sap-odata/pool.fav

-- ConnectionPool を取得する（スタブ）
-- NOTE: v107.4.0 はスタブ実装。後続バージョンで `fav.toml` の `[sap.pool]` セクション解析と
--       vm.rs の同時接続数制限・idle タイムアウト管理に昇格予定。
public fn pool_acquire(max_connections: Int) -> String {
    "Connection(pool_size=" ++ Int.to_string(max_connections) ++ ")"
}

-- ConnectionPool に接続を返却する（スタブ）
-- NOTE: v107.4.0 はスタブ実装。後続バージョンで実際のコネクション返却処理に昇格予定。
public fn pool_release(conn: String) -> String {
    "released: " ++ conn
}
```

ロードマップの最終形（後続バージョンで実装予定）:

```favnir
import rune "sap-odata/pool"

stage FetchWithPool {
  bind conn   <- pool.acquire(ctx.sap, max_connections: 10)
  bind result <- conn.get("/A_BusinessPartner?$top=100")
  pool.release(conn)
  Result.ok(result)
}
```

```toml
[sap.pool]
max_connections = 10
idle_timeout_sec = 60
```

---

## Tests（mod v107400_tests）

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

---

## Error Codes

なし

---

## Success Criteria

- `runes/sap-odata/pool.fav` に `pool_acquire` / `pool_release` が存在する
- `CHANGELOG.md` に `[v107.4.0]` エントリが存在する
- `cargo test v107400` が 2/2 PASS
- `cargo test -- --test-threads=1` で 4,442 passed, 0 failures
- `versions/current.md` が v107.4.0 を指していること
- `versions/roadmap/roadmap-v107.1-v108.0.md` の v107.4.0 行が「完了」であること
- `versions/roadmap/roadmap-v105.1-v110.0.md` の v107.4.0 行が「完了」であること
- `cargo clippy --locked -- -D warnings` が pass する
- `./target/debug/fav fmt --check self/compiler.fav` が pass する
- `./target/debug/fav fmt --check self/checker.fav` が pass する

---

## Files to Modify

| ファイル | 変更内容 |
|---|---|
| `runes/sap-odata/pool.fav` | 新規作成（`pool_acquire` / `pool_release`） |
| `fav/src/driver.rs` | `mod v107400_tests` 追加（2 tests） |
| `CHANGELOG.md` | v107.4.0 エントリ追加 |
| `versions/current.md` | 最終更新・最新安定版・進行中バージョンを v107.4.0 に更新 |
| `versions/roadmap/roadmap-v107.1-v108.0.md` | v107.4.0 行を「完了」に更新 |
| `versions/roadmap/roadmap-v105.1-v110.0.md` | v107.4.0 行を「完了」に更新 |

> **注**: `fav/src/ast.rs` / `fav/src/frontend/parser.rs` はスタブ実装のため変更しない。
> `fav.toml` の `[sap.pool]` セクション解析は後続バージョンで本実装予定。
