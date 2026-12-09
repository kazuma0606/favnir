# v106.3.0 Spec — SAP エンティティバリデーター

Date: 2026-09-13
Status: 計画中

---

## Background

v106.2.0 でスキーマ進化（`migrate.fav`）を追加した。
v106.3.0 では Language Power 2.0 スプリントの第 3 弾として、SAP エンティティ固有のバリデーションルールを提供する `validator.fav` Rune を追加する。

将来的には `where` 節構文（`checker.rs` の型チェック強化）でコンパイル時に検証するが、
v106.3.0 は Rune 関数レベルのスタブ実装とし、後続バージョンで言語レベルに昇格させる。

---

## Goals

1. `runes/sap-odata/validator.fav` を新規作成する
2. `public fn validator_check_field` — フィールド名・値を受け取り SAP バリデーションを行うスタブ
3. `public fn validator_check_category` — SAP エンティティカテゴリ（"1"/"2"/"3"）を検証するスタブ
4. `fav/src/driver.rs` に `mod v106300_tests`（2 tests）を追加する

---

## API 例

```favnir
-- validator.fav（v106.3.0 スタブ実装）

-- NOTE: v106.3.0 はスタブ実装。後続バージョンで checker.rs と連携した `where` 節バリデーションに昇格予定。
public fn validator_check_field(field: String, value: String) -> Result<String, String> {
    Result.ok("validated: " ++ field ++ "=" ++ value)
}

-- NOTE: v106.3.0 はスタブ実装。後続バージョンで SAP 意味論的ルール（"1"/"2"/"3" のみ有効）の実チェックに昇格予定。
public fn validator_check_category(category: String) -> Result<String, String> {
    Result.ok("category_ok: " ++ category)
}
```

将来の `where` 節バリデーション構文（後続バージョンで実装予定）:

```favnir
type BusinessPartner {
  BusinessPartnerID:       String
  BusinessPartnerCategory: String where { it == "1" || it == "2" || it == "3" }
  Country:                 String where { String.length(it) == 2 }
  SearchTerm1:             Option<String> where { it.map(String.length) <= Some(20) }
}
```

---

## Error Codes

なし（v106.3.0 はスタブ実装のためエラーコード不要。`E0XXX` は後続バージョンで定義予定）

---

## Success Criteria

- `runes/sap-odata/validator.fav` に `public fn validator_check_field` が存在する
- `runes/sap-odata/validator.fav` に `public fn validator_check_category` が存在する
- `cargo test v106300` が 2/2 PASS
- `cargo test -- --test-threads=1` で 4,420 passed, 0 failures
- `CHANGELOG.md` に v106.3.0 エントリが存在する
- `cargo clippy --locked -- -D warnings` が pass する
- `./target/debug/fav fmt --check self/compiler.fav` が pass する
- `./target/debug/fav fmt --check self/checker.fav` が pass する

---

## Files to Modify

| ファイル | 変更内容 |
|---|---|
| `runes/sap-odata/validator.fav` | 新規作成（`validator_check_field` / `validator_check_category`） |
| `fav/src/driver.rs` | `mod v106300_tests` 追加（2 tests） |
| `CHANGELOG.md` | v106.3.0 エントリ追加 |

> **注**: `fav/src/middle/checker.rs` への `where` 節バリデーション統合は後続バージョンに先送り。v106.3.0 は Rune スタブとして先行提供する。
