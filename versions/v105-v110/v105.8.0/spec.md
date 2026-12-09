# v105.8.0 Spec — SAP メトリクス収集

Date: 2026-09-12
Status: 計画中

---

## Background

SAP OData API 呼び出しの品質を監視するためには、API コール数・レイテンシ・エラー率を収集・可視化する仕組みが必要である。
本格的な `fav observe --sap` リアルタイムダッシュボードは Sprint 3（v108.0）で完成させる計画だが、
本バージョンでは「メトリクス付き SAP リクエスト」の基礎 Rune を
`runes/sap-odata/metrics.fav` として実装する。

v105.7.0 でエラーリカバリ（`retry.fav`）を追加した。
本バージョンでは SAP API 呼び出しの観測可能性（Observability）基盤を構築する。

---

## Goals

- `runes/sap-odata/metrics.fav` を新規作成し、`metrics_tracked` / `metrics_observe_summary` 関数を公開する
- `mod v105800_tests` を `driver.rs` に追加し、2 テストで各関数の存在を確認する
- `CHANGELOG.md` に v105.8.0 エントリを追加する

---

## Syntax / API Examples

```favnir
import rune "sap-odata/metrics"

-- v105.8.0 スタブ: パスとラベルを渡してメトリクス付きリクエストを実行する
stage FetchWithMetrics {
  bind result <- metrics.metrics_tracked("/A_BusinessPartner?$top=10", "bp_fetch")
  Result.ok(result)
}

pipeline MetricsFetch = FetchWithMetrics
```

**ロードマップ記述との差異**:
- ロードマップでは `metrics.tracked(ctx.sap, "/...", label: "bp_fetch")` という `ctx.sap` + 名前付き引数形式・関数名 `tracked` を記述していたが、v105.8.0 はスタブ実装のため `metrics_tracked(path, label)` という関数形式・位置引数で提供する。関数名を `tracked` → `metrics_tracked` に変更した（モジュール内命名規約 `batch_*` / `session_*` / `retry_*` に準拠）。ロードマップのコードサンプル・v105.9.0 確認条件・v106.0.0 完了条件はすべて `metrics_tracked` に修正済み。
- ロードマップの v105.8.0 セクションに記載されている `fav observe --sap --last 1h` の CLI 出力例は将来イメージであり、**v105.8.0 スコープには含まない**。`fav observe --sap` リアルタイム集計・ダッシュボードは後続バージョン（Sprint 3 / v108.0）で実装予定。
- **型昇格マイグレーション方針**: `metrics_tracked` の引数シグネチャは v108.0 昇格時に `ctx.sap` + 名前付き引数形式に破壊的変更する予定。後方互換は保たずバージョン間の移行ガイドを CHANGELOG に記載する。

### `metrics.fav` 公開 API（v105.8.0 スコープ）

```favnir
-- SAP OData パスへの GET リクエストをメトリクス付きで実行する
-- path: OData エンティティパス（例: "/A_BusinessPartner?$top=10"）
-- label: メトリクス収集ラベル（例: "bp_fetch"）
-- NOTE: v105.8.0 はスタブ実装。後続バージョンで ctx.sap を受け取り実際のメトリクスを収集する実装に昇格予定。
public fn metrics_tracked(path: String, label: String) -> Result<String, String>

-- ラベル単位のメトリクスサマリーを返す（コール数・平均レイテンシ・エラー数）
-- label: メトリクス収集ラベル（例: "bp_fetch"）
-- NOTE: v105.8.0 はスタブ実装。後続バージョンで実際の集計データを返す実装に昇格予定。戻り型も SummaryRecord 等の構造型に変更予定。
public fn metrics_observe_summary(label: String) -> String
```

---

## Files to Modify

| ファイル | 変更種別 | 内容 |
|---|---|---|
| `runes/sap-odata/metrics.fav` | 新規作成 | `metrics_tracked` / `metrics_observe_summary` 関数実装 |
| `fav/src/driver.rs` | 更新 | `mod v105800_tests` 追加（2 テスト） |
| `CHANGELOG.md` | 更新 | v105.8.0 エントリ追加 |
| `versions/current.md` | 更新 | 進行中バージョンを v105.8.0 に更新 |

**Note**: `fav/Cargo.toml` の version は `105.0.0` のまま維持する。

---

## Success Criteria

- `cargo test v105800` で 2/2 PASS
- `cargo test -- --test-threads=1` で 4,408 passed, 0 failures
- `runes/sap-odata/metrics.fav` が存在し `public fn metrics_tracked` と `public fn metrics_observe_summary` を含む
- `CHANGELOG.md` に v105.8.0 エントリが存在すること
- `versions/current.md` が v105.8.0 を指していること

---

## Error Codes

新規エラーコードなし。
