# v104.4.0 Tasks — `fav infer --from sap-mock`

Date: 2026-09-10
Status: COMPLETE

---

## T0: 事前確認

- [x] `fav/Cargo.toml` の version が `104.0.0` であることを確認する（v104.x.0 はバージョンバンプ不要）
- [x] `fav/src/driver.rs` に `mod v104300_tests` が存在することを確認する
- [x] `fav/src/driver.rs` に `write_infer_output` が存在することを確認する
- [x] `infra/e2e-demo/sap-odata/mock/db.json` が存在し `BusinessPartnerCollection` キーを含むことを確認する
- [x] `fav/tmp/hello.fav` が存在することを確認する

## T1: driver.rs に cmd_infer_sap_mock_str / cmd_infer_sap_mock を追加

- [x] `cmd_infer_sap` の直後に `cmd_infer_sap_mock_str(file, entity) -> String` を追加する
- [x] JSON パース: `serde_json::from_str::<serde_json::Value>` を使用する
- [x] エンティティ検索: `entity + "Collection"` キー → `entity` キー → 最初の配列値の順で検索する
- [x] 型マッピング: `String` → `String`、Number → `Int`/`Float`、Bool → `Bool`、Null → `String?`
- [x] 出力フォーマット: `type {entity}Inferred = { ... }` 形式
- [x] `cmd_infer_sap_mock(file, entity, out_path)` を追加し `cmd_infer_sap_mock_str` を呼ぶ

## T2: main.rs に --file 引数と --from sap-mock 分岐を追加

- [x] `Some("infer")` ループに `"--file"` アームを追加する（`path_arg` にマップ）
- [x] `--from sap` 分岐の直前に `--from sap-mock` 分岐を追加する
- [x] `--from sap-mock` では `path_arg`（`--file`）と `table_name`（`--entity`）を使用する
- [x] `--file` 未指定時はエラーメッセージを出力して exit する

## T3: CHANGELOG 更新

- [x] `CHANGELOG.md` の先頭に v104.4.0 エントリを追加する

## T4: driver.rs に v104400_tests 追加

- [x] `#[cfg(test)]` を 1 つだけ付与する（二重記述しないこと）
- [x] `v104300_tests` の `#[cfg(test)]` 行の直前に挿入する
- [x] `use super::*;` を追加する
- [x] `infer_sap_mock_generates_type`: `cmd_infer_sap_mock_str` の出力が `"BusinessPartnerInferred"` を含む
- [x] `infer_sap_mock_fields_in_output`: 出力が `"BusinessPartner:"` を含む
- [x] テストパス: `"../infra/e2e-demo/sap-odata/mock/db.json"`（CWD = `fav/`）

## T5: テスト実行・確認

- [x] `cargo test v104400` で 2/2 PASS を確認する
- [x] `cargo test -- --test-threads=1` で 4378 passed, 0 failures を確認する

## T6: versions/current.md 更新

- [x] 最新安定版を v104.4.0 に更新する

## T7: 最終 CI チェック

- [x] `cargo clippy --locked -- -D warnings` が pass することを確認する（CI と同じフラグ）
- [x] `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- [x] `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する

---

## コードレビュー指摘と対応

### [LOW] cmd_infer_sap_mock の stderr 出力に "Source:" 行が欠落
- **指摘**: spec のコマンド仕様に "  Source: {file_name} ({count} records)" の stderr 出力が定義されているが、実装では省略されていた
- **対応**: `cmd_infer_sap_mock` 内で生成コメント行 2 行目（`// Source: ...`）から Source 行を抽出して eprintln する修正を適用

---

## 完了条件

- `cargo test v104400` が 2/2 PASS
- `cargo test -- --test-threads=1` で 4378 passed, 0 failures
- `CHANGELOG.md` に v104.4.0 エントリが存在する
- `versions/current.md` が v104.4.0 を指している
