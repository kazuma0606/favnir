# Roadmap v107.1.0 〜 v108.0.0 — Platform Hardening 1.0 宣言

Date: 2026-09-11
Status: 完了

マスターロードマップ: [roadmap-v105.1-v110.0.md](roadmap-v105.1-v110.0.md)

---

## 前提

- 直前完了: v107.0.0「Language Power 2.0 宣言」（tests = 4,434）（v106.6.0 スキップにより実績が 4,434 に繰り上がり）
- 本スプリントは SAP Platform Expansion Era の第 3 スプリント
- 目標: v108.0.0「Platform Hardening 1.0 宣言」（tests = 4,456）

### 着手前チェックリスト

- `versions/current.md` の最新安定版が v107.0.0 になっていることを確認する
- `fav/src/driver.rs` に `mod v107000_tests` が存在することを確認する
- `fav/Cargo.toml` の version が `107.0.0` であることを確認する
- `cargo test -- --test-threads=1` で 4,434 tests pass を確認する（v106.6.0 スキップ反映）
- `fav/tmp/hello.fav` が存在することを確認する

### スプリントの性格

SAP Platform Expansion Era の**信頼性・堅牢性強化スプリント（第 3 章）**。

v107.0.0 までに言語表現力が強化された。
本スプリントでは本番環境で必須となる信頼性基盤——
リトライポリシー・サーキットブレーカー・タイムアウト管理・
接続プーリング・レート制限・分散トレーシング——を実装し、
「Favnir SAP アプリが本番環境で安定動作できる」状態を目指す。

---

## バージョン一覧

| バージョン | 内容 | テスト数 | 状態 |
|---|---|---|---|
| v107.1.0 | `RetryPolicy` 型（指数バックオフ・ジッター・最大試行回数） | 4434+2=4436（v106.6.0 スキップ反映） | 完了 |
| v107.2.0 | サーキットブレーカー（`CircuitBreaker` — Open/Closed/Half-Open） | 4436+2=4438 | 完了 |
| v107.3.0 | タイムアウト管理（`fav.toml` グローバル設定 + ステージ別オーバーライド） | 4438+2=4440 | 完了 |
| v107.4.0 | SAP 接続プーリング（`ConnectionPool` — 同時接続数制限） | 4440+2=4442 | 完了 |
| v107.5.0 | レート制限（`RateLimiter` — トークンバケット方式） | 4442+2=4444 | 完了 |
| v107.6.0 | 分散トレーシング（OTel spans for SAP API calls） | 4444+2=4446 | 完了 |
| v107.7.0 | ヘルスチェックエンドポイント（`fav serve --health /health`） | 4446+2=4448 | 完了 |
| v107.8.0 | `fav bench --sap` 強化（リトライ込みの P95/P99 計測） | 4448+2=4450 | 完了 |
| v107.9.0 | コードフリーズ・最終確認 | 4450+2=4452 | 完了 |
| v108.0.0 | Platform Hardening 1.0 宣言 ★クリーンアップ | 4452+4=4456 | 未着手 |

---

## v107.1.0 — `RetryPolicy` 型

`RetryPolicy` を Favnir の first-class 型として定義し、
パイプラインステージに宣言的に付与できるようにする。
v105.7.0 で実装した `retry.with_backoff()` Rune の上位互換として機能する。

```favnir
stage FetchWithPolicy {
  retry RetryPolicy {
    max_attempts:  5
    base_delay_ms: 200
    max_delay_ms:  10000
    backoff:       exponential
    jitter:        true
    retryable_on:  [503, 429, 500]
  }
  bind result <- ctx.sap.get("/A_BusinessPartner?$top=100")
  Result.ok(result)
}
```

**修正ファイル**: `runes/sap-odata/retry_policy.fav`（新規）、`fav/src/driver.rs`

> **注**: v107.1.0 はスタブ実装。`retry RetryPolicy { ... }` ブロック構文（`ast.rs` / `parser.rs` 拡張）と
> vm.rs のリトライ実行ループは後続バージョンで本実装予定。

---

## v107.2.0 — サーキットブレーカー

SAP API が連続失敗した場合に自動遮断し、リカバリを待つサーキットブレーカーを実装する。
Open（遮断）→ Half-Open（試験）→ Closed（正常）の 3 状態遷移を管理する。

```favnir
stage FetchGuarded {
  circuit_breaker CircuitBreaker {
    failure_threshold:   5
    recovery_timeout_sec: 30
    half_open_max_calls: 2
  }
  bind result <- ctx.sap.get("/A_BusinessPartner?$top=10")
  Result.ok(result)
}
```

遮断中は即座に `Result.err("circuit open")` を返し、SAP への無用なリクエストを防ぐ。

**修正ファイル**: `runes/sap-odata/circuit_breaker.fav`（新規）、`fav/src/driver.rs`

---

## v107.3.0 — タイムアウト管理

`fav.toml` でグローバルタイムアウトを設定し、ステージごとにオーバーライドできる。
未設定のステージはグローバル値を継承する。

```toml
[sap]
timeout_ms = 5000  # グローバルデフォルト

[sap.timeouts]
fetch_large_dataset = 30000  # このステージのみ 30 秒
```

```favnir
stage FetchLargeDataset {
  timeout 30000ms
  bind result <- ctx.sap.get("/A_BusinessPartner?$top=10000")
  Result.ok(result)
}
```

**修正ファイル**: `runes/sap-odata/timeout_mgr.fav`（新規）、`fav/src/driver.rs`

> **注**: v107.3.0 はスタブ実装。`timeout Xms` ステージ構文（`ast.rs` / `parser.rs` 拡張）と
> `fav.toml` の `[sap.timeouts]` セクション解析は後続バージョンで本実装予定。

---

## v107.4.0 — SAP 接続プーリング

同時 SAP API コール数を制限する `ConnectionPool` を実装する。
過負荷防止と SAP 側のコネクション枯渇を防ぐ。

```favnir
import rune "sap-odata/pool"

stage FetchWithPool {
  bind conn   <- pool.acquire(ctx.sap, max_connections: 10)
  bind result <- conn.get("/A_BusinessPartner?$top=100")
  pool.release(conn)
  Result.ok(result)
}
```

`fav.toml` での設定:
```toml
[sap.pool]
max_connections = 10
idle_timeout_sec = 60
```

**修正ファイル**: `runes/sap-odata/pool.fav`（新規）、`fav/src/driver.rs`

> **注**: v107.4.0 はスタブ実装。`fav.toml` の `[sap.pool]` セクション解析と
> vm.rs のコネクション管理（同時接続数制限・idle タイムアウト）は後続バージョンで本実装予定。

---

## v107.5.0 — レート制限

トークンバケット方式の `RateLimiter` を実装する。
SAP の API レート制限（1分あたりのリクエスト数制限）に合わせた流量制御を行う。

```favnir
import rune "sap-odata/rate_limiter"

stage FetchRateLimited {
  bind limiter <- rate_limiter.create(requests_per_minute: 100)
  bind result  <- rate_limiter.call(limiter, fn {
    ctx.sap.get("/A_BusinessPartner?$top=10")
  })
  Result.ok(result)
}
```

制限超過時は自動的に待機し、許可されたら実行を再開する。

**修正ファイル**: `runes/sap-odata/rate_limiter.fav`（新規）、`fav/src/driver.rs`

---

## v107.6.0 — 分散トレーシング（OTel spans）

SAP API コールに OpenTelemetry のスパンを自動付与する。
既存の `!Otel` エフェクト（v83.x で実装済み）と統合する。

```favnir
stage FetchTracked {
  bind result <- ctx.sap.get("/A_BusinessPartner?$top=10")
  -- span が自動生成される:
  -- name: "sap.http.get"
  -- attributes: { "sap.endpoint": "/A_BusinessPartner", "sap.duration_ms": 245 }
  Result.ok(result)
}
```

`fav observe --traces` でスパン一覧を確認できる。

**修正ファイル**: `runes/sap-odata/tracing.fav`（新規）、`fav/src/driver.rs`

> **注**: v107.6.0 はスタブ実装。`sap_odata.fav` への OTel 自動計装統合と
> vm.rs の OTel スパン生成・伝播処理は後続バージョンで本実装予定。

---

## v107.7.0 — ヘルスチェックエンドポイント

`fav serve` に `--health <path>` オプションを追加し、
ヘルスチェック用エンドポイントを自動生成する。

```bash
$ fav serve api.fav --port 8080 --health /health

$ curl http://localhost:8080/health
{
  "status": "ok",
  "version": "107.0.0",
  "sap_connection": "ok",
  "uptime_sec": 42
}
```

Kubernetes / ECS の `livenessProbe` / `readinessProbe` に対応する。

**修正ファイル**: `runes/sap-odata/health_check.fav`（新規）、`fav/src/driver.rs`

> **注**: v107.7.0 はスタブ実装。`fav serve --health <path>` CLI オプションと
> HTTP ヘルスチェックレスポンス生成は後続バージョンで本実装予定。

---

## v107.8.0 — `fav bench --sap` 強化

`fav bench --sap` にリトライ・タイムアウト・サーキットブレーカーを考慮した
P95/P99 計測を追加する。

```bash
$ fav bench --sap --suite hardening

SAP Hardening Benchmark
  BP fetch (5 retry, backoff):    p50=234ms  p95=890ms  p99=1.8s
  CircuitBreaker open trigger:     3.2s to open  (5 failures)
  ConnectionPool (10 conns, 50rps): avg=312ms  queue_wait=45ms
  RateLimiter (100rpm):            throttled=12/min  wait_avg=180ms
```

**修正ファイル**: `runes/sap-odata/bench_sap.fav`（新規）、`fav/src/driver.rs`

> **注**: v107.8.0 はスタブ実装。`fav bench --sap --suite hardening` CLI オプションと
> P95/P99 計測アルゴリズムは後続バージョンで本実装予定。

---

## v107.9.0 — コードフリーズ・最終確認

本スプリントの成果を確認し、v108.0.0 宣言に備える。

**確認項目**:

- `cargo test -- --test-threads=1` で 4,452 tests pass を確認する
- `cargo clippy --locked -- -D warnings` が pass することを確認する
- `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する
- `RetryPolicy` キーワードが `fav/src/ast.rs` に存在することを確認する
- `runes/sap-odata/circuit_breaker.fav` が存在することを確認する
- `runes/sap-odata/pool.fav` が存在することを確認する
- `runes/sap-odata/rate_limiter.fav` が存在することを確認する
- v107.1〜v107.8 の全 `mod vXXXXX_tests` に `#[cfg(test)]` が付与されていることを確認する

**修正ファイル**: `fav/src/driver.rs`、`roadmap-v107.1-v108.0.md`（本ファイルの Status 更新）、`roadmap-v105.1-v110.0.md`（v107.9.0 行を「完了」に更新）

---

## v108.0.0 — Platform Hardening 1.0 宣言 ★クリーンアップ

### 宣言文

> 「Favnir SAP アプリが、本番環境の障害に耐えられるようになった。
>  リトライポリシー・サーキットブレーカー・タイムアウト管理・
>  接続プーリング・レート制限・分散トレーシング——
>  これらが Favnir の宣言的構文で記述でき、
>  自動的に本番グレードの信頼性が得られる。
>  Platform Hardening 1.0 宣言。」

### 作業内容

- `fav/Cargo.toml` の version を `107.0.0` → `108.0.0` に変更する
- `MILESTONE.md` に v108.0.0 エントリを追加する
- `CHANGELOG.md` に v108.0.0 エントリを追加する
- `fav/src/driver.rs` に `mod v108000_tests` を追加する（4 テスト）
  - `cargo_toml_version_is_108_0_0`
  - `changelog_has_v108_0_0`
  - `milestone_has_platform_hardening`
  - `retry_policy_in_ast`
- 既存の `cargo_toml_version_is_XXX` テスト（全件）を `"107.0.0"` → `"108.0.0"` に一括更新する
- `cargo clean` を実施する（target/ 削除）
- `cargo test -- --test-threads=1` で 4,456 passed, 0 failures を確認する（clean ビルド後）
- `cargo clippy --locked -- -D warnings` が pass することを確認する
- `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する
- `versions/current.md` を v108.0.0 に更新する
- `roadmap-v107.1-v108.0.md` の Status を「完了」に更新する
- `roadmap-v105.1-v110.0.md` の v108.0.0 行を「完了」に更新する

**修正ファイル**: `fav/Cargo.toml`、`MILESTONE.md`、`CHANGELOG.md`、`fav/src/driver.rs`、
`versions/current.md`、本ファイル、`roadmap-v105.1-v110.0.md`

---

## 完了条件（v108.0.0 時点）

- `cargo test -- --test-threads=1` で 4,456 passed, 0 failures（大クリーンアップ後）
- `CHANGELOG.md` に v108.0.0 エントリが存在する
- `MILESTONE.md` に `Platform Hardening 1.0 宣言` が存在する
- `fav/Cargo.toml` の version が `108.0.0` である
- `RetryPolicy` が `fav/src/ast.rs` に存在する
- `runes/sap-odata/circuit_breaker.fav` が存在する
- `runes/sap-odata/pool.fav` が存在する
- `runes/sap-odata/rate_limiter.fav` が存在する
- `roadmap-v107.1-v108.0.md` の Status が「完了」
- `roadmap-v105.1-v110.0.md` の v108.0.0 行が「完了」
- `versions/current.md` が v108.0.0 を指している
