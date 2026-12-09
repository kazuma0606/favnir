# Spec: v103.5.0 — データ製品バージョン管理（`fav catalog diff`）

Date: 2026-09-09
Status: 計画中

---

## Background

v103.4.0 で `fav mesh check-sla` による SLA 宣言チェックが完成した。
v103.5.0 では `data_product` の `version` フィールドを AST に追加し、
`fav catalog diff` コマンドで 2 つの `.fav` ファイル間のスキーマ差分を静的に検出する。

Favnir は静的解析ツールであるため、バージョン履歴ストアを持たない。
`--from <old.fav>` / `--to <new.fav>` はそれぞれファイルパスとして扱い、
両ファイルから同名 `data_product` の `schema:` 型を取得してフィールドを比較する。

### スコープ縮小の理由

ロードマップは `--from v1.0.0 --to v1.1.0`（バージョン文字列）を例示しているが、
静的解析ツールとしての Favnir にはバージョン履歴ストアがないため、
`--from <file.fav> --to <file.fav>`（ファイルパス）に縮小する。
出力フォーマットと互換性判定ロジックはロードマップと同一。

---

## Goals

1. `DataProductDecl` に `version: Option<String>` フィールドを追加する
2. パーサーで `version: "1.0.0"` を解析できるようにする
3. `fav catalog diff --product <Name> --from <old.fav> --to <new.fav>` コマンドを追加する
   - 両ファイルから同名 `data_product` を取得する
   - `schema:` が参照する `type` の Record フィールドを比較する
   - ADDED（互換）/ REMOVED（非互換）/ CHANGED（型変更、非互換）を判定する
   - `BACKWARD_COMPATIBLE` または `BREAKING_CHANGE` を出力する
4. `fav/src/driver.rs` に `mod v103500_tests`（2 tests）を追加する

---

## Syntax / API 例

### data_product の version フィールド

```favnir
data_product BusinessPartnerProduct {
    owner:   "data-platform-team",
    version: "1.1.0",
    sla:     "99.9%",
    schema:  BusinessPartner
}
```

### `fav catalog diff` の動作例

```bash
# 互換変更（フィールド追加）
$ fav catalog diff --product BusinessPartnerProduct --from old.fav --to new.fav
Schema diff: BusinessPartnerProduct
  old.fav -> new.fav

  + email: String          ADDED (compatible)
  + phone: Option<String>  ADDED (compatible)

Compatibility: BACKWARD_COMPATIBLE

# 非互換変更（フィールド削除）
$ fav catalog diff --product SalesOrderProduct --from old.fav --to new.fav
Schema diff: SalesOrderProduct
  old.fav -> new.fav

  - amount: Float          REMOVED (BREAKING)

Compatibility: BREAKING_CHANGE
```

### エラーケース

```bash
# 製品が見つからない
$ fav catalog diff --product Unknown --from old.fav --to new.fav
error: data_product 'Unknown' not found in old.fav

# schema: が未定義
$ fav catalog diff --product MyProduct --from old.fav --to new.fav
error: data_product 'MyProduct' has no schema field in old.fav

# schema: が Record 型でない（Sum 型など）
$ fav catalog diff --product MyProduct --from old.fav --to new.fav
error: schema 'MyType' is not a record type in old.fav
```

### 終了コード

| 状況 | exit code |
|---|---|
| BACKWARD_COMPATIBLE | 0 |
| BREAKING_CHANGE | 1 |
| エラー（製品未定義・schema なし・非 Record 型） | 1 |

---

## Files to Modify / Create

| ファイル | 変更種別 | 内容 |
|---|---|---|
| `fav/Cargo.toml` | 修正 | `version = "103.5.0"` |
| `CHANGELOG.md` | 修正 | v103.5.0 エントリ追加 |
| `fav/src/ast.rs` | 修正 | `DataProductDecl` に `version: Option<String>` フィールド追加 |
| `fav/src/frontend/parser.rs` | 修正 | `parse_data_product_decl` で `"version"` キーを解析する |
| `fav/src/driver.rs` | 修正 | `type_expr_to_str` ヘルパー + `cmd_catalog_diff` 関数追加・`mod v103500_tests` 追加・バージョン文字列更新 |
| `fav/src/main.rs` | 修正 | 既存の `Some("catalog")` アームに `"diff"` ケース追加 |
| `fav/src/fmt.rs` | 調査 | `DataProductDecl` 参照箇所を確認し `version` フィールドが必要なら追加（スタブ形式のため通常 No-op） |
| `fav/src/middle/checker.rs` | 調査 | `Item::DataProduct` ハンドラを確認し `version` フィールドが必要なら追加（スタブ形式のため通常 No-op） |
| `versions/current.md` | 修正 | 最新安定版・進行中バージョン更新 |
| `versions/roadmap/roadmap-v100.1-v105.0.md` | 修正 | v103.5.0 行を「完了 ✅」に更新 |
| `versions/roadmap/roadmap-v103.1-v104.0.md` | 修正 | v103.5.0 を「完了 ✅」に更新 |

---

## `cmd_catalog_diff` 実装概要

```rust
pub fn cmd_catalog_diff(product: &str, from_file: &str, to_file: &str) {
    // 1. 両ファイルを lex/parse
    // 2. 各ファイルから data_product を名前で検索（見つからなければ exit(1)）
    // 3. schema: フィールドを取得（なければ exit(1)）
    // 4. TypeDef を検索して TypeBody::Record のフィールドを HashMap<String, String> に変換
    //    （Record 以外は exit(1)、Alias/Wrapper は非 Record として扱う）
    // 5. ADDED / REMOVED / CHANGED(compatible) / CHANGED(BREAKING) を計算して出力
    // 6. BREAKING_CHANGE があれば exit(1)、なければ exit(0)
}

/// TypeExpr を文字列表現に変換するヘルパー（diff 表示用）
/// 実際の TypeExpr バリアント（fav/src/ast.rs 参照）:
///   Named(String, Vec<TypeExpr>, Span) — "Int", "List<String>" 等
///   Optional(Box<TypeExpr>, Span)      — "T?" と表示
///   その他は "{:?}" フォールバック
fn type_expr_to_str(ty: &crate::ast::TypeExpr) -> String {
    match ty {
        crate::ast::TypeExpr::Named(n, args, _) => {
            if args.is_empty() { n.clone() }
            else { format!("{}<{}>", n, args.iter().map(type_expr_to_str).collect::<Vec<_>>().join(", ")) }
        }
        crate::ast::TypeExpr::Optional(inner, _) => format!("{}?", type_expr_to_str(inner)),
        _ => format!("{ty:?}"),
    }
}
```

### 差分判定ロジック

- `from_fields` / `to_fields`: `HashMap<String, String>`（フィールド名 → 型文字列）
- **ADDED**: `to_fields` にあり `from_fields` にない → `compatible`
- **REMOVED**: `from_fields` にあり `to_fields` にない → **BREAKING**
- **CHANGED(compatible)**: 両方にあり `from_type + "?"` == `to_type`（`T` → `T?` への optional 化）→ `compatible`
- **CHANGED(BREAKING)**: 両方にあるが型文字列が異なり上記互換ルールに非該当 → **BREAKING**
- 差分ゼロ: `BACKWARD_COMPATIBLE`（変更なし）

#### `TypeBody` 型別の扱い

| TypeBody | 扱い |
|---|---|
| `Record(Vec<Field>)` | フィールドを抽出してスキーマ比較する |
| `Alias(TypeExpr)` | 非 Record として扱い `error: schema 'X' is not a record type` |
| `Sum(Vec<Variant>)` | 非 Record として扱い同様エラー |
| `Wrapper(TypeExpr)` | 非 Record として扱い同様エラー |

---

## Success Criteria

- `cargo build` 成功
- `cargo test -- --test-threads=1` で **4,358 tests, 0 failures**
  （v103.4.0 実績 4,356 + 今回 2 tests）
- `cargo_toml_version_is_103_5_0` テストが通る
- `changelog_has_v103_5_0` テストが通る

---

## Error Codes

新規エラーコードなし（CLI のランタイムチェック）。

---

## Test Module

```rust
#[cfg(test)]
mod v103500_tests {
    #[test]
    fn cargo_toml_version_is_103_5_0() {
        let s = include_str!("../Cargo.toml");
        assert!(s.contains("version = \"103.5.0\""), "Cargo.toml must be 103.5.0");
    }
    #[test]
    fn changelog_has_v103_5_0() {
        let s = include_str!("../../CHANGELOG.md");
        assert!(s.contains("103.5.0"), "CHANGELOG must mention 103.5.0");
    }
}
```

---

## 注意: replace_all による既存テストへの副作用

driver.rs の `103.4.0` を `103.5.0` に `replace_all` する際、以下を手動で復元すること:

- `v103400_tests::changelog_has_v103_4_0` の `assert!(s.contains("103.4.0"), ...)` を `103.5.0` から `103.4.0` に戻す
- `v103400_tests::cargo_toml_version_is_103_4_0` のエラーメッセージを `"Cargo.toml must be 103.4.0"` に戻す
