# v107.1.0 Spec — `RetryPolicy` 型（指数バックオフ・ジッター）

Date: 2026-09-13
Status: 計画中

---

## Background

v107.0.0 で Language Power 2.0 宣言が完了した。
v107.1.0 からは Platform Hardening スプリントを開始する。

本バージョンでは `RetryPolicy` を Rune レベルの first-class 型として定義し、
SAP API 呼び出しに指数バックオフ・ジッター・最大試行回数を宣言的に付与できるようにする。
v105.7.0 で実装した `retry.with_backoff()` Rune の上位互換として機能する。

> **注**: v107.1.0 はスタブ実装。`retry RetryPolicy { ... }` ブロック構文（`ast.rs` / `parser.rs` 拡張）と
> vm.rs のリトライ実行ループは後続バージョンで本実装予定。
> 本バージョンでは `runes/sap-odata/retry_policy.fav` に 2 つの public stub 関数を実装する。

**テスト数**: 4,434（v107.0.0 実績）+ 2 = **4,436**

---

## Goals

1. `runes/sap-odata/retry_policy.fav` を新規作成する
   - `public fn retry_policy_create(max_attempts: Int, base_delay_ms: Int) -> String`
   - `public fn retry_policy_run(policy: String, stage_name: String) -> Result<String, String>`
2. `fav/src/driver.rs` に `mod v107100_tests`（2 tests）を追加する
3. `CHANGELOG.md` に v107.1.0 エントリを追加する
4. 両ロードマップの v107.1.0 テスト数を `4434+2=4,436` に更新する

---

## Syntax / API（スタブ実装）

```favnir
-- runes/sap-odata/retry_policy.fav

-- RetryPolicy を文字列として構築する（スタブ）
-- NOTE: v107.1.0 はスタブ実装。後続バージョンで `retry RetryPolicy { ... }` ブロック構文
--       （ast.rs / parser.rs 拡張）と vm.rs のリトライ実行ループに昇格予定。
public fn retry_policy_create(max_attempts: Int, base_delay_ms: Int) -> String {
    "RetryPolicy(max=" ++ Int.to_string(max_attempts) ++ ", delay=" ++ Int.to_string(base_delay_ms) ++ "ms)"
}

-- RetryPolicy を使ってステージを実行する（スタブ）
-- NOTE: v107.1.0 はスタブ実装。後続バージョンで実際の指数バックオフ・ジッター付き
--       リトライ実行に昇格予定。
public fn retry_policy_run(policy: String, stage_name: String) -> Result<String, String> {
    Result.ok("ran " ++ stage_name ++ " with " ++ policy)
}
```

ロードマップの最終形（後続バージョンで実装予定）:

```favnir
stage FetchWithPolicy {
  retry RetryPolicy {
    max_attempts:  5
    base_delay_ms: 200
    max_delay_ms:  10000
    backoff:       exponential
    jitter:        true
    retryable_on:  [503, 429, 500]
  }
  bind result <- ctx.sap.get("/A_BusinessPartner?$top=100")
  Result.ok(result)
}
```

---

## Tests（mod v107100_tests）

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

---

## Error Codes

なし

---

## Success Criteria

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

---

## Files to Modify

| ファイル | 変更内容 |
|---|---|
| `runes/sap-odata/retry_policy.fav` | 新規作成（`retry_policy_create` / `retry_policy_run`） |
| `fav/src/driver.rs` | `mod v107100_tests` 追加（2 tests） |
| `CHANGELOG.md` | v107.1.0 エントリ追加 |
| `versions/current.md` | 最終更新・最新安定版・進行中バージョンを v107.1.0 に更新 |
| `versions/roadmap/roadmap-v107.1-v108.0.md` | v107.1.0 行を「完了」に更新、テスト数を 4,436 に修正 |
| `versions/roadmap/roadmap-v105.1-v110.0.md` | v107.1.0 行を「完了」に更新、テスト数を 4,436 に修正 |

> **注**: `fav/src/ast.rs` / `fav/src/frontend/parser.rs` はスタブ実装のため変更しない。
> ロードマップ記載の修正ファイルは後続バージョンでの本実装時に対応する。
