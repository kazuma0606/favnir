# Tasks: v102.7.0 — E2E デモ

Status: COMPLETE

---

## T0: 着手前確認

- [x] `fav/Cargo.toml` の version が `102.6.0` であることを確認する
- [x] 現在のテスト数が 4,337 であることを確認する（v102.6.0 完了ベースライン）
- [x] `fav/src/driver.rs` に `mod v102600_tests` が存在することを確認する
- [x] `infra/e2e-demo/sap-odata/api.fav` がまだ存在しないことを確認する
- [x] `infra/e2e-demo/sap-odata/scripts/run-e2e.sh` が存在することを確認する

---

## T1: `fav/Cargo.toml` — バージョン更新

- [x] `version = "102.6.0"` → `version = "102.7.0"` に変更する

---

## T2: `CHANGELOG.md` — v102.7.0 エントリ追加（T5 より先に実施）

> **注意**: `changelog_has_v102_7_0` テスト（T5 で追加）がビルド時に通るよう、CHANGELOG 更新を先に実施する。

- [x] 最上部に `## [v102.7.0]` ヘッダーでエントリを追加する
  - [x] `infra/e2e-demo/sap-odata/api.fav` 新規作成を記載する
  - [x] `run-e2e.sh` への API Exposure デモ手順追記を記載する
  - [x] `mod v102700_tests`（2 tests）の追加を記載する

---

## T3: `infra/e2e-demo/sap-odata/api.fav` — 新規作成

- [x] コメントなしで `api.fav` を新規作成する（`fav check` が `--` コメントを最上位レベルでサポートしないため）:
  ```favnir
  api BusinessPartnerApi {
      auth: Bearer
      GET /partners               -> Page<BusinessPartner>
      GET /partners/{id: String}  -> BusinessPartner
  }
  ```
- [x] `./target/debug/fav check infra/e2e-demo/sap-odata/api.fav` でパースエラーが出ないことを確認する → `no errors found`

---

## T4: `infra/e2e-demo/sap-odata/scripts/run-e2e.sh` — API Exposure デモ手順追記

> **注意**: ロードマップには「`fav sap-mock --port 4004`」とあるが未実装コマンド。
> モック起動は既存スクリプトの Docker Compose が処理済みのため、API Exposure 手順のみ追記する。

- [x] 既存スクリプトを読んで末尾の位置を確認する
- [x] 末尾に API Exposure デモ手順ブロックを追加する
- [x] `bash --norc -n infra/e2e-demo/sap-odata/scripts/run-e2e.sh` で構文エラーがないことを確認する → `syntax OK`

---

## T5: `fav/src/driver.rs` — テストモジュール追加 + バージョン文字列更新

- [x] `mod v102600_tests` の直前に `mod v102700_tests` を追加する
  - [x] `cargo_toml_version_is_102_7_0` テスト（`version = \"102.7.0\"` を確認）
  - [x] `changelog_has_v102_7_0` テスト（`\"102.7.0\"` を確認）
- [x] driver.rs 内の `102.6.0` を `102.7.0` に一括更新する（`replace_all: true`）
- [x] `grep "102\.6" fav/src/driver.rs` で旧バージョン文字列が残っていないことを確認する

---

## T6: `versions/current.md` — v102.7.0 に更新

- [x] 「最終更新」行を `2026-09-08 (v102.7.0)` に更新する
- [x] 「最新安定版」を `v102.7.0 — E2E デモ — 4,339 tests` に更新する
- [x] 「進行中バージョン」を `v102.8.0` に更新する

---

## T7: ロードマップ — ステータス更新

- [x] `versions/roadmap/roadmap-v102.1-v103.0.md`: v102.7.0 行を「完了 ✅」に更新する
- [x] `versions/roadmap/roadmap-v100.1-v105.0.md`: v102.7.0 行を「完了 ✅」に更新する

---

## T8: ビルド & テスト

- [x] `cargo build` が成功することを確認する
- [x] `cargo test -- --test-threads=1` で **4,339 tests, 0 failures** を確認する

---

## T9: 最終 CI チェック

- [x] `cargo clippy --locked -- -D warnings` が pass することを確認する（CI と同じフラグ）
- [x] `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- [x] `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する

---

## code-reviewer 対応（実装後）

- [BUG] `Page<BusinessPartner>` が未定義型 → `query_builder.fav` Line 87 に `public type Page<T>` が定義済みであることを確認。修正不要
- [BUG] `v102600_tests` のアサーション文字列が bulk replace で `102.7.0` に変わっている → 既知・設計上のパターン（各バージョンテストは bulk replace 後に新バージョン文字列を検証する）。修正不要
- [STYLE] `v102700_tests` に `api.fav` 内容確認テストがない → `sap_odata_api_fav_exists` テスト追加（BusinessPartnerApi / Bearer チェック）
- [MED] `run-e2e.sh` の echo ブロックの意図が不明確 → `(The following commands are for manual execution.)` コメントを先頭に追加
- 修正後 `cargo test -- --test-threads=1` → **4,340 tests, 0 failures** 確認済み

## 実装メモ

- `fav check` は最上位レベルの `--` コメントをサポートしない（ `--` が `Minus` トークンとして解析されるため）。`api.fav` はコメントなしで作成した。
- `fav sap-mock` コマンドは未実装。モック起動は既存 Docker Compose の `run-e2e.sh` が処理済み。
