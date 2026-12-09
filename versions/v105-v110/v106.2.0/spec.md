# v106.2.0 Spec — スキーマ進化（`migrate` ブロック）

Date: 2026-09-13
Status: 計画中

---

## Background

v106.1.0 で型安全な OData フィルター（`filter.fav`）を追加した。
v106.2.0 では Language Power 2.0 スプリントの第 2 弾として、SAP エンティティのスキーマ変更を宣言的に扱う `migrate.fav` Rune を追加する。

将来的には `migrate` ブロック構文（`ast.rs` / `parser.rs` の言語拡張）で実現するが、
v106.2.0 は Rune 関数レベルのスタブ実装とし、スプリント完了後の後続バージョンで言語レベルに昇格させる。

---

## Goals

1. `runes/sap-odata/migrate.fav` を新規作成する
2. `public fn migrate_plan` — エンティティ名・バージョン情報を受け取りマイグレーションプランを文字列で返すスタブ
3. `public fn migrate_execute` — プランを受け取り実行し `Result` を返すスタブ
4. `fav/src/driver.rs` に `mod v106200_tests`（2 tests）を追加する

---

## API 例

```favnir
-- migrate.fav（v106.2.0 スタブ実装）

-- NOTE: v106.2.0 はスタブ実装。後続バージョンで `migrate` ブロック構文（ast.rs / parser.rs 拡張）に昇格予定。
public fn migrate_plan(entity: String, from_version: String, to_version: String) -> String {
    "migrate " ++ entity ++ " from " ++ from_version ++ " to " ++ to_version
}

-- NOTE: v106.2.0 はスタブ実装。後続バージョンで実データの変換処理を行う実装に昇格予定。
public fn migrate_execute(entity: String, plan: String) -> Result<String, String> {
    Result.ok("executed: " ++ entity ++ " | " ++ plan)
}
```

将来の `migrate` ブロック構文（後続バージョンで実装予定）:

```favnir
migrate BusinessPartner from v1 to v2 {
  rename BusinessPartnerName -> FullName
  add    TaxNumber:    Option<String> = None
  remove LegacyCode
}
```

---

## Error Codes

なし（v106.2.0 はスタブ実装のためエラーコード不要）

---

## Success Criteria

- `runes/sap-odata/migrate.fav` に `public fn migrate_plan` が存在する
- `runes/sap-odata/migrate.fav` に `public fn migrate_execute` が存在する
- `cargo test v106200` が 2/2 PASS
- `cargo test -- --test-threads=1` で 4,418 passed, 0 failures
- `CHANGELOG.md` に v106.2.0 エントリが存在する
- `cargo clippy --locked -- -D warnings` が pass する
- `./target/debug/fav fmt --check self/compiler.fav` が pass する
- `./target/debug/fav fmt --check self/checker.fav` が pass する

---

## Files to Modify

| ファイル | 変更内容 |
|---|---|
| `runes/sap-odata/migrate.fav` | 新規作成（`migrate_plan` / `migrate_execute`） |
| `fav/src/driver.rs` | `mod v106200_tests` 追加（2 tests） |
| `CHANGELOG.md` | v106.2.0 エントリ追加 |

> **注**: `fav/src/ast.rs` / `fav/src/frontend/parser.rs` への `migrate` ブロック構文追加は後続バージョンに先送り。v106.2.0 は Rune スタブとして先行提供する。
