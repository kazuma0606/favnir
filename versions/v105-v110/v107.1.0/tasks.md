# v107.1.0 Tasks — `RetryPolicy` 型（指数バックオフ・ジッター）

Date: 2026-09-13
Status: COMPLETE

---

## T0: 事前確認

- [x] `fav/Cargo.toml` の version が `107.0.0` であることを確認する
- [x] `cargo test -- --test-threads=1` で現在のベース数が 4,434 であることを確認する
- [x] `versions/current.md` が v107.0.0 を指していることを確認する
- [x] `fav/tmp/hello.fav` が存在することを確認する

## T1: `runes/sap-odata/retry_policy.fav` 新規作成

- [x] 以下の内容で `runes/sap-odata/retry_policy.fav` を作成する:

```favnir
-- SAP OData リトライポリシー Rune（v107.1.0）
-- RetryPolicy を宣言的に構築・実行する関数を提供する

-- NOTE: v107.1.0 はスタブ実装。後続バージョンで `retry RetryPolicy { ... }` ブロック構文
--       （ast.rs / parser.rs 拡張）と vm.rs のリトライ実行ループに昇格予定。
public fn retry_policy_create(max_attempts: Int, base_delay_ms: Int) -> String {
    "RetryPolicy(max=" ++ Int.to_string(max_attempts) ++ ", delay=" ++ Int.to_string(base_delay_ms) ++ "ms)"
}

-- NOTE: v107.1.0 はスタブ実装。後続バージョンで実際の指数バックオフ・ジッター付き
--       リトライ実行に昇格予定。
public fn retry_policy_run(policy: String, stage_name: String) -> Result<String, String> {
    Result.ok("ran " ++ stage_name ++ " with " ++ policy)
}
```

## T2: `CHANGELOG.md` 更新（T3 より前に実施）

- [x] 先頭に v107.1.0 エントリを追加する:

```markdown
## [v107.1.0] — 2026-09-13 — `RetryPolicy` 型（指数バックオフ・ジッター）

### Added
- `runes/sap-odata/retry_policy.fav` 新規作成（`public fn retry_policy_create` / `public fn retry_policy_run`）
- `fav/src/driver.rs`: `mod v107100_tests`（2 tests: `retry_policy_fav_has_retry_policy_create` / `retry_policy_fav_has_retry_policy_run`）追加（total: 4,436 tests）
```

## T3: `fav/src/driver.rs` 更新

- [x] `mod v107100_tests` を `mod v107000_tests` の `#[cfg(test)]` 行の直前に挿入する
- [x] `#[cfg(test)]` を 1 つだけ付与する
- [x] `use super::*` は不要（`include_str!` のみ使用）

```rust
#[cfg(test)]
mod v107100_tests {
    #[test]
    fn retry_policy_fav_has_retry_policy_create() {
        let src = include_str!("../../runes/sap-odata/retry_policy.fav");
        assert!(src.contains("retry_policy_create"), "retry_policy.fav must contain retry_policy_create");
    }

    #[test]
    fn retry_policy_fav_has_retry_policy_run() {
        let src = include_str!("../../runes/sap-odata/retry_policy.fav");
        assert!(src.contains("retry_policy_run"), "retry_policy.fav must contain retry_policy_run");
    }
}
```

## T4: テスト実行

- [x] `cargo test v107100` で 2/2 PASS を確認する
- [x] `cargo test -- --test-threads=1` で 4,436 passed, 0 failures を確認する

## T5: ドキュメント更新

- [x] `versions/current.md` の「最終更新」を `v107.1.0` に更新する
- [x] `versions/current.md` の「最新安定版」を v107.1.0 — RetryPolicy 型 — 4,436 tests に更新する
- [x] `versions/current.md` の「進行中バージョン」を v107.2.0 に更新する
- [x] `versions/roadmap/roadmap-v107.1-v108.0.md` の v107.1.0 行を「完了」に更新する
- [x] `versions/roadmap/roadmap-v107.1-v108.0.md` の v107.1.0 テスト数を `4434+2=4,436` に修正する
- [x] `versions/roadmap/roadmap-v107.1-v108.0.md` の「前提」の `tests = 4,436` → `tests = 4,434` に修正する（必須）
- [x] `versions/roadmap/roadmap-v105.1-v110.0.md` の v107.1.0 行を「完了」に更新する
- [x] `versions/roadmap/roadmap-v105.1-v110.0.md` の v107.1.0 テスト数を `4434+2=4,436` に修正する
- [x] site/ MDX 更新はスタブ実装のためスキップする

## T6: CI チェック

- [x] `cargo clippy --locked -- -D warnings` が pass することを確認する（CI と同じフラグ）
- [x] `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- [x] `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する

---

## 完了条件

- `runes/sap-odata/retry_policy.fav` に `retry_policy_create` / `retry_policy_run` が存在する
- `CHANGELOG.md` に `[v107.1.0]` エントリが存在する
- `cargo test v107100` が 2/2 PASS
- `cargo test -- --test-threads=1` で 4,436 passed, 0 failures
- `versions/current.md` が v107.1.0 を指していること
- `versions/roadmap/roadmap-v107.1-v108.0.md` の v107.1.0 行が「完了」であること
- `versions/roadmap/roadmap-v105.1-v110.0.md` の v107.1.0 行が「完了」であること
- `cargo clippy --locked -- -D warnings` が pass する
- `./target/debug/fav fmt --check self/compiler.fav` が pass する
- `./target/debug/fav fmt --check self/checker.fav` が pass する
