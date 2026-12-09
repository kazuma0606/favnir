# v105.6.0 Tasks — SAP セッション管理

Date: 2026-09-12
Status: COMPLETE

---

## T0: 事前確認

- [x] `fav/Cargo.toml` の version が `105.0.0` であることを確認する
- [x] `fav/src/driver.rs` に `mod v105500_tests` が存在することを確認する
- [x] `cargo test -- --test-threads=1` で現在のベース数が 4,402 であることを確認する
- [x] `versions/current.md` が v105.5.0 を指していることを確認する
- [x] `fav/tmp/hello.fav` が存在することを確認する
- [x] `runes/sap-odata/sap_odata.fav` に `public fn sap_with_client` が存在することを確認する（v105.5.0 完了済み）

## T1: `runes/sap-odata/session.fav` 新規作成

- [x] `runes/sap-odata/session.fav` を新規作成する
- [x] ファイルヘッダーコメントを付ける（SAP OData セッション管理 Rune、v105.6.0）
- [x] `public fn session_create(sap_client: String, ttl_seconds: Int) -> String` を実装する
- [x] `session_create` のスタブ本体は `sap_client ++ "?session&ttl=" ++ Int.to_string(ttl_seconds)` を返す
- [x] `session_create` にスタブである旨の `-- NOTE:` コメントを付ける
- [x] `public fn session_get(session: String, path: String) -> Result<String, String>` を実装する
- [x] `session_get` のスタブ本体は `Result.ok("session_get: " ++ path)` を返す
- [x] `session_get` にスタブである旨の `-- NOTE:` コメントを付ける
- [x] 関数名に `session_` プレフィックスを付ける（`batch.fav` の `batch_*` 規約と同様）

## T2: CHANGELOG + `versions/current.md` 更新

- [x] `CHANGELOG.md` の先頭に v105.6.0 エントリを追加する
- [x] Added: `runes/sap-odata/session.fav` 新規作成（`session_create` / `session_get`）を含む
- [x] Added: テスト総数（4,404）を明記する
- [x] `versions/current.md` の進行中バージョン欄を v105.6.0 に更新する

## T3: `driver.rs` に `mod v105600_tests` 追加

- [x] `#[cfg(test)]` を 1 つだけ付与する（二重記述しないこと）
- [x] `mod v105500_tests` の `#[cfg(test)]` 行の直前に挿入する
- [x] `session_fav_has_session_create`: `include_str!("../../runes/sap-odata/session.fav")` に `"public fn session_create"` が含まれる
- [x] `session_fav_has_session_get`: `include_str!("../../runes/sap-odata/session.fav")` に `"public fn session_get"` が含まれる
- [x] `use super::*` は不要（`include_str!` のみ使用）

## T4: テスト実行・確認

- [x] `cargo test v105600` で 2/2 PASS を確認する
- [x] `cargo test -- --test-threads=1` で 4,404 passed, 0 failures を確認する
- [x] `cargo test -- --test-threads=8` で 4,404 passed, 0 failures を確認する（並列テスト対応確認）

## T5: 最終 CI チェック

- [x] `cargo clippy --locked -- -D warnings` が pass することを確認する（CI と同じフラグ）
- [x] `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- [x] `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する

---

## コードレビュー指摘と対応

- [MED] `session.fav`: `session_create` のスタブ本体 `?session&ttl=` を `?ttl=` に単純化（`?session` は値なしキーで意味不明瞭 → TTL のみ明示する形式に修正）

---

## 完了条件

- `cargo test v105600` が 2/2 PASS ✓
- `cargo test -- --test-threads=1` で 4,404 passed, 0 failures ✓
- `CHANGELOG.md` に v105.6.0 エントリが存在する ✓
- `runes/sap-odata/session.fav` が存在し `public fn session_create` と `public fn session_get` を含む ✓
- `versions/current.md` が v105.6.0 を指していること ✓
