# v104.5.0 Tasks — エラーメッセージ改善

Date: 2026-09-10
Status: COMPLETE

---

## T0: 事前確認

- [x] `fav/Cargo.toml` の version が `104.0.0` であることを確認する（v104.x.0 はバージョンバンプ不要）
- [x] `fav/src/driver.rs` に `mod v104400_tests` が存在することを確認する
- [x] `cargo test -- --test-threads=1` で現在のベース数が 4378 であることを確認する
- [x] `fav/tmp/hello.fav` が存在することを確認する

## T1: driver.rs に sap_error_hint / format_sap_odata_error を追加

- [x] `cmd_infer_sap_mock` の直後に `sap_error_hint(http_status: u16) -> &'static str` を追加する
- [x] HTTP ステータス 401/403/404/503/その他 のヒント文字列を `match` で定義する
- [x] `format_sap_odata_error(http_status, sap_code, message) -> String` を追加する
- [x] HTTP ステータス → Favnir エラーコード（E0430〜E0433/E0439）のマッピングを実装する
- [x] 出力フォーマット: `"SAP OData Error [{fav_code}]:\n  Code:    {sap_code}\n  Message: \"{message}\"\n\n  Hint: {hint}\n"`

## T2: CHANGELOG 更新

- [x] `CHANGELOG.md` の先頭に v104.5.0 エントリを追加する

## T3: driver.rs に v104500_tests 追加

- [x] `#[cfg(test)]` を 1 つだけ付与する（二重記述しないこと）
- [x] `v104400_tests` の `#[cfg(test)]` 行の直前に挿入する
- [x] `use super::*;` を追加する
- [x] `format_sap_odata_error_contains_code`: `format_sap_odata_error(401, ...)` の出力が `"E0430"` を含む
- [x] `format_sap_odata_error_contains_hint`: 同出力が `"SAP_USER"` を含む

## T4: テスト実行・確認

- [x] `cargo test v104500` で 2/2 PASS を確認する
- [x] `cargo test -- --test-threads=1` で 4380 passed, 0 failures を確認する

## T5: versions/current.md 更新

- [x] 最新安定版を v104.5.0 に更新する

## T6: 最終 CI チェック

- [x] `cargo clippy --locked -- -D warnings` が pass することを確認する（CI と同じフラグ）
- [x] `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- [x] `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する

---

## コードレビュー指摘と対応

### [MED] E0430〜E0439 が error_catalog.rs に未登録
- **指摘**: `format_sap_odata_error` で使用するエラーコードが `fav/src/error_catalog.rs` に登録されていなかった（最大 E0428）。`fav explain E0430` が機能しない状態だった
- **対応**: E0430 / E0431 / E0432 / E0433 / E0439 の 5 エントリを `error_catalog.rs` に追加。`long_description` は必須（`v60600_tests::explain_error_all_codes_have_long_desc` が全エントリに要求）

### [MED] 401 ヒント文字列の `\n        ` インデント
- **指摘**: `sap_error_hint(401)` の `\n        `（8 スペース）がソースのインデントの混入に見える
- **対応**: ロードマップ出力仕様（`  Hint: ` = 8 文字幅の継続行揃え）と一致する意図的なフォーマットであるため対応不要

### [LOW] テスト 401 のみカバー / message 改行
- **対応**: テスト数は仕様通り 2 件（4378+2=4380）のため追加不要。message 正規化は呼び出し元なし → 将来課題

---

## 完了条件

- `cargo test v104500` が 2/2 PASS
- `cargo test -- --test-threads=1` で 4380 passed, 0 failures
- `CHANGELOG.md` に v104.5.0 エントリが存在する
- `versions/current.md` が v104.5.0 を指している
