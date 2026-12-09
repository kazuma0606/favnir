# v104.3.0 Tasks — `fav doctor --sap`

Date: 2026-09-10
Status: COMPLETE

---

## T0: 事前確認

- [x] `fav/Cargo.toml` の version が `104.0.0` であることを確認する
- [x] `fav/src/driver.rs` に `mod v104200_tests` が存在することを確認する
- [x] `fav/src/driver.rs` に `DoctorCheck` / `DoctorStatus` / `cmd_doctor_collect` が存在することを確認する
- [x] `fav/src/main.rs` の `Some("doctor")` アーム（行 1844 付近）の現状を確認する
- [x] `runes/sap-odata/client.fav` が存在することを確認する
- [x] `runes/sap-odata/csrf.fav` が存在することを確認する
- [x] `fav/tmp/hello.fav` が存在することを確認する

## T1: driver.rs に cmd_doctor_sap_run / cmd_doctor_sap_collect を追加

- [x] `cmd_doctor_sap_run()` を `cmd_doctor_run()` の直後に追加する
- [x] チェック 1: `fav.toml [sap]` セクション存在確認（`read_to_string("fav.toml")`）
- [x] チェック 2: `SAP_BASE_URL` 環境変数確認（`std::env::var`）
- [x] チェック 3: `Http.get_with_headers` を `include_str!("backend/vm.rs")` で確認
- [x] チェック 4: `Base64.encode` を `include_str!("backend/vm.rs")` で確認（`"Base64"` を含む）
- [x] チェック 5: `../runes/sap-odata/client.fav` 存在確認
- [x] チェック 6: `../runes/sap-odata/csrf.fav` 存在確認
- [x] チェック 7: `../infra/e2e-demo/sap-odata/mock/db.json` 存在確認
- [x] チェック 8: `../infra/e2e-demo/sap-odata/docker-compose.yml` に `json-server` が含まれる確認
- [x] チェック 9: sap ping（常に `DoctorStatus::Warn`、ネットワーク接続なし）
- [x] `cmd_doctor_sap_collect()` を追加する（`"SAP Doctor Check\n\n"` + 既存 `cmd_doctor_collect` を呼ぶ）
- [x] 合計 9 チェックを返す

## T2: main.rs の Some("doctor") アームを更新

- [x] `Some("doctor")` アームに `--sap` フラグ判定を追加する
- [x] `--sap` が指定された場合: `cmd_doctor_sap_run()` + `cmd_doctor_sap_collect()` を呼ぶ
- [x] `--sap` が未指定の場合: 既存の `cmd_doctor_run()` + `cmd_doctor_collect()` を呼ぶ（変更なし）

## T3: CHANGELOG 更新

- [x] `CHANGELOG.md` の先頭に v104.3.0 エントリを追加する

## T4: driver.rs に v104300_tests 追加

- [x] `#[cfg(test)]` を 1 つだけ付与する（二重記述なし）
- [x] `v104200_tests` の `#[cfg(test)]` 行の直前に `v104300_tests` ブロックを挿入する
- [x] `use super::*;` を追加する
- [x] `doctor_sap_run_returns_checks` テストを実装する（`checks.len() == 9`）
- [x] `doctor_sap_collect_has_header` テストを実装する（`.contains("SAP Doctor Check")`）

## T5: テスト実行・確認

- [x] `cargo test v104300` で 2/2 PASS を確認する
- [x] `cargo test -- --test-threads=1` で 4376 passed, 0 failures を確認する

## T6: versions/current.md 更新

- [x] 最新安定版を v104.3.0 に更新する

## T7: 最終 CI チェック

- [x] `cargo clippy --locked -- -D warnings` が pass することを確認する（CI と同じフラグ）
- [x] `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- [x] `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する

---

## コードレビュー指摘と対応

- spec-reviewer [MED] plan.md Step 1 に「バージョンバンプ不要」注釈欠如 → 追記済み
- spec-reviewer [LOW] チェック 9 の label/detail フォーマット検証不足 → spec.md に明記済み
- code-reviewer [LOW] `base_url.clone()` 過剰クローン → `.clone()` を削除しムーブに変更

---

## 完了条件

- [x] `fav doctor --sap` が 9 件チェック結果を出力する
- [x] `cargo test v104300` が 2/2 PASS
- [x] `cargo test -- --test-threads=1` で 4376 passed, 0 failures
- [x] `CHANGELOG.md` に v104.3.0 エントリが存在する
- [x] `versions/current.md` が v104.3.0 を指している
