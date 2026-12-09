# v104.9.0 Tasks — コードフリーズ・最終確認

Date: 2026-09-10
Status: COMPLETE

---

## T0: 事前確認

- [x] `fav/Cargo.toml` の version が `104.0.0` であることを確認する
- [x] `fav/src/driver.rs` に `mod v104800_tests` が存在することを確認する
- [x] `cargo test -- --test-threads=1` で現在のベース数が 4386 であることを確認する
- [x] `versions/current.md` が v104.8.0 を指していることを確認する
- [x] `fav/tmp/hello.fav` が存在することを確認する

## T1: CHANGELOG 更新

- [x] `CHANGELOG.md` の先頭に v104.9.0 エントリを追加する

## T2: driver.rs に v104900_tests 追加

- [x] `#[cfg(test)]` を 1 つだけ付与する（二重記述しないこと）
- [x] `v104800_tests` の `#[cfg(test)]` 行の直前に挿入する
- [x] `// use super::* は不要（include_str! / std::fs のみ使用）` コメントを含める
- [x] `showcase_script_all_passed_exists`: `run-showcase.sh` が `"SAP Real-World Platform showcase: ALL PASSED"` を含む
- [x] `sap_doctor_nine_checks_documented`: `sap-real-world-platform.mdx` が `"9 項目"` を含む

## T3: テスト実行・確認

- [x] `cargo test v104900` で 2/2 PASS を確認する
- [x] `cargo test -- --test-threads=1` で 4388 passed, 0 failures を確認する

## T4: ロードマップ Status 更新

- [x] `versions/roadmap/roadmap-v104.1-v105.0.md` の v104.1.0 を「完了」に更新する
- [x] `versions/roadmap/roadmap-v104.1-v105.0.md` の v104.2.0 を「完了」に更新する
- [x] `versions/roadmap/roadmap-v104.1-v105.0.md` の v104.3.0 を「完了」に更新する
- [x] `versions/roadmap/roadmap-v104.1-v105.0.md` の v104.4.0 を「完了」に更新する
- [x] `versions/roadmap/roadmap-v104.1-v105.0.md` の v104.5.0 を「完了」に更新する
- [x] `versions/roadmap/roadmap-v104.1-v105.0.md` の v104.6.0 を「完了」に更新する
- [x] `versions/roadmap/roadmap-v104.1-v105.0.md` の v104.7.0 を「完了」に更新する
- [x] `versions/roadmap/roadmap-v104.1-v105.0.md` の v104.8.0 を「完了」に更新する

## T5: versions/current.md 更新

- [x] 最新安定版を v104.9.0 に更新する
- [x] 「進行中バージョン」欄を v104.9.0 に更新する
- [x] 「次に切る版」欄を v105.0.0 に更新する

## T6: 最終 CI チェック

- [x] `cargo clippy --locked -- -D warnings` が pass することを確認する（CI と同じフラグ）
- [x] `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- [x] `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する

---

## コードレビュー指摘と対応

### [MED] `showcase_script_all_passed_exists` が `read_to_string`（ランタイム）を使用
- **指摘**: `std::fs::read_to_string` はランタイム読み込みのためビルド時チェックにならない
- **対応**: `include_str!("../../infra/e2e-demo/favnir4-showcase/scripts/run-showcase.sh")` に変更

### [MED] v104.9.0 の Status が「未着手」のまま
- **指摘**: `roadmap-v104.1-v105.0.md` の v104.9.0 行が「未着手」のまま残っていた
- **対応**: 「完了」に更新

---

## 完了条件

- `cargo test v104900` が 2/2 PASS ✓
- `cargo test -- --test-threads=1` で 4388 passed, 0 failures ✓
- `CHANGELOG.md` に v104.9.0 エントリが存在する ✓
- `roadmap-v104.1-v105.0.md` の v104.1.0〜v104.8.0 がすべて「完了」 ✓
- `versions/current.md` が v104.9.0 を指している ✓
