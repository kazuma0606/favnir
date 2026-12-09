# v105.8.0 Tasks — SAP メトリクス収集

Date: 2026-09-12
Status: COMPLETE

---

## T0: 事前確認

- [x] `fav/Cargo.toml` の version が `105.0.0` であることを確認する
- [x] `fav/src/driver.rs` に `mod v105700_tests` が存在することを確認する
- [x] `cargo test -- --test-threads=1` で現在のベース数が 4,406 であることを確認する
- [x] `versions/current.md` が v105.7.0 を指していることを確認する
- [x] `fav/tmp/hello.fav` が存在することを確認する
- [x] `runes/sap-odata/retry.fav` が存在することを確認する（v105.7.0 完了済み）

## T1: `runes/sap-odata/metrics.fav` 新規作成

- [x] `runes/sap-odata/metrics.fav` を新規作成する
- [x] ファイルヘッダーコメントを付ける（SAP OData メトリクス収集 Rune、v105.8.0）
- [x] `public fn metrics_tracked(path: String, label: String) -> Result<String, String>` を実装する
- [x] `metrics_tracked` のスタブ本体は `Result.ok("metrics_tracked: " ++ path ++ " (label=" ++ label ++ ")")` を返す
- [x] `metrics_tracked` にスタブである旨の `-- NOTE:` コメントを付ける
- [x] `public fn metrics_observe_summary(label: String) -> String` を実装する（ロードマップ +2 テスト要件に対応）
- [x] `metrics_observe_summary` のスタブ本体は `"observe_summary: " ++ label ++ " calls=0 avg=0ms errors=0"` を返す
- [x] `metrics_observe_summary` にスタブである旨の `-- NOTE:` コメントを付ける
- [x] 関数名に `metrics_` プレフィックスを付ける（`batch_*` / `session_*` / `retry_*` 規約と同様）

## T2: CHANGELOG + `versions/current.md` 更新

- [x] `CHANGELOG.md` の先頭に v105.8.0 エントリを追加する
- [x] Added: `runes/sap-odata/metrics.fav` 新規作成（`metrics_tracked` / `metrics_observe_summary`）を含む
- [x] Added: テスト総数（4,408）を明記する
- [x] `versions/current.md` の進行中バージョン欄を v105.8.0 に更新する

## T3: `driver.rs` に `mod v105800_tests` 追加

- [x] `#[cfg(test)]` を 1 つだけ付与する（二重記述しないこと）
- [x] `mod v105700_tests` の `#[cfg(test)]` 行の直前に挿入する
- [x] `metrics_fav_has_metrics_tracked`: `include_str!("../../runes/sap-odata/metrics.fav")` に `"public fn metrics_tracked"` が含まれる
- [x] `metrics_fav_has_observe_summary`: `include_str!("../../runes/sap-odata/metrics.fav")` に `"public fn metrics_observe_summary"` が含まれる
- [x] `use super::*` は不要（`include_str!` のみ使用）

## T4: テスト実行・確認

- [x] `cargo test v105800` で 2/2 PASS を確認する
- [x] `cargo test -- --test-threads=1` で 4,408 passed, 0 failures を確認する
- [x] `cargo test -- --test-threads=8` で 4,408 passed, 0 failures を確認する（並列テスト対応確認）

## T5: 最終 CI チェック

- [x] `cargo clippy --locked -- -D warnings` が pass することを確認する（CI と同じフラグ）
- [x] `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- [x] `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する

---

## コードレビュー指摘と対応

- spec-reviewer [HIGH]: ロードマップ `tracked` vs `metrics_tracked` 不一致 → ロードマップ修正済み
- spec-reviewer [HIGH]: `fav observe --sap` スコープが spec に不明確 → 「v105.8.0 スコープには含まない」を spec に明記
- spec-reviewer [MED]: plan.md Step 1 に v105.7.0 完了前提が未明示 → 追記済み
- spec-reviewer [MED]: spec 成功条件に CHANGELOG 確認が欠落 → 追記済み
- 実装時: ロードマップ +2 テスト要件に対し spec が 1 テストのみ記述 → `metrics_observe_summary` 関数追加で 2 テスト体制に修正（4407→4408）
- code-reviewer [MED]: `metrics_observe_summary` が spec の Goals / API 定義 / Success Criteria に未記載 → spec.md を全箇所で 2 関数・2 テストに更新
- code-reviewer [MED]: spec の Success Criteria が `1/1 PASS` のまま → `2/2 PASS` に修正
- code-reviewer [LOW]: `metrics_observe_summary` の NOTE コメントに戻り型変更予定が未記載 → `metrics.fav` と spec.md に「戻り型も SummaryRecord 等の構造型に変更予定」を追記

---

## 完了条件

- `cargo test v105800` が 2/2 PASS ✓
- `cargo test -- --test-threads=1` で 4,408 passed, 0 failures ✓
- `CHANGELOG.md` に v105.8.0 エントリが存在する ✓
- `runes/sap-odata/metrics.fav` が存在し `public fn metrics_tracked` を含む ✓
- `versions/current.md` が v105.8.0 を指していること ✓
