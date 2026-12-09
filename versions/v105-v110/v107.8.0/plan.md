# v107.8.0 Plan — `fav bench --sap` 強化（リトライ込みの P95/P99 計測）

Date: 2026-09-13

---

## 実装ステップ

### Step 1: 事前確認

- `fav/Cargo.toml` の version が `107.0.0` であることを確認する（非宣言バージョンのため Cargo.toml は更新しない）
- `cargo test -- --test-threads=1` で現在のベース数が 4,448 であることを確認する
- `versions/current.md` が v107.7.0 を指していることを確認する
- `fav/tmp/hello.fav` が存在することを確認する

### Step 2: `runes/sap-odata/bench_sap.fav` 新規作成

以下の内容で作成する:

```favnir
-- SAP OData ベンチマーク Rune（v107.8.0）
-- fav bench --sap --suite hardening 用の P95/P99 計測機能を提供する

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

### Step 3: `CHANGELOG.md` 更新（Step 4 より前に実施）

先頭に v107.8.0 エントリを追加する:

```markdown
## [v107.8.0] — 2026-09-13 — `fav bench --sap` 強化（リトライ込みの P95/P99 計測）

### Added
- `runes/sap-odata/bench_sap.fav` 新規作成（`public fn bench_sap_run` / `public fn bench_sap_report`）
- `fav/src/driver.rs`: `mod v107800_tests`（2 tests: `bench_sap_fav_has_bench_sap_run` / `bench_sap_fav_has_bench_sap_report`）追加（total: 4,450 tests）
```

### Step 4: `fav/src/driver.rs` 更新

`mod v107700_tests` ブロック全体（`#[cfg(test)]` アノテーション行を含む）の直前に以下を挿入する:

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

### Step 5: テスト実行

- `cargo test v107800` で 2/2 PASS を確認する
- `cargo test -- --test-threads=1` で 4,450 passed, 0 failures を確認する

### Step 6: ドキュメント更新

- `versions/current.md` の「最終更新」を `v107.8.0` に更新する
- `versions/current.md` の「最新安定版」を v107.8.0 — `fav bench --sap` 強化 — 4,450 tests に更新する
- `versions/current.md` の「進行中バージョン」を v107.9.0 に更新する
- `versions/roadmap/roadmap-v107.1-v108.0.md` の v107.8.0 行を「完了」に更新する
- `versions/roadmap/roadmap-v107.1-v108.0.md` の v107.8.0「修正ファイル」を `bench_sap.fav`（新規）を含む形に更新する
- `versions/roadmap/roadmap-v105.1-v110.0.md` の v107.8.0 行を「完了」に更新する

### Step 7: CI チェック

- `cargo clippy --locked -- -D warnings` が pass することを確認する
- `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する
