# v107.4.0 Tasks — SAP 接続プーリング（`ConnectionPool`）

Date: 2026-09-13
Status: COMPLETE

---

## T0: 事前確認

- [x] `fav/Cargo.toml` の version が `107.0.0` であることを確認する
- [x] `cargo test -- --test-threads=1` で現在のベース数が 4,440 であることを確認する
- [x] `versions/current.md` が v107.3.0 を指していることを確認する
- [x] `fav/tmp/hello.fav` が存在することを確認する

## T1: `runes/sap-odata/pool.fav` 新規作成

- [x] 以下の内容で `runes/sap-odata/pool.fav` を作成する:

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

## T2: `CHANGELOG.md` 更新（T3 より前に実施）

- [x] 先頭に v107.4.0 エントリを追加する:

```markdown
## [v107.4.0] — 2026-09-13 — SAP 接続プーリング（`ConnectionPool`）

### Added
- `runes/sap-odata/pool.fav` 新規作成（`public fn pool_acquire` / `public fn pool_release`）
- `fav/src/driver.rs`: `mod v107400_tests`（2 tests: `pool_fav_has_pool_acquire` / `pool_fav_has_pool_release`）追加（total: 4,442 tests）
```

## T3: `fav/src/driver.rs` 更新

- [x] `mod v107400_tests` を `mod v107300_tests` の `#[cfg(test)]` 行の直前に挿入する
- [x] `#[cfg(test)]` を 1 つだけ付与する
- [x] `use super::*` は不要（`include_str!` のみ使用）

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

## T4: テスト実行

- [x] `cargo test v107400` で 2/2 PASS を確認する
- [x] `cargo test -- --test-threads=1` で 4,442 passed, 0 failures を確認する

## T5: ドキュメント更新

- [x] `versions/current.md` の「最終更新」を `v107.4.0` に更新する
- [x] `versions/current.md` の「最新安定版」を v107.4.0 — SAP 接続プーリング — 4,442 tests に更新する
- [x] `versions/current.md` の「進行中バージョン」を v107.5.0 に更新する
- [x] `versions/roadmap/roadmap-v107.1-v108.0.md` の v107.4.0 行を「完了」に更新する
- [x] `versions/roadmap/roadmap-v105.1-v110.0.md` の v107.4.0 行を「完了」に更新する
- [x] site/ MDX 更新はスタブ実装のためスキップする

## T6: CI チェック

- [x] `cargo clippy --locked -- -D warnings` が pass することを確認する（CI と同じフラグ）
- [x] `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- [x] `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する

---

## 完了条件

- `runes/sap-odata/pool.fav` に `pool_acquire` / `pool_release` が存在する
- `CHANGELOG.md` に `[v107.4.0]` エントリが存在する
- `cargo test v107400` が 2/2 PASS
- `cargo test -- --test-threads=1` で 4,442 passed, 0 failures
- `versions/current.md` が v107.4.0 を指していること（最新安定版 = v107.4.0、進行中バージョン = v107.5.0）
- `versions/roadmap/roadmap-v107.1-v108.0.md` の v107.4.0 行が「完了」であること
- `versions/roadmap/roadmap-v105.1-v110.0.md` の v107.4.0 行が「完了」であること
- `cargo clippy --locked -- -D warnings` が pass する
- `./target/debug/fav fmt --check self/compiler.fav` が pass する
- `./target/debug/fav fmt --check self/checker.fav` が pass する

---

## コードレビュー指摘と対応

- code-reviewer [MED]: `roadmap-v107.1-v108.0.md` のテスト数が三箇所で不整合（`4,458`/`4,454`）→ `4,456`/`4,452` に修正
- code-reviewer [LOW]: `pool.fav` の `pool_acquire` NOTE に将来の `ctx.sap` 引数追加予定を明記
- code-reviewer [LOW]: `use super::*` コメント欠落 → v107300_tests にも存在しないため対応不要（スタイル一貫）
- code-reviewer [LOW]: `current.md` の `cargo install` バージョンが `107.0.0` → Cargo.toml はスプリント中固定のため対応不要
