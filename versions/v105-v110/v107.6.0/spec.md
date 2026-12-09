# v107.6.0 Spec — 分散トレーシング（OTel spans for SAP API calls）

Date: 2026-09-13
Status: 計画中

---

## Background

v107.5.0 でレート制限スタブ Rune を実装した。
v107.6.0 では SAP API コールに OpenTelemetry のスパンを自動付与する分散トレーシング機能を
Rune レベルで提供する。`fav observe --traces` でスパン一覧を確認できる。

> **注**: v107.6.0 はスタブ実装。`sap_odata.fav` への OTel 自動計装統合と
> vm.rs の OTel スパン生成・伝播処理は後続バージョンで本実装予定。
> `fav observe --traces` コマンドによるスパン一覧確認も後続バージョンのスコープ（本バージョンではスコープ外）。
> 本バージョンでは `runes/sap-odata/tracing.fav` に 2 つの public stub 関数を実装する。

**テスト数**: 4,444（v107.5.0 実績）+ 2 = **4,446**

---

## Goals

1. `runes/sap-odata/tracing.fav` を新規作成する
   - `public fn otel_span_create(span_name: String) -> String`
   - `public fn otel_span_end(span: String) -> String`
2. `fav/src/driver.rs` に `mod v107600_tests`（2 tests）を追加する
3. `CHANGELOG.md` に v107.6.0 エントリを追加する
4. 両ロードマップの v107.6.0 行を「完了」に更新する

---

## Syntax / API（スタブ実装）

```favnir
-- runes/sap-odata/tracing.fav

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

ロードマップの最終形（後続バージョンで実装予定）:

```favnir
stage FetchTracked {
  bind result <- ctx.sap.get("/A_BusinessPartner?$top=10")
  -- span が自動生成される:
  -- name: "sap.http.get"
  -- attributes: { "sap.endpoint": "/A_BusinessPartner", "sap.duration_ms": 245 }
  Result.ok(result)
}
```

---

## Tests（mod v107600_tests）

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

---

## Error Codes

なし

---

## Success Criteria

- `runes/sap-odata/tracing.fav` に `otel_span_create` / `otel_span_end` が存在する
- `CHANGELOG.md` に `[v107.6.0]` エントリが存在する
- `cargo test v107600` が 2/2 PASS
- `cargo test -- --test-threads=1` で 4,446 passed, 0 failures
- `versions/current.md` が v107.6.0 を指していること
- `versions/roadmap/roadmap-v107.1-v108.0.md` の v107.6.0 行が「完了」であること
- `versions/roadmap/roadmap-v105.1-v110.0.md` の v107.6.0 行が「完了」であること
- `cargo clippy --locked -- -D warnings` が pass する
- `./target/debug/fav fmt --check self/compiler.fav` が pass する
- `./target/debug/fav fmt --check self/checker.fav` が pass する

---

## Files to Modify

| ファイル | 変更内容 |
|---|---|
| `runes/sap-odata/tracing.fav` | 新規作成（`otel_span_create` / `otel_span_end`） |
| `fav/src/driver.rs` | `mod v107600_tests` 追加（2 tests） |
| `CHANGELOG.md` | v107.6.0 エントリ追加 |
| `versions/current.md` | 最終更新・最新安定版・進行中バージョンを v107.6.0 に更新 |
| `versions/roadmap/roadmap-v107.1-v108.0.md` | v107.6.0 行を「完了」に更新 |
| `versions/roadmap/roadmap-v105.1-v110.0.md` | v107.6.0 行を「完了」に更新 |

> **注**: `runes/sap-odata/sap_odata.fav` への OTel 自動計装統合と vm.rs のスパン生成処理は
> スタブ実装のため変更しない。後続バージョンで本実装予定。
