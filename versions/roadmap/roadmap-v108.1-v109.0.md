# Roadmap v108.1.0 〜 v109.0.0 — Developer Experience 3.0 宣言

Date: 2026-09-11
Status: 計画中

マスターロードマップ: [roadmap-v105.1-v110.0.md](roadmap-v105.1-v110.0.md)

---

## 前提

- 直前完了: v108.0.0「Platform Hardening 1.0 宣言」（tests = 4,456）
- 本スプリントは SAP Platform Expansion Era の第 4 スプリント
- 目標: v109.0.0「Developer Experience 3.0 宣言」（tests = 4,478）

### 着手前チェックリスト

- `versions/current.md` の最新安定版が v108.0.0 になっていることを確認する
- `fav/src/driver.rs` に `mod v108000_tests` が存在することを確認する
- `fav/Cargo.toml` の version が `108.0.0` であることを確認する
- `cargo test -- --test-threads=1` で 4,456 tests pass を確認する
- `fav/tmp/hello.fav` が存在することを確認する

### スプリントの性格

SAP Platform Expansion Era の**開発者体験強化 + 初の動的検証スプリント（第 4 章）**。

v108.0.0 までに信頼性基盤が整った。
本スプリントでは LSP 強化・エラーメッセージ改善・REPL SAP モード・
Playground 更新など開発者の日々の体験を向上させる。

そして v108.8.0 では**初の動的検証（ミニスモーク）**を実施する。
Docker Compose で SAP mock を起動し、`fav run` を実際に実行することで、
v106.0 以来の静的テスト中心の開発を初めて動的に確認する。
これにより v110.0 の本格 Docker E2E での「想定外の基礎破綻」リスクを軽減する。

---

## バージョン一覧

| バージョン | 内容 | テスト数 | 状態 |
|---|---|---|---|
| v108.1.0 | LSP v3: Inlay Hints（型・戻り値のインレイ表示） | 4456+2=4458 | 完了 |
| v108.2.0 | LSP v3: Semantic Tokens（シンタックスハイライト強化） | 4458+2=4460 | 完了 |
| v108.3.0 | LSP v3: Rename Symbol（変数・型のリネームリファクタリング） | 4460+2=4462 | 完了 |
| v108.4.0 | `fav doctor` v2（より包括的な 15 項目チェック） | 4462+2=4464 | 完了 |
| v108.5.0 | エラーメッセージ強化（コンテキスト付き提案・近似修正候補） | 4464+2=4466 | 完了 |
| v108.6.0 | `fav repl` SAP モード（`ctx.sap` を REPL から直接呼び出し） | 4466+2=4468 | 完了 |
| v108.7.0 | Playground 更新（SAP サンプルコードを実行できるブラウザ環境） | 4468+2=4470 | **完了** |
| v108.8.0 | **ミニスモーク**: `fav run` 実動作確認（Docker mock 起動 + 疎通確認） | 4470+2=4472 | **完了** |
| v108.9.0 | コードフリーズ・最終確認 | 4472+2=4474 | **完了** |
| v109.0.0 | Developer Experience 3.0 宣言 ★クリーンアップ | 4474+4=4478 | **完了** |

---

## v108.1.0 — LSP v3: Inlay Hints

VSCode 上で変数の推論型・関数の戻り値型をインレイ表示する。
`bind result <- ctx.sap.get(...)` の右側に `: String` と薄く表示される。

```
bind result <- ctx.sap.get("/A_BusinessPartner?$top=10")  : String
              ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
                                                        inlay hint
```

`fav/src/driver.rs` の LSP テストモジュール（`lsp_tests`）に追加テストを記述する。

**修正ファイル**: `fav/src/driver.rs`

---

## v108.2.0 — LSP v3: Semantic Tokens

VS Code / Neovim でシンタックスハイライトを強化する Semantic Tokens を実装する。
キーワード・型名・変数・関数名・Rune 名を意味的に区別してカラーリングする。

```
stage   FetchBP {           -- keyword:   stage
  bind  result <- ...       -- keyword:   bind
        result              -- variable:  result
               ctx.sap.get  -- function:  get (on sap)
}
```

**修正ファイル**: `fav/src/driver.rs`

---

## v108.3.0 — LSP v3: Rename Symbol

変数・型・関数名のリネームリファクタリングを実装する。
`F2` キーで変数をリネームすると、参照箇所が全ファイルで一括変更される。

```
-- リネーム前
bind result <- ctx.sap.get("/A_BusinessPartner?$top=10")
ctx.io.println(result)

-- `result` → `bp_data` にリネーム後
bind bp_data <- ctx.sap.get("/A_BusinessPartner?$top=10")
ctx.io.println(bp_data)
```

**修正ファイル**: `fav/src/driver.rs`

---

## v108.4.0 — `fav doctor` v2

`fav doctor` に SAP 統合固有の 15 項目チェックを追加する。
v104.3.0 で実装した `--sap` オプションをデフォルトに統合する。

```bash
$ fav doctor

Favnir Doctor Check (v2)

  [✓] Cargo.toml version = 108.0.0
  [✓] fav.toml [sap] セクションが存在する
  [✓] SAP_BASE_URL 環境変数が設定されている
  [✓] Http.get_with_headers が vm.rs に実装されている
  [✓] Base64.encode が vm.rs に実装されている
  [✓] runes/sap-odata/client.fav が存在する
  [✓] runes/sap-odata/csrf.fav が存在する
  [✓] runes/sap-odata/batch.fav が存在する（v106.0 新規）
  [✓] runes/sap-odata/circuit_breaker.fav が存在する（v108.0 新規）
  [✓] infra/e2e-demo/sap-odata/docker-compose.yml が存在する
  [✓] docker-compose.yml が json-server を使用している
  [✓] RetryPolicy が ast.rs に定義されている（v108.0 新規）
  [✓] examples/sap-basic/main.fav が存在する
  [!] SAP mock への接続確認: localhost:3000 に接続できません
      → docker-compose up で mock を起動してください
  [-] GitHub Actions e2e.yml: 未設定（v110.0 で追加予定）

Result: 13/15 checks passed (1 warning, 1 pending)
```

**修正ファイル**: `fav/src/driver.rs`

---

## v108.5.0 — エラーメッセージ強化

コンパイルエラーにコンテキスト付き提案と近似修正候補を追加する。
既存の `ErrorReport` / `suggest_similar_name`（v70.4.0 実装済み）を SAP 固有エラーに拡充する。

```
Error E0001: undefined variable `reslt`
  --> pipeline.fav:5:10
  |
5 |   bind x <- reslt
  |             ^^^^^ undefined
  |
  = help: did you mean `result`? (edit distance: 1)
  = note: `result` was defined at line 3
```

SAP OData エラー（401/403/404/429/503）には専用の診断メッセージを追加する。

```
SAP Error 401: Unauthorized
  = hint: Bearer トークンが期限切れの可能性があります
  = hint: session.create() を使ってトークンを自動更新してください
```

**修正ファイル**: `fav/src/driver.rs`

---

## v108.6.0 — `fav repl` SAP モード

`fav repl --sap` で SAP コンテキストを持つ REPL を起動する。
`ctx.sap.get()` を直接呼び出して結果を確認できる。

```bash
$ fav repl --sap

Favnir REPL (SAP mode) v108.0.0
SAP_BASE_URL: http://localhost:3000
Type :help for commands, :quit to exit.

>> ctx.sap.get("/A_BusinessPartner?$top=3")
Ok([{"BusinessPartnerID": "1000001", ...}, ...])

>> :type ctx.sap
SapClient { base_url: String, auth: SapAuth }

>> bind partners <- ctx.sap.get("/A_BusinessPartner?$top=3")
Ok(partners: String)

>> :quit
```

**修正ファイル**: `fav/src/driver.rs`

---

## v108.7.0 — Playground 更新（SAP サンプルコード）

`site/` の Playground に SAP サンプルコードを追加する。
ブラウザ上で SAP パイプラインコードを書いて型チェック結果を確認できる。

```
Playground サンプル一覧:
  - Hello SAP: ctx.sap.get() の基本的な使い方
  - BusinessPartner Fetch: $filter / $top / $select の型安全クエリ
  - Batch Request: batch.execute() で複数エンティティを一括取得
  - Schema Migration: migrate ブロックの使い方
```

**注意**: Playground はブラウザ内 WASM で動作するため、実際の SAP 接続は行わない。
型チェックのみ動的に確認できる。

**修正ファイル**: `fav/src/driver.rs`、`site/content/docs/playground/sap-samples.mdx`（新規）

---

## v108.8.0 — ミニスモーク ★重要（初の動的検証）

**本スプリント最重要**。v100.1 以来初めて `fav run` を実際に動的実行する。

### 手順

```bash
# 1. Docker Compose で SAP mock を起動
docker-compose -f infra/e2e-demo/sap-odata/docker-compose.yml up -d sap-mock

# 2. mock が応答するまで待機
sleep 3 && curl -f http://localhost:3000/A_BusinessPartner

# 3. fav run を実際に実行
fav run infra/e2e-demo/sap-odata/pipeline.fav

# 4. 終了コード確認
echo "Exit code: $?"

# 5. 後片付け
docker-compose -f infra/e2e-demo/sap-odata/docker-compose.yml down
```

### 確認項目

- SAP mock が `http://localhost:3000` で応答する
- `fav run pipeline.fav` が終了コード 0 で完了する
- SAP BusinessPartner データが標準出力に表示される（空でない）

### スクリプト

```bash
#!/usr/bin/env bash
# infra/e2e-demo/sap-odata/scripts/run-mini-smoke.sh
set -euo pipefail

COMPOSE="infra/e2e-demo/sap-odata/docker-compose.yml"

echo "=== Mini Smoke Test ==="
docker compose -f "$COMPOSE" up -d sap-mock

echo "Waiting for SAP mock..."
for i in $(seq 1 15); do
  if curl -sf http://localhost:3000/A_BusinessPartner > /dev/null 2>&1; then
    echo "SAP mock is ready."
    break
  fi
  sleep 1
done

echo "Running fav run pipeline.fav..."
./target/debug/fav run infra/e2e-demo/sap-odata/pipeline.fav

echo "=== Mini Smoke: PASSED ==="
docker compose -f "$COMPOSE" down
```

**注意**: Docker が利用できない環境ではスクリプトの存在確認（静的テスト）にフォールバックする。

**修正ファイル**: `infra/e2e-demo/sap-odata/scripts/run-mini-smoke.sh`（新規）、`fav/src/driver.rs`

---

## v108.9.0 — コードフリーズ・最終確認

本スプリントの成果を確認し、v109.0.0 宣言に備える。

**確認項目**:

- `cargo test -- --test-threads=1` で 4,474 tests pass を確認する
- `cargo clippy --locked -- -D warnings` が pass することを確認する
- `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する
- `infra/e2e-demo/sap-odata/scripts/run-mini-smoke.sh` が存在することを確認する
- `site/content/docs/playground/sap-samples.mdx` が存在することを確認する
- v108.1〜v108.8 の全 `mod vXXXXX_tests` に `#[cfg(test)]` が付与されていることを確認する

**修正ファイル**: `fav/src/driver.rs`、`roadmap-v108.1-v109.0.md`（本ファイルの Status 更新）

---

## v109.0.0 — Developer Experience 3.0 宣言 ★クリーンアップ

### 宣言文

> 「Favnir の開発体験が第 3 世代になった。
>  LSP Inlay Hints・Semantic Tokens・Rename Symbol で IDE 統合が洗練され、
>  `fav doctor` v2 が 15 項目を包括チェックし、
>  `fav repl --sap` で SAP コンテキストをインタラクティブに探索できる。
>  そして——`fav run` が実際に SAP mock に接続して動いた。
>  静的テストから動的確認へ。最初の一歩を踏んだ。
>  Developer Experience 3.0 宣言。」

### 作業内容

- `fav/Cargo.toml` の version を `108.0.0` → `109.0.0` に変更する
- `MILESTONE.md` に v109.0.0 エントリを追加する
- `CHANGELOG.md` に v109.0.0 エントリを追加する
- `fav/src/driver.rs` に `mod v109000_tests` を追加する（4 テスト）
  - `cargo_toml_version_is_109_0_0`
  - `changelog_has_v109_0_0`
  - `milestone_has_developer_experience_3`
  - `mini_smoke_script_exists`
- 既存の `cargo_toml_version_is_XXX` テスト（全件）を `"108.0.0"` → `"109.0.0"` に一括更新する
- `cargo clean` を実施する（target/ 削除）
- `cargo test -- --test-threads=1` で 4,478 passed, 0 failures を確認する（clean ビルド後）
- `cargo clippy --locked -- -D warnings` が pass することを確認する
- `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する
- `versions/current.md` を v109.0.0 に更新する
- `roadmap-v108.1-v109.0.md` の Status を「完了」に更新する
- `roadmap-v105.1-v110.0.md` の v109.0.0 行を「完了」に更新する

**修正ファイル**: `fav/Cargo.toml`、`MILESTONE.md`、`CHANGELOG.md`、`fav/src/driver.rs`、
`versions/current.md`、本ファイル、`roadmap-v105.1-v110.0.md`

---

## 完了条件（v109.0.0 時点）

- `cargo test -- --test-threads=1` で 4,478 passed, 0 failures（大クリーンアップ後）
- `CHANGELOG.md` に v109.0.0 エントリが存在する
- `MILESTONE.md` に `Developer Experience 3.0 宣言` が存在する
- `fav/Cargo.toml` の version が `109.0.0` である
- `infra/e2e-demo/sap-odata/scripts/run-mini-smoke.sh` が存在する
- `site/content/docs/playground/sap-samples.mdx` が存在する
- ミニスモーク（`fav run pipeline.fav`）が Docker mock 環境で正常終了する（手動確認）
- `roadmap-v108.1-v109.0.md` の Status が「完了」
- `roadmap-v105.1-v110.0.md` の v109.0.0 行が「完了」
- `versions/current.md` が v109.0.0 を指している
