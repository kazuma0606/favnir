# Plan: v102.0.0 — SAP HTTP Layer 1.0 宣言 ★クリーンアップ

## 実装順序

### Step 1: `cargo clean`（最初に実施）

`cargo clean` を実施して前バージョンのビルドキャッシュを削除する。

### Step 2: `fav/Cargo.toml` — バージョン更新

`version = "101.9.0"` を `"102.0.0"` に変更する。

### Step 3: `CHANGELOG.md` — v102.0.0 エントリ追加（Step 4 より先に実施）

> `changelog_has_v102_0_0` テストは CHANGELOG.md を読む。driver.rs でテストを追加する前に
> CHANGELOG を先に更新することで、クリーンビルド時にテストが確実に通る状態にする。

（内容は旧 Step 3 参照）

### Step 4: `fav/src/driver.rs` — テストモジュール追加 + バージョン文字列更新

1. `mod v101900_tests` の直後に `mod v102000_tests` を追加する（+4 tests）：
   - `cargo_toml_version_is_102_0_0`: `include_str!("../Cargo.toml")` に `"version = \"102.0.0\""` が含まれることを確認
   - `changelog_has_v102_0_0`: `include_str!("../../CHANGELOG.md")` に `"102.0.0"` が含まれることを確認
   - `sap_http_client_guide_exists`: `../site/content/docs/guides/sap-http-client.mdx` が存在することを確認
   - `sap_pagination_fav_exists`: `../runes/sap-odata/pagination.fav` が存在することを確認

2. driver.rs 内の旧バージョン文字列を一括更新：
   - `version = \"101.9.0\"` → `version = \"102.0.0\"`
   - ベアパターン `contains("101.9.0")` → `contains("102.0.0")`

3. `grep "101\.9" fav/src/driver.rs` で残存がないことを確認する（コメント内履歴は除く）。

### Step 3: `CHANGELOG.md` — v102.0.0 エントリ追加

最上部に以下を追加する：

```
## [v102.0.0] — 2026-09-07 — SAP HTTP Layer 1.0 宣言

### Added
- `fav/src/driver.rs`: `mod v102000_tests`（4 テスト: `cargo_toml_version_is_102_0_0` / `changelog_has_v102_0_0` / `sap_http_client_guide_exists` / `sap_pagination_fav_exists`）
- `MILESTONE.md`: v102.0.0 SAP HTTP Layer 1.0 宣言エントリを追加

### Changed
- `fav/Cargo.toml`: バージョンを `102.0.0` に更新
- `cargo clean` 実施 → `cargo build` → 4,325 tests, 0 failures を確認
```

### Step 4: `MILESTONE.md` — v102.0.0 エントリ追加

直前のマイルストーンエントリ（v101.0.0）の後ろに追加する：

```
## v102.0.0 — SAP HTTP Layer 1.0

**日付**: 2026-09-07
**テスト数**: 4,325

### 宣言文

> 「Favnir の SAP クライアントが、本物になった。
>
>  CSRF トークンが write を守り、
>  OAuth2 Bearer が認証し、
>  `@odata.nextLink` を追って全データを取り尽くす。
>
>  これが、SAP HTTP Layer 1.0 である。」

### 達成内容（v101.1.0〜v101.9.0）

- CSRF トークン取得・付与（`fetch_csrf_token` / `odata_post_with_csrf`）
- OAuth2 Bearer トークン認証（`acquire_oauth2_token` / `BtpCredential`）
- OData ページネーション自動追跡（`odata_next_link` / `odata_has_next_page`）
- タイムアウト / リトライ設定（`SapConfig.timeout_ms` / `SapConfig.max_retry`）
- `fav sap ping` コマンド（SAP 接続テスト）
- `fav sap-mock` コマンド（ローカル mock サーバー）
- write 系プリミティブ（`Http.post/patch/delete_with_headers`）
- SAP HTTP クライアント完全ガイド（site/content/docs/guides/sap-http-client.mdx）
```

### Step 5: `README.md` — バージョン表記更新

最新バージョン表記を v102.0.0 に更新する。

### Step 6: `versions/current.md` — 更新

- 「最終更新」行を `2026-09-07 (v102.0.0)` に更新する
- 「最新安定版」を `v102.0.0` に更新する
- 「次に切る版」を `v102.1.0`（次スプリント開始）に更新する

### Step 7: ロードマップ — ステータス更新

**`versions/roadmap/roadmap-v101.1-v102.0.md`**:
- v102.0.0 行: `未着手` → `完了 ✅`

**`versions/roadmap/roadmap-v100.1-v105.0.md`**:
- v102.0.0 行: `未着手` → `完了 ✅`
- Sprint 2 状態を「完了 ✅」と明記する

### Step 8: `cargo clean` + ビルド & テスト

```bash
cd /c/Users/yoshi/favnir/fav
cargo clean
cargo build
cargo test -- --test-threads=1
```

4,325 tests, 0 failures を確認する。

### Step 9: CI チェック

```bash
cargo clippy --locked -- -D warnings
./target/debug/fav fmt --check self/compiler.fav
./target/debug/fav fmt --check self/checker.fav
```
