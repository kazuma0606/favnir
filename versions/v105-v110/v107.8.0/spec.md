# v107.8.0 Spec — `fav bench --sap` 強化（リトライ込みの P95/P99 計測）

Date: 2026-09-13
Status: 計画中

---

## Background

v107.7.0 でヘルスチェックスタブ Rune を実装した。
v107.8.0 では `fav bench --sap` にリトライ・タイムアウト・サーキットブレーカーを考慮した
P95/P99 計測を追加する。SAP Hardening Benchmark として各コンポーネントの遅延特性を計測する。

> **注**: v107.8.0 はスタブ実装。`fav bench --sap --suite hardening` CLI オプションと
> P95/P99 計測アルゴリズム（vm.rs）は後続バージョンで本実装予定。
> 本バージョンでは `runes/sap-odata/bench_sap.fav` に 2 つの public stub 関数を実装する。

**テスト数**: 4,448（v107.7.0 実績）+ 2 = **4,450**

---

## Goals

1. `runes/sap-odata/bench_sap.fav` を新規作成する
   - `public fn bench_sap_run(suite_name: String) -> String`
   - `public fn bench_sap_report(result: String) -> String`
2. `fav/src/driver.rs` に `mod v107800_tests`（2 tests）を追加する
3. `CHANGELOG.md` に v107.8.0 エントリを追加する
4. 両ロードマップの v107.8.0 行を「完了」に更新する

---

## Syntax / API（スタブ実装）

```favnir
-- runes/sap-odata/bench_sap.fav

-- NOTE: v107.8.0 はスタブ実装。後続バージョンで `fav bench --sap --suite hardening` CLI オプションと
--       P95/P99 計測アルゴリズム（リトライ・タイムアウト・サーキットブレーカー考慮）に昇格予定。
public fn bench_sap_run(suite_name: String) -> String {
    "BenchResult(suite=" ++ suite_name ++ ")"
}

-- ベンチマーク結果を整形して返す（スタブ）
-- NOTE: v107.8.0 はスタブ実装。後続バージョンで P50/P95/P99 レポート生成に昇格予定。
public fn bench_sap_report(result: String) -> String {
    "report: " ++ result
}
```

ロードマップの最終形（後続バージョンで実装予定）:

```bash
$ fav bench --sap --suite hardening

SAP Hardening Benchmark
  BP fetch (5 retry, backoff):    p50=234ms  p95=890ms  p99=1.8s
  CircuitBreaker open trigger:     3.2s to open  (5 failures)
  ConnectionPool (10 conns, 50rps): avg=312ms  queue_wait=45ms
  RateLimiter (100rpm):            throttled=12/min  wait_avg=180ms
```

---

## Tests（mod v107800_tests）

```rust
#[cfg(test)]
mod v107800_tests {
    #[test]
    fn bench_sap_fav_has_bench_sap_run() {
        let src = include_str!("../../runes/sap-odata/bench_sap.fav");
        assert!(src.contains("bench_sap_run"), "bench_sap.fav must contain bench_sap_run");
    }

    #[test]
    fn bench_sap_fav_has_bench_sap_report() {
        let src = include_str!("../../runes/sap-odata/bench_sap.fav");
        assert!(src.contains("bench_sap_report"), "bench_sap.fav must contain bench_sap_report");
    }
}
```

---

## Error Codes

なし

---

## Success Criteria

- `runes/sap-odata/bench_sap.fav` に `bench_sap_run` / `bench_sap_report` が存在する
- `CHANGELOG.md` に `[v107.8.0]` エントリが存在する
- `cargo test v107800` が 2/2 PASS
- `cargo test -- --test-threads=1` で 4,450 passed, 0 failures
- `versions/current.md` が v107.8.0 を指していること
- `versions/roadmap/roadmap-v107.1-v108.0.md` の v107.8.0 行が「完了」であること
- `versions/roadmap/roadmap-v105.1-v110.0.md` の v107.8.0 行が「完了」であること
- `cargo clippy --locked -- -D warnings` が pass する
- `./target/debug/fav fmt --check self/compiler.fav` が pass する
- `./target/debug/fav fmt --check self/checker.fav` が pass する

---

## Files to Modify

| ファイル | 変更内容 |
|---|---|
| `runes/sap-odata/bench_sap.fav` | 新規作成（`bench_sap_run` / `bench_sap_report`） |
| `fav/src/driver.rs` | `mod v107800_tests` 追加（2 tests） |
| `CHANGELOG.md` | v107.8.0 エントリ追加 |
| `versions/current.md` | 最終更新・最新安定版・進行中バージョンを v107.8.0 に更新 |
| `versions/roadmap/roadmap-v107.1-v108.0.md` | v107.8.0 行を「完了」に更新、修正ファイル記述を更新 |
| `versions/roadmap/roadmap-v105.1-v110.0.md` | v107.8.0 行を「完了」に更新 |

> **注**: `fav bench --sap --suite hardening` CLI オプションの実装（`driver.rs`）は
> スタブ実装のため変更しない。P95/P99 計測アルゴリズムは後続バージョンで本実装予定。
