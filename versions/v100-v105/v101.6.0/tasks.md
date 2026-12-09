# Tasks: v101.6.0 — `fav sap-mock` コマンド

Status: COMPLETE

---

## T0: 着手前確認

- [x] `fav/Cargo.toml` の version が `101.5.0` であることを確認する
- [x] `fav/src/driver.rs` に `mod v101500_tests` が存在することを確認する
- [x] `fav/src/main.rs` に `"sap-mock"` サブコマンドが存在しないことを確認する（未実装を確認）
- [x] Favnir 言語機能の変更なし（VM / checker / compiler / runes は今バージョンのスコープ外）

---

## T1: `fav/Cargo.toml` — バージョン更新（先に実施）

- [x] `version = "101.5.0"` → `version = "101.6.0"` に変更する

---

## T2: `fav/src/driver.rs` — `cmd_sap_mock` 関数追加

- [x] `// ── v101.6.0: fav sap-mock ──` コメントブロックを追加する
- [x] `pub fn cmd_sap_mock(port: u16, data_path: &str) -> String` を実装する
  - [x] `data_path` が存在しない場合 `"error: db.json not found: {data_path}"` を返す
  - [x] `std::fs::read_to_string` でファイルを読み込む
  - [x] `serde_json::from_str::<serde_json::Value>` でパースしトップレベルキーを列挙する
  - [x] 起動メッセージ（Data / Port / Endpoints）を `println!` で出力する
  - [x] `std::process::Command::new("npx")` で `json-server` を起動する（npx 優先）
  - [x] spawn 失敗時は `json-server` を直接起動する（フォールバック）
  - [x] 両方失敗した場合は `"error: json-server is not installed.\nInstall it with: npm install -g json-server"` を返す
  - [x] `child.wait()` で子プロセス終了まで待機する

---

## T3: `fav/src/driver.rs` — テストモジュール追加

- [x] `cmd_sap_mock` 関数の直後に `mod v101600_tests` を追加する
- [x] `cmd_sap_mock_exists_in_driver` テストを追加する
  - [x] `include_str!("driver.rs").contains("pub fn cmd_sap_mock")` を確認する
- [x] `main_rs_has_sap_mock_subcommand` テストを追加する
  - [x] `include_str!("main.rs").contains("\"sap-mock\"")` を確認する
- [x] driver.rs 内の `contains("version = \"101.5.0\"")` を `contains("version = \"101.6.0\"")` に一括更新する
- [x] `grep "101\.5" fav/src/driver.rs` で旧バージョン文字列が残っていないことを確認する

---

## T4: `CHANGELOG.md` — v101.6.0 エントリ追加

- [x] 最上部に `## [v101.6.0]` ヘッダーでエントリを追加する
  - [x] `driver.rs` に `cmd_sap_mock` 関数追加を記載する
  - [x] `main.rs` に `fav sap-mock` サブコマンド追加を記載する
- [x] MILESTONE.md: 本バージョンでは更新しない（v102.0.0 宣言バージョンで実施）
- [x] site/ MDX: 本バージョンでは対象外（v101.8.0「SAP HTTP クライアント完全ガイド」で一括実施）

---

## T5: `fav/src/main.rs` — `cmd_sap_mock` サブコマンド追加

- [x] use 宣言に `cmd_sap_mock` を追加する
- [x] `Some("sap")` ブロックの近傍に `Some("sap-mock")` ブロックを追加する
  - [x] `args.iter().position(|a| a == "--port")` でポート番号を取得する
  - [x] デフォルトポートは `4004`
  - [x] `data_path = "infra/e2e-demo/sap-odata/mock/db.json"` を固定値として使用する
  - [x] `cmd_sap_mock` の返り値が空でない場合: `eprintln!` + `process::exit(1)` する

---

## T6: `versions/current.md` — v101.6.0 に更新

- [x] 「最終更新」行を `2026-09-06 (v101.6.0)` に更新する
- [x] 「最新安定版」を `v101.6.0` に更新する

---

## T7: ビルド & テスト

- [x] `cargo build` が成功することを確認する
- [x] `cargo test -j 8 -- --test-threads=1` で 4,315 tests, 0 failures を確認する

---

## T8: 最終 CI チェック

- [x] `cargo clippy --locked -- -D warnings` が pass することを確認する（CI と同じフラグ）
- [x] `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- [x] `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する

---

## code-reviewer 指摘対応（実装後）

- [x] [LOW] `--port` 無効値（65535 超）をサイレントにデフォルト 4004 へフォールバック → `match` + `eprintln!` + `process::exit(1)` でエラーを明示
- [x] [LOW] `child.wait()` の異常終了ステータスを無視 → `match status.success()` で非ゼロ終了時に `eprintln!("warning: ...")` を出力
- [x] [STYLE] `collections` が空の場合も動作は妥当（json-server が空 db.json でも起動するため）→ 対応不要と判断
