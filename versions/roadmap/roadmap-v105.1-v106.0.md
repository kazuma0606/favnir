# Roadmap v105.1.0 〜 v106.0.0 — SAP Advanced Integration 1.0 宣言

Date: 2026-09-11
Status: 完了

マスターロードマップ: [roadmap-v105.1-v110.0.md](roadmap-v105.1-v110.0.md)

---

## 前提

- 直前完了: v105.0.0「SAP Real-World Platform 1.0 宣言」（tests = 4,392）
- 本スプリントは SAP Platform Expansion Era の第 1 スプリント
- 目標: v106.0.0「SAP Advanced Integration 1.0 宣言」（tests = 4,414）

### 着手前チェックリスト

- `versions/current.md` の最新安定版が v105.0.0 になっていることを確認する
- `fav/src/driver.rs` に `mod v105000_tests` が存在することを確認する
- `fav/Cargo.toml` の version が `105.0.0` であることを確認する
- `cargo test -- --test-threads=1` で 4,392 tests pass を確認する
- `fav/tmp/hello.fav` が存在することを確認する

### スプリントの性格

SAP Platform Expansion Era の**高度統合パターン実装スプリント（第 1 章）**。

v105.0.0 までに「動く SAP クライアント」は完成した。
本スプリントでは本番 SAP 環境で実際に必要となる高度パターン――
$batch・Deep Insert・Change Set・マルチシステム・マルチテナント・
セッション管理・エラーリカバリ・メトリクス収集――を順次実装し、
「高度な SAP 統合が Favnir で書ける」状態を宣言する。

また v105.1.0 では v105.0.0 コードレビューで判明した技術的負債
（`driver.rs` アサーションメッセージの旧バージョン番号残存、
`std::fs::read_to_string` の並列テスト非対応）を先に解消する。

---

## バージョン一覧

| バージョン | 内容 | テスト数 | 状態 |
|---|---|---|---|
| v105.1.0 | driver.rs 技術的負債解消 + `$batch` リクエスト Rune | 4392+2=4394 | 完了 |
| v105.2.0 | Deep Insert（ネストエンティティを 1 回の POST で作成） | 4394+2=4396 | 完了 |
| v105.3.0 | Change Set（トランザクショナルバッチ — アトミック write） | 4396+2=4398 | 完了 |
| v105.4.0 | マルチシステム接続（複数 SAP 環境を `fav.toml` で切り替え） | 4398+2=4400 | 完了 |
| v105.5.0 | マルチテナント対応（SAP クライアントコードの動的切り替え） | 4400+2=4402 | 完了 |
| v105.6.0 | SAP セッション管理（Bearer トークンキャッシュ・セッション再利用） | 4402+2=4404 | 完了 |
| v105.7.0 | SAP エラーリカバリ基礎（指数バックオフリトライ・フォールバック Rune） | 4404+2=4406 | 完了 |
| v105.8.0 | SAP メトリクス収集（API コール数・レイテンシを `fav observe` で追跡） | 4406+2=4408 | 完了 |
| v105.9.0 | コードフリーズ・最終確認 | 4408+2=4410 | 未着手 |
| v106.0.0 | SAP Advanced Integration 1.0 宣言 ★クリーンアップ | 4410+4=4414 | 未着手 |

---

## v105.1.0 — driver.rs 技術的負債解消 + `$batch` リクエスト

### 技術的負債解消（v105.0.0 コードレビュー対応）

v105.0.0 の code-reviewer で判明した以下の問題を解消する。

**[HIGH] `#[cfg(test)]` 欠落（v100.1〜v104.0 の 15 モジュール）**
```
mod v100100_tests, v100200_tests, v100300_tests, v100400_tests,
    v100500_tests, v100600_tests, v100700_tests, v100800_tests,
    v100900_tests, v101000_tests, v101100_tests, v101200_tests,
    v101300_tests, v101400_tests, v104000_tests
```
→ 全 15 モジュールの直前行に `#[cfg(test)]` を追加する。

**[HIGH] アサーションメッセージの旧バージョン番号残存**

`cargo_toml_version_is_XXX` テスト群の assertion message が
`"Cargo.toml must be 103.x.0"` 等の旧番号のまま。
→ 全件を `"Cargo.toml must be 105.0.0"` に統一する。

**[MED] `v100000_tests` の `std::fs::read_to_string` が並列テストで失敗**

`set_current_dir` を使うテストと並列実行されると CWD がずれ NotFound エラー。
→ `include_str!("../../CHANGELOG.md")` / `include_str!("../../MILESTONE.md")` /
`include_str!("../../README.md")` に変換する。

### `$batch` リクエスト Rune

SAP OData $batch API を使って複数リクエストを 1 HTTP 呼び出しで送信する。

```favnir
import rune "sap-odata/batch"

stage FetchMultiple {
  bind results <- batch.execute(ctx.sap, [
    batch.get("/A_BusinessPartner?$top=10"),
    batch.get("/A_SalesOrder?$top=10"),
    batch.get("/A_Material?$top=10")
  ])
  Result.ok(results)
}

pipeline BatchFetch = FetchMultiple
```

**修正ファイル**: `runes/sap-odata/batch.fav`（新規）、`fav/src/driver.rs`

---

## v105.2.0 — Deep Insert

ヘッダーと明細を 1 回の POST で同時作成する Deep Insert を実装する。

```favnir
import rune "sap-odata/deep_insert"

stage CreateOrderWithItems {
  bind order <- deep_insert.post(ctx.sap, "/A_SalesOrder", {
    SoldToParty: "1000001",
    to_Item: [
      { Material: "MAT-001", OrderQuantity: 10.0 },
      { Material: "MAT-002", OrderQuantity: 5.0 }
    ]
  })
  Result.ok(order)
}

pipeline DeepInsertOrder = CreateOrderWithItems
```

**修正ファイル**: `runes/sap-odata/deep_insert.fav`（新規）、`fav/src/driver.rs`

---

## v105.3.0 — Change Set（トランザクショナルバッチ）

$batch 内の Change Set を使い、複数の write 操作をアトミックに実行する。
一部失敗した場合はすべてロールバックされる。

```favnir
import rune "sap-odata/batch"

stage AtomicUpdate {
  bind result <- batch.change_set(ctx.sap, [
    batch.patch("/A_BusinessPartner('1000001')", { BusinessPartnerName: "New Name" }),
    batch.post("/A_SalesOrder", { SoldToParty: "1000001", RequestedDeliveryDate: "2026-12-31" })
  ])
  Result.ok(result)
}

pipeline AtomicBatch = AtomicUpdate
```

**修正ファイル**: `runes/sap-odata/batch.fav`（更新: `change_set` 関数追加）、`fav/src/driver.rs`

---

## v105.4.0 — マルチシステム接続

複数の SAP 環境（開発・本番・別会社コード）を `fav.toml` で定義し、
パイプライン内で切り替えて使用できるようにする。

```toml
[sap.systems.dev]
base_url = "${SAP_DEV_URL}"
auth     = "basic"

[sap.systems.prod]
base_url = "${SAP_PROD_URL}"
auth     = "bearer"
```

```favnir
stage FetchFromDev {
  bind result <- ctx.sap.system("dev").get("/A_BusinessPartner?$top=5")
  Result.ok(result)
}

pipeline MultisystemFetch = FetchFromDev
```

**修正ファイル**: `runes/sap-odata/sap_odata.fav`（更新: `system()` メソッド追加）、`fav/src/driver.rs`

---

## v105.5.0 — マルチテナント対応

SAP クライアントコード（`sap-client`）を動的に切り替えるマルチテナント対応を実装する。
クライアントコードはヘッダーまたは環境変数で指定する。

```favnir
stage FetchForTenant {
  bind tenant_id   <- ctx.env.get("TENANT_ID")
  bind client_code <- ctx.sap.tenant_client_code(tenant_id)
  bind result      <- ctx.sap.with_client(client_code).get("/A_BusinessPartner?$top=5")
  Result.ok(result)
}

pipeline MultitenantFetch = FetchForTenant
```

**修正ファイル**: `runes/sap-odata/sap_odata.fav`（更新: `with_client()` メソッド追加）、`fav/src/driver.rs`

---

## v105.6.0 — SAP セッション管理

Bearer トークンのキャッシュ（有効期限管理）と SAP セッション再利用を実装する。
毎リクエストでトークン取得するオーバーヘッドを解消する。

```favnir
import rune "sap-odata/session"

stage FetchWithSession {
  bind sess   <- session.create(ctx.sap, ttl_seconds: 3600)
  bind result <- sess.get("/A_BusinessPartner?$top=100")
  Result.ok(result)
}

pipeline SessionFetch = FetchWithSession
```

**セッション仕様**:
- `session.create(ctx.sap, ttl_seconds)` → セッションオブジェクトを生成
- セッションはトークンを内部にキャッシュし TTL 内は再取得しない
- TTL 切れで自動的に再取得

**修正ファイル**: `runes/sap-odata/session.fav`（新規）、`fav/src/driver.rs`

---

## v105.7.0 — SAP エラーリカバリ基礎

指数バックオフ付きリトライと、フォールバック処理の Rune を実装する。
本格的なリトライポリシーは Sprint 3（v108.0）で完成させる。

```favnir
import rune "sap-odata/retry"

stage FetchWithRetry {
  bind result <- retry.retry_with_backoff("/A_BusinessPartner?$top=10", 3, 500)
  Result.ok(result)
}

stage FetchWithFallback {
  bind result <- retry.retry_with_fallback("/A_BusinessPartner?$top=10", "[]")
  Result.ok(result)
}

pipeline RetryFetch    = FetchWithRetry
pipeline FallbackFetch = FetchWithFallback
```

**修正ファイル**: `runes/sap-odata/retry.fav`（新規）、`fav/src/driver.rs`

---

## v105.8.0 — SAP メトリクス収集

SAP API コール数・レイテンシ・エラー率を `fav observe` で追跡できるよう
メトリクス収集 Rune を実装する。

```favnir
import rune "sap-odata/metrics"

stage FetchWithMetrics {
  bind result <- metrics.metrics_tracked("/A_BusinessPartner?$top=10", "bp_fetch")
  Result.ok(result)
}

pipeline MetricsFetch = FetchWithMetrics
```

```bash
$ fav observe --sap --last 1h
SAP Metrics (last 1h)
  bp_fetch     calls=142  avg=234ms  p95=480ms  errors=2 (1.4%)
  order_fetch  calls=87   avg=312ms  p95=620ms  errors=0 (0.0%)
```

**修正ファイル**: `runes/sap-odata/metrics.fav`（新規）、`fav/src/driver.rs`

---

## v105.9.0 — コードフリーズ・最終確認

本スプリントの成果を確認し、v106.0.0 宣言に備える。

**確認項目**:

- `cargo test -- --test-threads=1` で 4,410 tests pass を確認する
- `cargo clippy --locked -- -D warnings` が pass することを確認する
- `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する
- `runes/sap-odata/batch.fav` が存在し、`batch_execute` と `batch_change_set` を公開していることを確認する
- `runes/sap-odata/deep_insert.fav` が存在し、`post` を公開していることを確認する
- `runes/sap-odata/session.fav` が存在し、`session_create` を公開していることを確認する
- `runes/sap-odata/retry.fav` が存在し、`retry_with_backoff` と `retry_with_fallback` を公開していることを確認する
- `runes/sap-odata/metrics.fav` が存在し、`metrics_tracked` と `metrics_observe_summary` を公開していることを確認する
- v105.1〜v105.8 の全 `mod vXXXXX_tests` に `#[cfg(test)]` が付与されていることを確認する

**修正ファイル**: `fav/src/driver.rs`、`roadmap-v105.1-v106.0.md`（本ファイルの Status 更新）

---

## v106.0.0 — SAP Advanced Integration 1.0 宣言 ★クリーンアップ

### 宣言文

> 「Favnir で本番 SAP 環境に必要な高度な統合パターンがすべて書けるようになった。
>  $batch・Deep Insert・Change Set による効率的な API 操作、
>  マルチシステム・マルチテナント対応による柔軟な環境管理、
>  セッション管理・エラーリカバリ・メトリクス収集による信頼性の基盤——
>  これらを Favnir の宣言的パイプラインで簡潔に表現できる。
>  SAP Advanced Integration 1.0 宣言。」

### 作業内容

- `fav/Cargo.toml` の version を `105.0.0` → `106.0.0` に変更する
- `MILESTONE.md` に v106.0.0 エントリを追加する
- `CHANGELOG.md` に v106.0.0 エントリを追加する
- `fav/src/driver.rs` に `mod v106000_tests` を追加する（4 テスト）
  - `cargo_toml_version_is_106_0_0`
  - `changelog_has_v106_0_0`
  - `milestone_has_sap_advanced_integration`
  - `sap_batch_rune_exists`
- 既存の `cargo_toml_version_is_XXX` テスト（全件）を `"105.0.0"` → `"106.0.0"` に一括更新する
- `cargo clean` を実施する（target/ 削除）
- `cargo test -- --test-threads=1` で 4,414 passed, 0 failures を確認する（clean ビルド後）
- `cargo clippy --locked -- -D warnings` が pass することを確認する
- `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する
- `versions/current.md` を v106.0.0 に更新する
- `roadmap-v105.1-v106.0.md` の Status を「完了」に更新する
- `roadmap-v105.1-v110.0.md` の v106.0.0 行を「完了」に更新する

**修正ファイル**: `fav/Cargo.toml`、`MILESTONE.md`、`CHANGELOG.md`、`fav/src/driver.rs`、
`versions/current.md`、本ファイル、`roadmap-v105.1-v110.0.md`

---

## 完了条件（v106.0.0 時点）

- `cargo test -- --test-threads=1` で 4,414 passed, 0 failures（大クリーンアップ後）
- `CHANGELOG.md` に v106.0.0 エントリが存在する
- `MILESTONE.md` に `SAP Advanced Integration 1.0 宣言` が存在する
- `fav/Cargo.toml` の version が `106.0.0` である
- `runes/sap-odata/batch.fav` が存在する（`batch_execute`・`batch_change_set` を公開）
- `runes/sap-odata/deep_insert.fav` が存在する（`post` を公開）
- `runes/sap-odata/session.fav` が存在する（`session_create` を公開）
- `runes/sap-odata/retry.fav` が存在する（`retry_with_backoff`・`retry_with_fallback` を公開）
- `runes/sap-odata/metrics.fav` が存在する（`metrics_tracked` を公開）
- `roadmap-v105.1-v106.0.md` の Status が「完了」
- `roadmap-v105.1-v110.0.md` の v106.0.0 行が「完了」
- `versions/current.md` が v106.0.0 を指している
