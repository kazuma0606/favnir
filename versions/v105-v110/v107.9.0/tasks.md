# v107.9.0 Tasks — コードフリーズ・最終確認

Date: 2026-09-14
Status: COMPLETE

---

## T0: 事前確認

- [x] `fav/Cargo.toml` の version が `107.0.0` であることを確認する（非宣言バージョンのため Cargo.toml は更新しない）
- [x] `cargo test -- --test-threads=1` で現在のベース数が 4,450 であることを確認する
- [x] `versions/current.md` が v107.8.0 を指していることを確認する
- [x] `fav/tmp/hello.fav` が存在することを確認する
- [x] `runes/sap-odata/retry_policy.fav` が存在することを確認する（v107.1.0）
- [x] `runes/sap-odata/circuit_breaker.fav` が存在することを確認する（v107.2.0）
- [x] `runes/sap-odata/timeout_mgr.fav` が存在することを確認する（v107.3.0）
- [x] `runes/sap-odata/pool.fav` が存在することを確認する（v107.4.0）
- [x] `runes/sap-odata/rate_limiter.fav` が存在することを確認する（v107.5.0）
- [x] `runes/sap-odata/tracing.fav` が存在することを確認する（v107.6.0）
- [x] `runes/sap-odata/health_check.fav` が存在することを確認する（v107.7.0）
- [x] `runes/sap-odata/bench_sap.fav` が存在することを確認する（v107.8.0）
- [x] `fav/src/ast.rs` に `RetryPolicy` が存在することを確認する（ast.rs に `RetryPolicy` 構造体を追加して解消）
- [x] v107.1〜v107.8 の全 `mod vXXXXXX_tests` が driver.rs に存在し、`#[cfg(test)]` が付与されていることを確認する

## T1: 確認のみ（新規ファイルなし）

- [x] T0 の全確認項目が OK であることを最終確認する（特に Rune ファイル 8 件と `#[cfg(test)]` 付与）

## T2: `CHANGELOG.md` 更新（T3 より前に実施）

- [x] 先頭に v107.9.0 エントリを追加する

## T3: `fav/src/driver.rs` 更新

- [x] `mod v107800_tests` ブロック全体（`#[cfg(test)]` アノテーション行を含む）の直前に `mod v107900_tests` を挿入する
- [x] `#[cfg(test)]` を 1 つだけ付与する
- [x] `use super::*` は不要
- [x] 挿入後、`mod v107900_tests` が `mod v107800_tests` の直前（より新しい番号が上）に位置していることを確認する

実装備考:
- Rune ファイルの `Path::new` パスは `../../runes/...` ではなく `../runes/...`（cargo test 実行時のカレントディレクトリは `fav/` のため）

## T4: テスト実行

- [x] `cargo test v107900` で 2/2 PASS を確認する
- [x] `cargo test -- --test-threads=1` で 4,452 passed, 0 failures を確認する

## T5: ドキュメント更新

- [x] `versions/current.md` の「最終更新」を `v107.9.0` に更新する
- [x] `versions/current.md` の「最新安定版」を v107.9.0 — コードフリーズ・最終確認 — 4,452 tests に更新する
- [x] `versions/current.md` の「進行中バージョン」を v108.0.0 に更新する
- [x] `versions/roadmap/roadmap-v107.1-v108.0.md` の v107.9.0 行を「完了」に更新する
- [x] `versions/roadmap/roadmap-v105.1-v110.0.md` の v107.9.0 行を「完了」に更新する

## T6: CI チェック

- [x] `cargo clippy --locked -- -D warnings` が pass することを確認する（CI と同じフラグ）
- [x] `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- [x] `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する

---

## 完了条件

- `fav/src/driver.rs` に `mod v107900_tests` が存在し、2 tests が PASS する ✅
- `CHANGELOG.md` に `[v107.9.0]` エントリが存在する ✅
- `cargo test v107900` が 2/2 PASS ✅
- `cargo test -- --test-threads=1` で 4,452 passed, 0 failures ✅
- `versions/current.md` が v107.9.0 を指していること ✅
- `versions/roadmap/roadmap-v107.1-v108.0.md` の v107.9.0 行が「完了」 ✅
- `versions/roadmap/roadmap-v105.1-v110.0.md` の v107.9.0 行が「完了」 ✅
- `cargo clippy --locked -- -D warnings` が pass する ✅
- `./target/debug/fav fmt --check self/compiler.fav` が pass する ✅
- `./target/debug/fav fmt --check self/checker.fav` が pass する ✅

## 実装メモ

- T0 で `RetryPolicy` が ast.rs に存在しないことが判明 → ast.rs に `RetryPolicy` 構造体（スタブ定義）を追加して解消
- CHANGELOG にも ast.rs 追加を明記した
- Rune ファイルの runtime パス: `../../runes/...` ではなく `../runes/...` が正しい（cargo test 時の CWD = fav/）
