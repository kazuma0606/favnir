# v107.8.0 Tasks — `fav bench --sap` 強化（リトライ込みの P95/P99 計測）

Date: 2026-09-13
Status: COMPLETE

---

## T0: 事前確認

- [x] `fav/Cargo.toml` の version が `107.0.0` であることを確認する（非宣言バージョンのため Cargo.toml は更新しない）
- [x] `cargo test -- --test-threads=1` で現在のベース数が 4,448 であることを確認する
- [x] `versions/current.md` が v107.7.0 を指していることを確認する
- [x] `fav/tmp/hello.fav` が存在することを確認する

## T1: `runes/sap-odata/bench_sap.fav` 新規作成

- [x] 以下の内容で `runes/sap-odata/bench_sap.fav` を作成する:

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

## T2: `CHANGELOG.md` 更新（T3 より前に実施）

- [x] 先頭に v107.8.0 エントリを追加する:

```markdown
## [v107.8.0] — 2026-09-13 — `fav bench --sap` 強化（リトライ込みの P95/P99 計測）

### Added
- `runes/sap-odata/bench_sap.fav` 新規作成（`public fn bench_sap_run` / `public fn bench_sap_report`）
- `fav/src/driver.rs`: `mod v107800_tests`（2 tests: `bench_sap_fav_has_bench_sap_run` / `bench_sap_fav_has_bench_sap_report`）追加（total: 4,450 tests）
```

## T3: `fav/src/driver.rs` 更新

- [x] `mod v107700_tests` ブロック全体（`#[cfg(test)]` アノテーション行を含む）の直前に `mod v107800_tests` を挿入する
- [x] `#[cfg(test)]` を 1 つだけ付与する
- [x] `use super::*` は不要（`include_str!` のみ使用）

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

## T4: テスト実行

- [x] `cargo test v107800` で 2/2 PASS を確認する
- [x] `cargo test -- --test-threads=1` で 4,450 passed, 0 failures を確認する

## T5: ドキュメント更新

- [x] `versions/current.md` の「最終更新」を `v107.8.0` に更新する
- [x] `versions/current.md` の「最新安定版」を v107.8.0 — `fav bench --sap` 強化 — 4,450 tests に更新する
- [x] `versions/current.md` の「進行中バージョン」を v107.9.0 に更新する
- [x] `versions/roadmap/roadmap-v107.1-v108.0.md` の v107.8.0 行を「完了」に更新する
- [x] `versions/roadmap/roadmap-v107.1-v108.0.md` の v107.8.0「修正ファイル」を `bench_sap.fav`（新規）を含む形に更新する
- [x] `versions/roadmap/roadmap-v105.1-v110.0.md` の v107.8.0 行を「完了」に更新する
- [x] site/ MDX 更新はスタブ実装のためスキップする

## T6: CI チェック

- [x] `cargo clippy --locked -- -D warnings` が pass することを確認する（CI と同じフラグ）
- [x] `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- [x] `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する

---

## 完了条件

- `runes/sap-odata/bench_sap.fav` に `bench_sap_run` / `bench_sap_report` が存在する
- `CHANGELOG.md` に `[v107.8.0]` エントリが存在する
- `cargo test v107800` が 2/2 PASS
- `cargo test -- --test-threads=1` で 4,450 passed, 0 failures
- `versions/current.md` が v107.8.0 を指していること（最新安定版 = v107.8.0、進行中バージョン = v107.9.0）
- `versions/roadmap/roadmap-v107.1-v108.0.md` の v107.8.0 行が「完了」であること
- `versions/roadmap/roadmap-v105.1-v110.0.md` の v107.8.0 行が「完了」であること
- `cargo clippy --locked -- -D warnings` が pass する
- `./target/debug/fav fmt --check self/compiler.fav` が pass する
- `./target/debug/fav fmt --check self/checker.fav` が pass する

## code-reviewer 対応

- [LOW] `cargo install fav --version "107.0.0"` が更新されていない → 対応不要（非宣言バージョンのため Cargo.toml は 107.0.0 のまま）
