# v106.5.0 Spec — `par with timeout`（タイムアウト付き並列ステージ）

Date: 2026-09-13
Status: 計画中

---

## Background

v106.4.0 で `fold`/`window` パイプライン演算子スタブ（`pipeline.fav`）を追加した。
v106.5.0 では Language Power 2.0 スプリントの第 5 弾として、タイムアウト付き並列ステージ実行を提供する `par_timeout.fav` Rune を追加する。

将来的には `ast.rs`/`parser.rs` に `par ... with timeout` 構文を追加し、`vm.rs` でタイムアウト付き並列実行を実装するが、v106.5.0 は Rune 関数レベルのスタブ実装とし、後続バージョンで言語・VM レベルに昇格させる。

---

## Goals

1. `runes/sap-odata/par_timeout.fav` を新規作成する
2. `public fn par_timeout_run` — 並列実行対象ステージ名・タイムアウト時間を受け取るスタブ
3. `public fn par_timeout_merge` — タイムアウト結果をマージするスタブ
4. `fav/src/driver.rs` に `mod v106500_tests`（2 tests）を追加する

---

## API 例

```favnir
-- par_timeout.fav（v106.5.0 スタブ実装）

-- NOTE: v106.5.0 はスタブ実装。後続バージョンで `par ... with timeout` 構文（ast.rs/parser.rs 拡張）と
--       vm.rs のタイムアウト付き並列実行に昇格予定。
public fn par_timeout_run(stages: String, timeout_ms: Int) -> Result<String, String> {
    Result.ok("par_run(" ++ stages ++ ", timeout=" ++ Int.to_string(timeout_ms) ++ "ms)")
}

-- NOTE: v106.5.0 はスタブ実装。後続バージョンでタイムアウトしたステージの結果を None として
--       残りの結果でマージする実装に昇格予定。
public fn par_timeout_merge(results: String) -> String {
    "merged: " ++ results
}
```

将来の `par with timeout` 構文（後続バージョン実装予定）:

```favnir
pipeline FetchMultipleWithTimeout =
  par [FetchBP, FetchOrders, FetchMaterials] with timeout 5000ms
  |> MergeResults
```

---

## Error Codes

なし（v106.5.0 はスタブ実装のためエラーコード不要）

---

## Success Criteria

- `runes/sap-odata/par_timeout.fav` に `public fn par_timeout_run` が存在する
- `runes/sap-odata/par_timeout.fav` に `public fn par_timeout_merge` が存在する
- `cargo test v106500` が 2/2 PASS
- `cargo test -- --test-threads=1` で 4,424 passed, 0 failures
- `CHANGELOG.md` に v106.5.0 エントリが存在する
- `versions/current.md` が v106.5.0 を指していること
- `roadmap-v106.1-v107.0.md` の v106.5.0 行が「完了」であること
- `roadmap-v105.1-v110.0.md` の v106.5.0 行が「完了」であること
- `cargo clippy --locked -- -D warnings` が pass する
- `./target/debug/fav fmt --check self/compiler.fav` が pass する
- `./target/debug/fav fmt --check self/checker.fav` が pass する

---

## Files to Modify

| ファイル | 変更内容 |
|---|---|
| `runes/sap-odata/par_timeout.fav` | 新規作成（`par_timeout_run` / `par_timeout_merge`） |
| `fav/src/driver.rs` | `mod v106500_tests` 追加（2 tests） |
| `CHANGELOG.md` | v106.5.0 エントリ追加 |
| `versions/current.md` | 最終更新・最新安定版・進行中バージョンを v106.5.0 に更新 |
| `versions/roadmap/roadmap-v106.1-v107.0.md` | v106.5.0 行を「完了」に更新 |
| `versions/roadmap/roadmap-v105.1-v110.0.md` | v106.5.0 行を「完了」に更新 |

> **注**: `fav/src/ast.rs` / `fav/src/frontend/parser.rs` への `par with timeout` 構文追加、および `fav/src/backend/vm.rs` へのタイムアウト付き並列実行実装は後続バージョンに先送り。v106.5.0 は Rune スタブとして先行提供する。
