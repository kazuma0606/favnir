# v104.3.0 Spec — `fav doctor --sap`

Date: 2026-09-10
Status: 未着手

---

## Background

v104.2.0 でパフォーマンス計測が完了した。
v104.3.0 では SAP 接続・設定・mock 動作・Rune ファイルの整合性を
一括チェックする `fav doctor --sap` を追加する。

`fav doctor`（v54.5.0 で追加済み）の `Some("doctor")` アームに
`--sap` フラグ処理を追加し、専用の `cmd_doctor_sap_run()` 関数を呼ぶ。

---

## Goals

1. `driver.rs` に `cmd_doctor_sap_run()` 関数を追加する（9 チェック）。
2. `main.rs` の `Some("doctor")` アームに `--sap` フラグ処理を追加する。
3. `driver.rs` に `v104300_tests`（2 テスト）を追加する。
4. tests = 4374 + 2 = 4376 を達成する。

---

## コマンド仕様

```bash
$ fav doctor --sap
SAP Doctor Check

  [✓] fav.toml [sap] セクションが存在する
  [✓] SAP_BASE_URL 環境変数が設定されている
  [✓] Http.get_with_headers が vm.rs に実装されている
  [✓] Base64.encode が vm.rs に実装されている
  [✓] runes/sap-odata/client.fav が存在する
  [✓] runes/sap-odata/csrf.fav が存在する
  [✓] infra/e2e-demo/sap-odata/mock/db.json が存在する
  [✓] docker-compose.yml が json-server を使用している
  [!] fav sap ping: SAP_BASE_URL に接続できません（mock が起動していない可能性）
      → fav sap-mock --port 4004 を実行してください

Result: 8/9 checks passed (1 warning)
```

---

## 実装方針

### チェック 1〜2: 設定・環境変数

- `fav.toml [sap]`: 現在のディレクトリの `fav.toml` に `[sap]` セクションが存在するか確認（`std::fs::read_to_string("fav.toml")`）。なければ `Warn`。
- `SAP_BASE_URL`: `std::env::var("SAP_BASE_URL")` で確認。未設定なら `Warn`。

### チェック 3〜4: VM プリミティブ存在確認

- `Http.get_with_headers` と `Base64.encode` の存在を vm.rs の `include_str!` で確認（コンパイル時検証）。
- 実装: `include_str!` でコンパイル時に文字列検索し、なければ `Fail`（ただし現実には必ず存在）。

### チェック 5〜8: ファイル存在確認

- `runes/sap-odata/client.fav` — `Path::new(...).exists()`
- `runes/sap-odata/csrf.fav` — `Path::new(...).exists()`
- `infra/e2e-demo/sap-odata/mock/db.json` — `Path::new(...).exists()`
- `docker-compose.yml` に `json-server` — `read_to_string` + `contains`

### チェック 9: SAP ping（環境依存・常に Warn）

- `SAP_BASE_URL` が未設定 or 接続不可の場合 `Warn`（mock 起動を促すメッセージ）。
- 実際のネットワーク接続は行わない（静的確認のみ）。

### 出力フォーマット

`DoctorCheck` / `DoctorStatus` は既存の `cmd_doctor_collect` を流用する。
ただし `SAP Doctor Check` ヘッダを先頭に追加する。
label / detail フィールドの出力フォーマット（改行・インデント）は既存 `cmd_doctor_collect` の書式に従う。
テスト `doctor_sap_collect_has_header` で `"SAP Doctor Check"` を含むことを検証する。

---

## 成果物

### 修正ファイル

- `fav/src/driver.rs`
  - `cmd_doctor_sap_run() -> Vec<DoctorCheck>` 追加
  - `cmd_doctor_sap_collect(checks: &[DoctorCheck]) -> String` 追加（"SAP Doctor Check" ヘッダ）
  - `mod v104300_tests` 追加（2 tests）

- `fav/src/main.rs`
  - `Some("doctor")` アームに `--sap` フラグ処理を追加

---

## テスト

`mod v104300_tests` に 2 テストを追加:

1. `doctor_sap_run_returns_checks` — `cmd_doctor_sap_run()` が 9 件のチェックを返す
   - `assert_eq!(checks.len(), 9)`

2. `doctor_sap_collect_has_header` — `cmd_doctor_sap_collect` の出力が `"SAP Doctor Check"` を含む
   - `cmd_doctor_sap_run()` → `cmd_doctor_sap_collect()` → `.contains("SAP Doctor Check")`

---

## Error codes

なし（新規エラーコードは不要）

---

## Files to modify

| ファイル | 変更内容 |
|---|---|
| `fav/src/driver.rs` | `cmd_doctor_sap_run` / `cmd_doctor_sap_collect` 追加、`v104300_tests` 追加 |
| `fav/src/main.rs` | `Some("doctor")` アームに `--sap` フラグ処理追加 |
| `CHANGELOG.md` | v104.3.0 エントリ追加 |
| `versions/current.md` | 最新安定版を v104.3.0 に更新 |

---

## Success Criteria

- [ ] `fav doctor --sap` が 9 件のチェック結果を出力する
- [ ] `cargo test v104300` が 2/2 PASS
- [ ] `cargo test -- --test-threads=1` で 4376 passed, 0 failures
