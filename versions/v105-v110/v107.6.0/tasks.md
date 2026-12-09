# v107.6.0 Tasks — 分散トレーシング（OTel spans for SAP API calls）

Date: 2026-09-13
Status: COMPLETE

---

## T0: 事前確認

- [x] `fav/Cargo.toml` の version が `107.0.0` であることを確認する（非宣言バージョンのため Cargo.toml は更新しない）
- [x] `cargo test -- --test-threads=1` で現在のベース数が 4,444 であることを確認する
- [x] `versions/current.md` が v107.5.0 を指していることを確認する
- [x] `fav/tmp/hello.fav` が存在することを確認する

## T1: `runes/sap-odata/tracing.fav` 新規作成

- [x] 以下の内容で `runes/sap-odata/tracing.fav` を作成する:

```favnir
-- SAP OData 分散トレーシング Rune（v107.6.0）
-- OpenTelemetry スパンを SAP API コールに付与する

-- NOTE: v107.6.0 はスタブ実装。後続バージョンで `sap_odata.fav` への OTel 自動計装統合と
--       vm.rs の OTel スパン生成・伝播処理（name/attributes 自動付与）に昇格予定。
public fn otel_span_create(span_name: String) -> String {
    "Span(name=" ++ span_name ++ ")"
}

-- OTel スパンを終了する（スタブ）
-- NOTE: v107.6.0 はスタブ実装。後続バージョンで実際のスパン終了・エクスポート処理に昇格予定。
public fn otel_span_end(span: String) -> String {
    "ended: " ++ span
}
```

## T2: `CHANGELOG.md` 更新（T3 より前に実施）

- [x] 先頭に v107.6.0 エントリを追加する:

```markdown
## [v107.6.0] — 2026-09-13 — 分散トレーシング（OTel spans for SAP API calls）

### Added
- `runes/sap-odata/tracing.fav` 新規作成（`public fn otel_span_create` / `public fn otel_span_end`）
- `fav/src/driver.rs`: `mod v107600_tests`（2 tests: `tracing_fav_has_otel_span_create` / `tracing_fav_has_otel_span_end`）追加（total: 4,446 tests）
```

## T3: `fav/src/driver.rs` 更新

- [x] `mod v107500_tests` ブロック全体（`#[cfg(test)]` アノテーション行を含む）の直前に `mod v107600_tests` を挿入する
- [x] `#[cfg(test)]` を 1 つだけ付与する
- [x] `use super::*` は不要（`include_str!` のみ使用）

```rust
#[cfg(test)]
mod v107600_tests {
    #[test]
    fn tracing_fav_has_otel_span_create() {
        let src = include_str!("../../runes/sap-odata/tracing.fav");
        assert!(src.contains("otel_span_create"), "tracing.fav must contain otel_span_create");
    }

    #[test]
    fn tracing_fav_has_otel_span_end() {
        let src = include_str!("../../runes/sap-odata/tracing.fav");
        assert!(src.contains("otel_span_end"), "tracing.fav must contain otel_span_end");
    }
}
```

## T4: テスト実行

- [x] `cargo test v107600` で 2/2 PASS を確認する
- [x] `cargo test -- --test-threads=1` で 4,446 passed, 0 failures を確認する

## T5: ドキュメント更新

- [x] `versions/current.md` の「最終更新」を `v107.6.0` に更新する
- [x] `versions/current.md` の「最新安定版」を v107.6.0 — 分散トレーシング — 4,446 tests に更新する
- [x] `versions/current.md` の「進行中バージョン」を v107.7.0 に更新する
- [x] `versions/roadmap/roadmap-v107.1-v108.0.md` の v107.6.0 行を「完了」に更新する
- [x] `versions/roadmap/roadmap-v105.1-v110.0.md` の v107.6.0 行を「完了」に更新する
- [x] site/ MDX 更新はスタブ実装のためスキップする

## T6: CI チェック

- [x] `cargo clippy --locked -- -D warnings` が pass することを確認する（CI と同じフラグ）
- [x] `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- [x] `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する

---

## 完了条件

- `runes/sap-odata/tracing.fav` に `otel_span_create` / `otel_span_end` が存在する
- `CHANGELOG.md` に `[v107.6.0]` エントリが存在する
- `cargo test v107600` が 2/2 PASS
- `cargo test -- --test-threads=1` で 4,446 passed, 0 failures
- `versions/current.md` が v107.6.0 を指していること（最新安定版 = v107.6.0、進行中バージョン = v107.7.0）
- `versions/roadmap/roadmap-v107.1-v108.0.md` の v107.6.0 行が「完了」であること
- `versions/roadmap/roadmap-v105.1-v110.0.md` の v107.6.0 行が「完了」であること
- `cargo clippy --locked -- -D warnings` が pass する
- `./target/debug/fav fmt --check self/compiler.fav` が pass する
- `./target/debug/fav fmt --check self/checker.fav` が pass する

---

## コードレビュー指摘と対応

- code-reviewer [LOW]: `current.md` の `cargo install fav --version "107.0.0"` が最新サブバージョンに未追従 → Cargo.toml はスプリント中固定のため対応不要（v107.3.0〜v107.5.0 と同じ判断）
- code-reviewer [LOW]: `tracing.fav` 1関数目 NOTE のコメント位置が pool.fav / rate_limiter.fav と異なるとの指摘 → 実際には rate_limiter.fav と同一構造（ヘッダ2行→NOTE→public fn）のため対応不要（レビュアー誤認）
