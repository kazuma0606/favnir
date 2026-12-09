# v107.5.0 Tasks — SAP レート制限（`RateLimiter` — トークンバケット方式）

Date: 2026-09-13
Status: COMPLETE

---

## T0: 事前確認

- [x] `fav/Cargo.toml` の version が `107.0.0` であることを確認する（非宣言バージョンのため Cargo.toml は更新しない）
- [x] `cargo test -- --test-threads=1` で現在のベース数が 4,442 であることを確認する
- [x] `versions/current.md` が v107.4.0 を指していることを確認する
- [x] `fav/tmp/hello.fav` が存在することを確認する

## T1: `runes/sap-odata/rate_limiter.fav` 新規作成

- [x] 以下の内容で `runes/sap-odata/rate_limiter.fav` を作成する:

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

## T2: `CHANGELOG.md` 更新（T3 より前に実施）

- [x] 先頭に v107.5.0 エントリを追加する:

```markdown
## [v107.5.0] — 2026-09-13 — SAP レート制限（`RateLimiter` — トークンバケット方式）

### Added
- `runes/sap-odata/rate_limiter.fav` 新規作成（`public fn rate_limiter_create` / `public fn rate_limiter_call`）
- `fav/src/driver.rs`: `mod v107500_tests`（2 tests: `rate_limiter_fav_has_rate_limiter_create` / `rate_limiter_fav_has_rate_limiter_call`）追加（total: 4,444 tests）
```

## T3: `fav/src/driver.rs` 更新

- [x] `mod v107400_tests` ブロック全体（`#[cfg(test)]` アノテーション行を含む）の直前に `mod v107500_tests` を挿入する
- [x] `#[cfg(test)]` を 1 つだけ付与する
- [x] `use super::*` は不要（`include_str!` のみ使用）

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

## T4: テスト実行

- [x] `cargo test v107500` で 2/2 PASS を確認する
- [x] `cargo test -- --test-threads=1` で 4,444 passed, 0 failures を確認する

## T5: ドキュメント更新

- [x] `versions/current.md` の「最終更新」を `v107.5.0` に更新する
- [x] `versions/current.md` の「最新安定版」を v107.5.0 — SAP レート制限 — 4,444 tests に更新する
- [x] `versions/current.md` の「進行中バージョン」を v107.6.0 に更新する
- [x] `versions/roadmap/roadmap-v107.1-v108.0.md` の v107.5.0 行を「完了」に更新する
- [x] `versions/roadmap/roadmap-v105.1-v110.0.md` の v107.5.0 行を「完了」に更新する
- [x] site/ MDX 更新はスタブ実装のためスキップする

## T6: CI チェック

- [x] `cargo clippy --locked -- -D warnings` が pass することを確認する（CI と同じフラグ）
- [x] `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- [x] `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する

---

## 完了条件

- `runes/sap-odata/rate_limiter.fav` に `rate_limiter_create` / `rate_limiter_call` が存在する
- `CHANGELOG.md` に `[v107.5.0]` エントリが存在する
- `cargo test v107500` が 2/2 PASS
- `cargo test -- --test-threads=1` で 4,444 passed, 0 failures
- `versions/current.md` が v107.5.0 を指していること（最新安定版 = v107.5.0、進行中バージョン = v107.6.0）
- `versions/roadmap/roadmap-v107.1-v108.0.md` の v107.5.0 行が「完了」であること
- `versions/roadmap/roadmap-v105.1-v110.0.md` の v107.5.0 行が「完了」であること
- `cargo clippy --locked -- -D warnings` が pass する
- `./target/debug/fav fmt --check self/compiler.fav` が pass する
- `./target/debug/fav fmt --check self/checker.fav` が pass する

---

## コードレビュー指摘と対応

- code-reviewer [MED]: `current.md` の `cargo install fav --version "107.0.0"` が `"107.5.0"` でないとの指摘 → Cargo.toml はスプリント中固定のため `"107.0.0"` が正しい、対応不要（v107.3.0 と同じ判断）
- code-reviewer [LOW]: `rate_limiter_call` に機能説明コメントがなく pool.fav との書式が不一致 → `-- レート制限を適用してステージを呼び出す（スタブ）` を NOTE の前に追加
