# Tasks: v101.5.0 — `fav sap ping` コマンド

Status: COMPLETE

---

## T0: 着手前確認

- [x] `fav/Cargo.toml` の version が `101.4.0` であることを確認する
- [x] `fav/src/driver.rs` に `mod v101400_tests` が存在することを確認する
- [x] `fav/src/main.rs` に `"sap"` サブコマンドが存在しないことを確認する（未実装を確認）
- [x] Favnir 言語機能の変更なし（VM / checker / compiler / runes は今バージョンのスコープ外）

---

## T1: `fav/src/driver.rs` — `cmd_sap_ping` 関数追加

- [x] `// ── v101.5.0: fav sap ping ──` コメントブロックを追加する
- [x] `pub fn cmd_sap_ping(cfg: &crate::toml::SapTomlConfig) -> String` を実装する
  - [x] `cfg.base_url` が `None` の場合は `"error: SAP base_url is not configured"` を返す
  - [x] `client` / `username` / `password` / `auth` にデフォルト値を設定する
  - [x] `auth_label` を `auth` フィールドに基づいて `"Basic"` / `"Bearer"` に変換する
  - [x] `use base64::Engine as _;` でエンジンを import し Basic 認証ヘッダーを構築する
  - [x] ureq で `{base_url}/A_BusinessPartner?$top=1` に GET リクエストを送る
  - [x] `.timeout(Duration::from_millis(10_000))` でタイムアウトを設定する
  - [x] `Ok(resp)` → ステータスコードと経過時間を出力し `SAP connection: OK` を返す
  - [x] `Err(ureq::Error::Status(status, _))` → ステータスコードと `SAP connection: FAILED` を返す
  - [x] `Err(e)` → エラーメッセージと `SAP connection: FAILED` を返す

---

## T2: `fav/src/main.rs` — `Some("sap")` サブコマンド追加

- [x] `use` 宣言に `cmd_sap_ping` を追加する
- [x] `Some("doctor")` ブロックの近傍に `Some("sap")` ブロックを追加する
  - [x] `args.get(2)` でサブサブコマンドを取得する
  - [x] `Some("ping")` の場合: `FavToml` を読み込んで `sap` セクションを取得し `cmd_sap_ping` を呼ぶ
  - [x] `[sap]` セクションが存在しない場合: `"error: [sap] section not found in fav.toml"` を出力して exit(1)
  - [x] その他の場合: `"usage: fav sap ping"` を出力して exit(1)

---

## T3: `CHANGELOG.md` — v101.5.0 エントリ追加

- [x] 最上部に `## [v101.5.0]` ヘッダーでエントリを追加する
  - [x] `driver.rs` に `cmd_sap_ping` 関数追加を記載する
  - [x] `main.rs` に `fav sap ping` サブコマンド追加を記載する
- [x] MILESTONE.md: 本バージョンでは更新しない（v102.0.0 宣言バージョンで実施）
- [x] site/ MDX: 本バージョンでは対象外（v101.8.0「SAP HTTP クライアント完全ガイド」で一括実施）

---

## T4: `fav/Cargo.toml` — バージョン更新

- [x] `version = "101.4.0"` → `version = "101.5.0"` に変更する

---

## T5: `fav/src/driver.rs` — テストモジュール追加

- [x] `mod v101400_tests { ... }` の直後に `mod v101500_tests` を追加する
- [x] `cmd_sap_ping_exists_in_driver` テストを追加する
  - [x] `include_str!("driver.rs").contains("pub fn cmd_sap_ping")` を確認する
- [x] `main_rs_has_sap_subcommand` テストを追加する
  - [x] `include_str!("main.rs").contains("\"sap\"")` を確認する
- [x] driver.rs 内の `contains("version = \"101.4.0\"")` を `contains("version = \"101.5.0\"")` に一括更新する（先に実施）
- [x] driver.rs 内の残存する `contains("101.4.0")` を `contains("101.5.0")` に一括更新する（後に実施）

---

## T6: `versions/current.md` — v101.5.0 に更新

- [x] 「最終更新」行を `2026-09-06 (v101.5.0)` に更新する
- [x] 「最新安定版」を `v101.5.0` に更新する

---

## T7: ビルド & テスト

- [x] `cargo build` が成功することを確認する
- [x] `cargo test -j 8 -- --test-threads=1` で 4,313 tests, 0 failures を確認する

---

## T8: 最終 CI チェック

- [x] `cargo clippy --locked -- -D warnings` が pass することを確認する（CI と同じフラグ）
- [x] `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- [x] `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する

---

## code-reviewer 指摘対応（実装後）

- [x] [MED] `auth="bearer"` 時も Basic ヘッダーを送る bug → `if auth == "bearer"` 分岐で `Bearer {password}` を使用するよう修正
- [x] [MED] `current_dir().unwrap_or_default()` サイレント fallback → `match` + `eprintln!` + `process::exit(1)` に変更
- [x] [LOW] `Err(Status)` arm で status を 2 回表示 → `HTTP {} ({elapsed}ms)` に統一（1 回のみ）
