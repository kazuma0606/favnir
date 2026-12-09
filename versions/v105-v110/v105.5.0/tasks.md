# v105.5.0 Tasks — マルチテナント対応

Date: 2026-09-12
Status: COMPLETE

---

## T0: 事前確認

- [x] `fav/Cargo.toml` の version が `105.0.0` であることを確認する
- [x] `fav/src/driver.rs` に `mod v105400_tests` が存在することを確認する
- [x] `cargo test -- --test-threads=1` で現在のベース数が 4,400 であることを確認する
- [x] `versions/current.md` が v105.4.0 を指していることを確認する
- [x] `fav/tmp/hello.fav` が存在することを確認する
- [x] `runes/sap-odata/sap_odata.fav` に `public fn sap_system` が存在することを確認する（v105.4.0 完了済み）

## T1: `runes/sap-odata/sap_odata.fav` に `sap_tenant_client_code` / `sap_with_client` 追加

- [x] `sap_system` 関数の後に `public fn sap_tenant_client_code(tenant_id: String) -> String` を追加する
- [x] `sap_tenant_client_code` のスタブ本体は `"100"` を返す（代表的な SAP クライアントコード）
- [x] `sap_tenant_client_code` にスタブである旨の `-- NOTE:` コメントを付ける
- [x] `public fn sap_with_client(sap_client: String, client_code: String) -> String` を追加する
- [x] `sap_with_client` のスタブ本体は `sap_client ++ "?sap-client=" ++ client_code` を返す
- [x] `sap_with_client` にスタブである旨の `-- NOTE:` コメントを付ける

## T2: CHANGELOG + `versions/current.md` 更新

- [x] `CHANGELOG.md` の先頭に v105.5.0 エントリを追加する
- [x] Added: `sap_tenant_client_code` / `sap_with_client` 追加を含む
- [x] Added: テスト総数（4,402）を明記する
- [x] `versions/current.md` の進行中バージョン欄を v105.5.0 に更新する

## T3: `driver.rs` に `mod v105500_tests` 追加

- [x] `#[cfg(test)]` を 1 つだけ付与する（二重記述しないこと）
- [x] `mod v105400_tests` の `#[cfg(test)]` 行の直前に挿入する
- [x] `sap_odata_fav_has_sap_with_client`: `include_str!("../../runes/sap-odata/sap_odata.fav")` に `"public fn sap_with_client"` が含まれる
- [x] `sap_odata_fav_has_tenant_client_code`: `include_str!("../../runes/sap-odata/sap_odata.fav")` に `"public fn sap_tenant_client_code"` が含まれる
- [x] `use super::*` は不要（`include_str!` のみ使用）

## T4: テスト実行・確認

- [x] `cargo test v105500` で 2/2 PASS を確認する
- [x] `cargo test -- --test-threads=1` で 4,402 passed, 0 failures を確認する
- [x] `cargo test -- --test-threads=8` で 4,402 passed, 0 failures を確認する（並列テスト対応確認）

## T5: 最終 CI チェック

- [x] `cargo clippy --locked -- -D warnings` が pass することを確認する（CI と同じフラグ）
- [x] `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- [x] `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する

---

## コードレビュー指摘と対応

- [MED] `sap_odata.fav`: `sap_with_client` の NOTE コメントが「ヘッダー注入」と記述していたが、スタブ本体は URL 文字列返却。「URL 文字列はスタブ用の仮表現。後続バージョンで SapConfig を返す実装に昇格予定」に修正し、矛盾を解消。

---

## 完了条件

- `cargo test v105500` が 2/2 PASS ✓
- `cargo test -- --test-threads=1` で 4,402 passed, 0 failures ✓
- `CHANGELOG.md` に v105.5.0 エントリが存在する ✓
- `runes/sap-odata/sap_odata.fav` に `public fn sap_tenant_client_code` と `public fn sap_with_client` が含まれる ✓
- `versions/current.md` が v105.5.0 を指していること ✓
