# v105.4.0 Tasks — マルチシステム接続

Date: 2026-09-12
Status: COMPLETE

---

## T0: 事前確認

- [x] `fav/Cargo.toml` の version が `105.0.0` であることを確認する
- [x] `fav/src/driver.rs` に `mod v105300_tests` が存在することを確認する
- [x] `cargo test -- --test-threads=1` で現在のベース数が 4,398 であることを確認する
- [x] `versions/current.md` が v105.3.0 を指していることを確認する
- [x] `fav/tmp/hello.fav` が存在することを確認する
- [x] `runes/sap-odata/sap_odata.fav` が存在することを確認する

## T1: `runes/sap-odata/sap_odata.fav` に `sap_system` 追加

- [x] `sap_odata.fav` のファイル末尾に `public fn sap_system(sap_client: String, system_name: String) -> String` を追加する
- [x] スタブ本体は `sap_client ++ "?system=" ++ system_name` を返す
- [x] スタブである旨の `-- NOTE:` コメントを付ける（後続バージョンで fav.toml `[sap.systems.*]` 読み込みに昇格予定）
- [x] 引数型には `String` を使用する（`List<T>` は不要）

## T2: CHANGELOG + `versions/current.md` 更新

- [x] `CHANGELOG.md` の先頭に v105.4.0 エントリを追加する
- [x] Added: `runes/sap-odata/sap_odata.fav` に `public fn sap_system` 追加を含む
- [x] Added: テスト総数（4,400）を明記する
- [x] `versions/current.md` の進行中バージョン欄を v105.4.0 に更新する

## T3: `driver.rs` に `mod v105400_tests` 追加

- [x] `#[cfg(test)]` を 1 つだけ付与する（二重記述しないこと）
- [x] `mod v105300_tests` の `#[cfg(test)]` 行の直前に挿入する
- [x] `sap_odata_fav_has_sap_system`: `include_str!("../../runes/sap-odata/sap_odata.fav")` に `"public fn sap_system"` が含まれる
- [x] `sap_odata_fav_exists`: `include_str!("../../runes/sap-odata/sap_odata.fav")` に `"SapConfig"` が含まれる（ファイルが正しい sap_odata.fav であることを固有型名で確認）
- [x] `use super::*` は不要（`include_str!` のみ使用）

## T4: テスト実行・確認

- [x] `cargo test v105400` で 2/2 PASS を確認する
- [x] `cargo test -- --test-threads=1` で 4,400 passed, 0 failures を確認する
- [x] `cargo test -- --test-threads=8` で 4,400 passed, 0 failures を確認する（並列テスト対応確認）

## T5: 最終 CI チェック

- [x] `cargo clippy --locked -- -D warnings` が pass することを確認する（CI と同じフラグ）
- [x] `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- [x] `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する

---

## コードレビュー指摘と対応

- [LOW] `sap_odata.fav`: `sap_system` に `-- TODO(v105.x):` を追記（本実装で戻り値型が String → SapConfig 相当に変わる可能性を明示）
- [LOW] `driver.rs`: テスト名 `sap_odata_fav_exists` → `sap_odata_fav_has_sap_config` にリネーム（命名と実装内容の不一致を解消）

---

## 完了条件

- `cargo test v105400` が 2/2 PASS ✓
- `cargo test -- --test-threads=1` で 4,400 passed, 0 failures ✓
- `CHANGELOG.md` に v105.4.0 エントリが存在する ✓
- `runes/sap-odata/sap_odata.fav` に `public fn sap_system` が含まれる ✓
- `versions/current.md` が v105.4.0 を指していること ✓
