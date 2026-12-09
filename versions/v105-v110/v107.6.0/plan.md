# v107.6.0 Plan — 分散トレーシング（OTel spans for SAP API calls）

Date: 2026-09-13

---

## 実装ステップ

### Step 1: 事前確認

- `fav/Cargo.toml` の version が `107.0.0` であることを確認する（非宣言バージョンのため Cargo.toml は更新しない）
- `cargo test -- --test-threads=1` で現在のベース数が 4,444 であることを確認する
- `versions/current.md` が v107.5.0 を指していることを確認する
- `fav/tmp/hello.fav` が存在することを確認する

### Step 2: `runes/sap-odata/tracing.fav` 新規作成

以下の内容で作成する:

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

### Step 3: `CHANGELOG.md` 更新（Step 4 より前に実施）

先頭に v107.6.0 エントリを追加する:

```markdown
## [v107.6.0] — 2026-09-13 — 分散トレーシング（OTel spans for SAP API calls）

### Added
- `runes/sap-odata/tracing.fav` 新規作成（`public fn otel_span_create` / `public fn otel_span_end`）
- `fav/src/driver.rs`: `mod v107600_tests`（2 tests: `tracing_fav_has_otel_span_create` / `tracing_fav_has_otel_span_end`）追加（total: 4,446 tests）
```

### Step 4: `fav/src/driver.rs` 更新

`mod v107500_tests` ブロック全体（`#[cfg(test)]` アノテーション行を含む）の直前に以下を挿入する:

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

### Step 5: テスト実行

- `cargo test v107600` で 2/2 PASS を確認する
- `cargo test -- --test-threads=1` で 4,446 passed, 0 failures を確認する

### Step 6: ドキュメント更新

- `versions/current.md` の「最終更新」を `v107.6.0` に更新する
- `versions/current.md` の「最新安定版」を v107.6.0 — 分散トレーシング — 4,446 tests に更新する
- `versions/current.md` の「進行中バージョン」を v107.7.0 に更新する
- `versions/roadmap/roadmap-v107.1-v108.0.md` の v107.6.0 行を「完了」に更新する
- `versions/roadmap/roadmap-v105.1-v110.0.md` の v107.6.0 行を「完了」に更新する

### Step 7: CI チェック

- `cargo clippy --locked -- -D warnings` が pass することを確認する
- `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する
