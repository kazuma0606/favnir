# Roadmap v109.1.0 〜 v110.0.0 — SAP Platform 2.0 宣言

Date: 2026-09-11
Status: 完了

マスターロードマップ: [roadmap-v105.1-v110.0.md](roadmap-v105.1-v110.0.md)

---

## 前提

- 直前完了: v109.0.0「Developer Experience 3.0 宣言」（tests = 4,478）
- 本スプリントは SAP Platform Expansion Era の第 5 スプリント（最終）
- 目標: v110.0.0「SAP Platform 2.0 宣言」（tests = 4,500）

### 着手前チェックリスト

- `versions/current.md` の最新安定版が v109.0.0 になっていることを確認する
- `fav/src/driver.rs` に `mod v109000_tests` が存在することを確認する
- `fav/Cargo.toml` の version が `109.0.0` であることを確認する
- `cargo test -- --test-threads=1` で 4,480 tests pass を確認する
- `fav/tmp/hello.fav` が存在することを確認する
- `infra/e2e-demo/sap-odata/scripts/run-mini-smoke.sh` が存在することを確認する（v108.8 実装済み）
- Docker が利用可能なことを確認する（`docker --version`）

### スプリントの性格

SAP Platform Expansion Era の**Docker E2E 検証 + 宣言スプリント（最終章）**。

v108.8.0 のミニスモークで `fav run` の基礎動作を確認した。
本スプリントでは全 SAP 機能を Docker Compose E2E で動的に検証し、
GitHub Actions CI に組み込むことで
「PR のたびに Docker E2E が自動実行される」状態を実現する。

これにより v100.1 以来の「静的テスト中心」から「動的検証 CI 常時実行」へ移行し、
SAP Platform 2.0 を宣言する。

---

## バージョン一覧

| バージョン | 内容 | テスト数 | 状態 |
|---|---|---|---|
| v109.1.0 | Docker Compose E2E 基盤整備（json-server mock 再構築・healthcheck 追加） | 4478+2=4480 | 完了 |
| v109.2.0 | `fav run pipeline.fav` E2E（SAP → 取得 → 変換 → 出力） | 4480+2=4482 | 完了 |
| v109.3.0 | `fav serve api.fav` E2E（REST API 起動 → curl で疎通確認） | 4482+2=4484 | 完了 |
| v109.4.0 | `fav doctor --sap` E2E（9/9 checks passed を動的確認） | 4484+2=4486 | 完了 |
| v109.5.0 | CSRF トークン取得 E2E（write 系 API の実行確認） | 4486+2=4488 | 完了 |
| v109.6.0 | ページネーション E2E（`@odata.nextLink` を追って全件取得） | 4488+2=4490 | 完了 |
| v109.7.0 | `favnir4-showcase` run-showcase.sh 実動作確認（静的 grep → 動的実行に昇格） | 4490+2=4492 | 完了 |
| v109.8.0 | GitHub Actions CI に Docker Compose 組み込み（`e2e.yml` 追加） | 4492+2=4494 | 完了 |
| v109.9.0 | コードフリーズ・最終確認（全 CI E2E PASS 確認） | 4494+2=4496 | 完了 |
| v110.0.0 | SAP Platform 2.0 宣言 ★大クリーンアップ | 4496+4=4500 | 完了 |

---

## v109.1.0 — Docker Compose E2E 基盤整備

既存の `infra/e2e-demo/sap-odata/docker-compose.yml` を見直し、
healthcheck・ネットワーク設定・ボリューム設定を本格的な E2E テスト用に整備する。

```yaml
# docker-compose.yml 更新後の構成
services:
  sap-mock:
    image: clue/json-server
    volumes:
      - ./mock/db.json:/data/db.json
    ports:
      - "3000:80"
    healthcheck:
      test: ["CMD", "wget", "-qO-", "http://localhost/A_BusinessPartner"]
      interval: 2s
      timeout: 5s
      retries: 10

  fav-runner:
    image: favnir/fav:latest
    depends_on:
      sap-mock:
        condition: service_healthy
    environment:
      SAP_BASE_URL: http://sap-mock
    volumes:
      - ./:/workspace
    working_dir: /workspace
```

**修正ファイル**: `infra/e2e-demo/sap-odata/docker-compose.yml`（更新）、`fav/src/driver.rs`

---

## v109.2.0 — `fav run pipeline.fav` E2E

Docker Compose 環境で `fav run pipeline.fav` を実際に実行し、
SAP mock からデータを取得して変換・出力するパイプライン全体を動的に確認する。

```bash
# テスト対象パイプライン
# infra/e2e-demo/sap-odata/pipeline.fav
stage FetchBusinessPartners {
  bind result <- ctx.sap.get("/A_BusinessPartner?$top=5")
  Result.ok(result)
}

stage TransformToCSV {
  bind partners <- input
  bind csv      <- Json.decode(partners)
  Result.ok(csv)
}

pipeline Main = FetchBusinessPartners |> TransformToCSV
```

期待される出力:
```
[{"BusinessPartnerID":"1000001","BusinessPartnerName":"SAP SE",...}, ...]
```

**修正ファイル**: `infra/e2e-demo/sap-odata/scripts/run-e2e-pipeline.sh`（新規）、`fav/src/driver.rs`

---

## v109.3.0 — `fav serve api.fav` E2E

`fav serve api.fav --port 8080` を Docker 環境で起動し、
curl で REST API エンドポイントへの疎通を動的に確認する。

```bash
# E2E テスト手順
docker-compose up -d sap-mock
./target/debug/fav serve infra/e2e-demo/sap-odata/api.fav --port 8080 &
FAV_PID=$!

sleep 2
curl -sf http://localhost:8080/partners | jq length
# Expected: 5 (or more)

kill $FAV_PID
docker-compose down
```

**修正ファイル**: `infra/e2e-demo/sap-odata/scripts/run-e2e-serve.sh`（新規）、`fav/src/driver.rs`

---

## v109.4.0 — `fav doctor --sap` E2E

Docker mock を起動した状態で `fav doctor --sap` を実行し、
9/9（または 15/15）の全チェックが pass することを動的に確認する。

```bash
docker-compose up -d sap-mock
sleep 2
./target/debug/fav doctor --sap

# 期待される出力:
# Result: 15/15 checks passed
```

接続チェック（`fav sap ping`）も実際に mock サーバーに接続して確認する。

**修正ファイル**: `infra/e2e-demo/sap-odata/scripts/run-e2e-doctor.sh`（新規）、`fav/src/driver.rs`

---

## v109.5.0 — CSRF トークン取得 E2E

CSRF トークン取得（`csrf.fav`）と POST リクエストを Docker 環境で動的に確認する。
v101.1.0 で実装した `fetch_csrf_token` / `odata_post_with_csrf` が実際に動くことを確認する。

```bash
# CSRF フローの動的確認
stage CreateBusinessPartner {
  import rune "sap-odata/csrf"
  bind token <- csrf.fetch_csrf_token(ctx.sap)
  bind result <- csrf.odata_post_with_csrf(ctx.sap, token,
    "/A_BusinessPartner",
    { BusinessPartnerName: "Test Corp", BusinessPartnerCategory: "2" }
  )
  Result.ok(result)
}
```

json-server mock は POST を受け付けてレスポンスを返す設定にする。

**修正ファイル**: `infra/e2e-demo/sap-odata/scripts/run-e2e-csrf.sh`（新規）、`fav/src/driver.rs`

---

## v109.6.0 — ページネーション E2E

`@odata.nextLink` を追って全件取得するページネーション（`pagination.fav`）を動的に確認する。
mock に 30 件のデータを用意し、`$top=10` で 3 ページに分けて全件取得することを確認する。

```bash
# mock db.json に 30 件の BusinessPartner を用意
# pipeline.fav でページネーション付き全件取得を実行
stage FetchAllPartners {
  import rune "sap-odata/pagination"
  bind all <- pagination.fetch_all(ctx.sap, "/A_BusinessPartner", page_size: 10)
  Result.ok(all)
}
# 期待: 30 件のパートナーが返る
```

**修正ファイル**: `infra/e2e-demo/sap-odata/scripts/run-e2e-pagination.sh`（新規）、
`infra/e2e-demo/sap-odata/mock/db.json`（30 件に拡充）、`fav/src/driver.rs`

---

## v109.7.0 — `favnir4-showcase` run-showcase.sh 実動作確認

v104.6.0 で作成した `run-showcase.sh` を静的 grep チェックから動的実行に昇格させる。
スクリプトが実際に全ステップを実行して「ALL PASSED」を出力することを確認する。

```bash
# 現在（静的）: ファイル内に "ALL PASSED" が含まれることを grep で確認
# 更新後（動的）: スクリプトを実際に実行して終了コード 0 を確認

./infra/e2e-demo/favnir4-showcase/scripts/run-showcase.sh
# 期待: "SAP Real-World Platform showcase: ALL PASSED"
# 期待: exit code 0
```

`driver.rs` の `sap_showcase_script_exists` テストを静的確認から動的実行確認に更新する。

**修正ファイル**: `infra/e2e-demo/favnir4-showcase/scripts/run-showcase.sh`（動的実行版に更新）、`fav/src/driver.rs`

---

## v109.8.0 — GitHub Actions CI に Docker Compose 組み込み

`.github/workflows/e2e.yml` を追加し、
PR のたびに Docker Compose SAP mock を起動した E2E テストが自動実行されるようにする。

```yaml
# .github/workflows/e2e.yml
name: SAP E2E
on: [push, pull_request]

jobs:
  e2e:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - name: Install Rust
        uses: dtolnay/rust-toolchain@stable

      - name: Build fav
        run: cd fav && cargo build

      - name: Start SAP mock
        run: docker compose -f infra/e2e-demo/sap-odata/docker-compose.yml up -d sap-mock

      - name: Wait for mock
        run: |
          for i in $(seq 1 15); do
            curl -sf http://localhost:3000/A_BusinessPartner && break
            sleep 1
          done

      - name: Run E2E pipeline
        run: ./infra/e2e-demo/sap-odata/scripts/run-e2e-pipeline.sh

      - name: Run E2E serve
        run: ./infra/e2e-demo/sap-odata/scripts/run-e2e-serve.sh

      - name: Run showcase
        run: ./infra/e2e-demo/favnir4-showcase/scripts/run-showcase.sh

      - name: Teardown
        if: always()
        run: docker compose -f infra/e2e-demo/sap-odata/docker-compose.yml down
```

**修正ファイル**: `.github/workflows/e2e.yml`（新規）、`fav/src/driver.rs`

---

## v109.9.0 — コードフリーズ・最終確認（全 CI E2E PASS 確認）

本スプリントの全成果を確認し、v110.0.0 宣言に備える。

**確認項目**:

- `cargo test -- --test-threads=1` で 4,496 tests pass を確認する
- `cargo clippy --locked -- -D warnings` が pass することを確認する
- `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する
- `.github/workflows/e2e.yml` が存在することを確認する
- `infra/e2e-demo/sap-odata/scripts/run-e2e-pipeline.sh` が存在することを確認する
- `infra/e2e-demo/sap-odata/scripts/run-e2e-serve.sh` が存在することを確認する
- `infra/e2e-demo/sap-odata/scripts/run-e2e-csrf.sh` が存在することを確認する
- `infra/e2e-demo/sap-odata/scripts/run-e2e-pagination.sh` が存在することを確認する
- Docker 環境で `run-showcase.sh` が実際に「ALL PASSED」を出力することを確認する（手動）
- v109.1〜v109.8 の全 `mod vXXXXX_tests` に `#[cfg(test)]` が付与されていることを確認する

**修正ファイル**: `fav/src/driver.rs`、`roadmap-v109.1-v110.0.md`（本ファイルの Status 更新）

---

## v110.0.0 — SAP Platform 2.0 宣言 ★大クリーンアップ

### 宣言文

> 「Favnir SAP Platform が、検証済みのプラットフォームになった。
>
>  Docker Compose が SAP mock を起動し、
>  `fav run` が OData エンドポイントに接続し、
>  `fav serve` が REST API を公開し、
>  `fav doctor --sap` が全チェックをパスし、
>  `run-showcase.sh` が実際に全層を走り抜ける。
>
>  そして GitHub Actions が、PR のたびにそれを証明する。
>
>  設計だけでなく、動作が保証される——
>  これが、SAP Platform 2.0 である。」

### 作業内容

- `fav/Cargo.toml` の version を `109.0.0` → `110.0.0` に変更する
- `MILESTONE.md` に v110.0.0 エントリを追加する
- `CHANGELOG.md` に v110.0.0 エントリを追加する
- `fav/src/driver.rs` に `mod v110000_tests` を追加する（4 テスト）
  - `cargo_toml_version_is_110_0_0`
  - `changelog_has_v110_0_0`
  - `milestone_has_sap_platform_2`
  - `e2e_workflow_exists`（`.github/workflows/e2e.yml` の存在確認）
- 既存の `cargo_toml_version_is_XXX` テスト（全件）を `"109.0.0"` → `"110.0.0"` に一括更新する
- `cargo clean` を実施する（target/ 削除）
- `fav/tmp/hello.fav` が残っていることを確認する（cargo clean 後）
- `cargo test -- --test-threads=1` で 4,500 passed, 0 failures を確認する（clean ビルド後）
- `cargo build` で `./target/debug/fav` を再生成する
- `cargo clippy --locked -- -D warnings` が pass することを確認する
- `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する
- `versions/current.md` を v110.0.0 に更新し、次バージョン欄を v111.0.0 に設定する
- `roadmap-v109.1-v110.0.md` の Status を「完了」に更新する
- `roadmap-v105.1-v110.0.md` の v110.0.0 行および Status を「完了」に更新する

**修正ファイル**: `fav/Cargo.toml`、`MILESTONE.md`、`CHANGELOG.md`、`fav/src/driver.rs`、
`versions/current.md`、本ファイル、`roadmap-v105.1-v110.0.md`

---

## 完了条件（v110.0.0 時点）

- `cargo test -- --test-threads=1` で 4,500 passed, 0 failures（大クリーンアップ後）
- `CHANGELOG.md` に v110.0.0 エントリが存在する
- `MILESTONE.md` に `SAP Platform 2.0 宣言` が存在する
- `fav/Cargo.toml` の version が `110.0.0` である
- `.github/workflows/e2e.yml` が存在する（Docker Compose E2E CI）
- `infra/e2e-demo/sap-odata/scripts/run-e2e-pipeline.sh` が存在する
- `infra/e2e-demo/sap-odata/scripts/run-e2e-serve.sh` が存在する
- `infra/e2e-demo/sap-odata/scripts/run-e2e-csrf.sh` が存在する
- `infra/e2e-demo/sap-odata/scripts/run-e2e-pagination.sh` が存在する
- Docker 環境で `./infra/e2e-demo/favnir4-showcase/scripts/run-showcase.sh` が「ALL PASSED」を出力する（手動確認）
- `roadmap-v109.1-v110.0.md` の Status が「完了」
- `roadmap-v105.1-v110.0.md` の Status が「完了」（Era 全体完了）
- `versions/current.md` が v110.0.0 を指している
