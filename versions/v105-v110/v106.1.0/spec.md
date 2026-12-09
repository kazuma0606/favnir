# v106.1.0 Spec — 型安全 OData フィルター

Date: 2026-09-13
Status: 計画中

---

## Background

v106.0.0（SAP Advanced Integration 1.0）でバッチ・セッション・リトライ・メトリクスの基盤 Rune が整った。
v106.1.0 では Language Power 2.0 スプリントの第 1 弾として、OData `$filter` クエリを型チェック対象の式として扱う `filter.fav` Rune を追加する。

現状の `.filter()` は文字列ベースの引数しか受け取れず、フィールド型と比較値の型不一致がランタイムまで検出されない。
`filter.fav` に型安全なフィルタービルダー関数を追加することで、Favnir コンパイル時に型の整合性を意図的に示せるようにする。

---

## Goals

1. `runes/sap-odata/filter.fav` を新規作成する
2. `public fn filter_typed` — フィールド名・演算子・値を受け取り OData `$filter` 文字列を生成するスタブ
3. `public fn filter_compile` — フィルター式文字列を受け取り構文検証を行うスタブ
4. `fav/src/driver.rs` に `mod v106100_tests`（2 tests）を追加する

---

## API 例

```favnir
-- filter.fav（v106.1.0 スタブ実装）

-- NOTE: v106.1.0 はスタブ実装。後続バージョンで checker.rs と連携した型チェックに昇格予定。
public fn filter_typed(field: String, op: String, value: String) -> String {
    field ++ " " ++ op ++ " " ++ value
}

-- NOTE: v106.1.0 はスタブ実装。後続バージョンで AST 解析に基づく実バリデーションに昇格予定。
public fn filter_compile(expr: String) -> Result<String, String> {
    Result.ok("$filter=" ++ expr)
}
```

使用イメージ（将来の型チェック統合後）:

```favnir
-- 型エラー例: Country は String なのに Int と比較 → E0380
bind partners <- ctx.sap.query(A_BusinessPartner)
  .filter(fn bp { bp.Country == 42 })
  .fetch()

-- 正しい使い方
bind partners <- ctx.sap.query(A_BusinessPartner)
  .filter(fn bp { bp.Country == "JP" && bp.BusinessPartnerCategory == "1" })
  .fetch()
```

---

## Error Codes

| コード | 意味 | 対象 |
|---|---|---|
| E0380 | OData フィルター式のフィールド型と比較値の型が一致しない | checker.rs（後続バージョンで実装予定） |

> **注**: E0380 は v106.1.0 では定義のみ（error_catalog への登録・実装は後続バージョン）。現時点で error_catalog.rs への追加は行わない。

---

## Success Criteria

- `runes/sap-odata/filter.fav` に `public fn filter_typed` が存在する
- `runes/sap-odata/filter.fav` に `public fn filter_compile` が存在する
- `cargo test v106100` が 2/2 PASS
- `cargo test -- --test-threads=1` で 4,416 passed, 0 failures
- `CHANGELOG.md` に v106.1.0 エントリが存在する
- `cargo clippy --locked -- -D warnings` が pass する
- `./target/debug/fav fmt --check self/compiler.fav` が pass する
- `./target/debug/fav fmt --check self/checker.fav` が pass する

---

## Files to Modify

| ファイル | 変更内容 |
|---|---|
| `runes/sap-odata/filter.fav` | 新規作成（`filter_typed` / `filter_compile`） |
| `fav/src/driver.rs` | `mod v106100_tests` 追加（2 tests） |
| `CHANGELOG.md` | v106.1.0 エントリ追加 |
