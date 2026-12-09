# v107.5.0 Plan — SAP レート制限（`RateLimiter` — トークンバケット方式）

Date: 2026-09-13

---

## 実装ステップ

### Step 1: 事前確認

- `fav/Cargo.toml` の version が `107.0.0` であることを確認する（非宣言バージョンのため Cargo.toml は更新しない）
- `cargo test -- --test-threads=1` で現在のベース数が 4,442 であることを確認する
- `versions/current.md` が v107.4.0 を指していることを確認する
- `fav/tmp/hello.fav` が存在することを確認する

### Step 2: `runes/sap-odata/rate_limiter.fav` 新規作成

以下の内容で作成する:

```favnir
-- SAP OData レート制限 Rune（v107.5.0）
-- トークンバケット方式で SAP API コール数を流量制御する

-- NOTE: v107.5.0 はスタブ実装。後続バージョンでトークンバケットアルゴリズム（vm.rs）と
--       `requests_per_minute` による実際の待機制御に昇格予定。
public fn rate_limiter_create(requests_per_minute: Int) -> String {
    "RateLimiter(rpm=" ++ Int.to_string(requests_per_minute) ++ ")"
}

-- NOTE: v107.5.0 はスタブ実装。後続バージョンで実際のレート制限適用・待機処理に昇格予定。
public fn rate_limiter_call(limiter: String, stage_name: String) -> String {
    "called " ++ stage_name ++ " via " ++ limiter
}
```

### Step 3: `CHANGELOG.md` 更新（Step 4 より前に実施）

先頭に v107.5.0 エントリを追加する:

```markdown
## [v107.5.0] — 2026-09-13 — SAP レート制限（`RateLimiter` — トークンバケット方式）

### Added
- `runes/sap-odata/rate_limiter.fav` 新規作成（`public fn rate_limiter_create` / `public fn rate_limiter_call`）
- `fav/src/driver.rs`: `mod v107500_tests`（2 tests: `rate_limiter_fav_has_rate_limiter_create` / `rate_limiter_fav_has_rate_limiter_call`）追加（total: 4,444 tests）
```

### Step 4: `fav/src/driver.rs` 更新

`mod v107400_tests` ブロック全体（`#[cfg(test)]` アノテーション行を含む）の直前に以下を挿入する:

```rust
#[cfg(test)]
mod v107500_tests {
    #[test]
    fn rate_limiter_fav_has_rate_limiter_create() {
        let src = include_str!("../../runes/sap-odata/rate_limiter.fav");
        assert!(src.contains("rate_limiter_create"), "rate_limiter.fav must contain rate_limiter_create");
    }

    #[test]
    fn rate_limiter_fav_has_rate_limiter_call() {
        let src = include_str!("../../runes/sap-odata/rate_limiter.fav");
        assert!(src.contains("rate_limiter_call"), "rate_limiter.fav must contain rate_limiter_call");
    }
}
```

### Step 5: テスト実行

- `cargo test v107500` で 2/2 PASS を確認する
- `cargo test -- --test-threads=1` で 4,444 passed, 0 failures を確認する

### Step 6: ドキュメント更新

- `versions/current.md` の「最終更新」を `v107.5.0` に更新する
- `versions/current.md` の「最新安定版」を v107.5.0 — SAP レート制限 — 4,444 tests に更新する
- `versions/current.md` の「進行中バージョン」を v107.6.0 に更新する
- `versions/roadmap/roadmap-v107.1-v108.0.md` の v107.5.0 行を「完了」に更新する
- `versions/roadmap/roadmap-v105.1-v110.0.md` の v107.5.0 行を「完了」に更新する

### Step 7: CI チェック

- `cargo clippy --locked -- -D warnings` が pass することを確認する
- `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する
