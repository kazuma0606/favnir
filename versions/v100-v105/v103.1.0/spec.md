# Spec: v103.1.0 — `data_product` キーワード定義

Date: 2026-09-08
Status: 計画中

---

## Background

v103.0.0 で SAP API Exposure 1.0 が完成した。Sprint 4（v103.1〜v104.0）では、
SAP データを「データ製品（Data Product）」として管理する仕組みを追加する。

データ製品とは「誰が所有し、どの SLA で提供し、どのスキーマで公開するか」を
コードで宣言したデータの単位。v103.1.0 はその宣言構文 `data_product` キーワードを追加する。

v102.1.0 が `api` キーワードを導入したのと同じパターンで、
`data_product` ブロックのパース・AST ノード・driver.rs テストを追加する。

---

## Goals

1. `data_product` 宣言構文をレキサー・パーサー・AST に追加する
2. `fav/src/driver.rs` に `mod v103100_tests`（2 tests）を追加する

---

## Syntax / API 例

```favnir
data_product BusinessPartnerCatalog {
    owner: "sap-team"
    sla: "99.9%"
    schema: BusinessPartner
}

data_product SalesOrderCatalog {
    owner: "sales-team"
    sla: "99.5%"
    schema: SalesOrder
}
```

### フィールド説明

| フィールド | 型 | 説明 |
|---|---|---|
| `owner` | String | データ製品のオーナーチーム名 |
| `sla` | String | 可用性 SLA（例: `"99.9%"`） |
| `schema` | Identifier | 製品のスキーマ型名（Favnir 型） |

---

## Files to Modify / Create

| ファイル | 変更種別 | 内容 |
|---|---|---|
| `fav/Cargo.toml` | 修正 | `version = "103.1.0"` |
| `CHANGELOG.md` | 修正 | v103.1.0 エントリ追加 |
| `fav/src/frontend/lexer.rs` | 修正 | `data_product` トークン追加（`TkDataProduct`） |
| `fav/src/frontend/parser.rs` | 修正 | `parse_data_product_decl` 追加 |
| `fav/src/ast.rs` | 修正 | `DataProductDecl` ノード追加 |
| `fav/src/driver.rs` | 修正 | `mod v103100_tests` 追加・バージョン文字列更新 |
| `versions/current.md` | 修正 | 最新安定版・進行中バージョン更新 |
| `versions/roadmap/roadmap-v100.1-v105.0.md` | 修正 | v103.1.0 行を「完了 ✅」 |

---

## Success Criteria

- `cargo build` 成功
- `cargo test -- --test-threads=1` で **4,350 tests, 0 failures**
  （v103.0.0 実績 4,348 + 今回 2 tests）
- `cargo_toml_version_is_103_1_0` テストが通る
- `changelog_has_v103_1_0` テストが通る

---

## Error Codes

新規エラーコードなし。

---

## Test Module

```rust
#[cfg(test)]
mod v103100_tests {
    #[test]
    fn cargo_toml_version_is_103_1_0() {
        let s = include_str!("../Cargo.toml");
        assert!(s.contains("version = \"103.1.0\""), "Cargo.toml must be 103.1.0");
    }
    #[test]
    fn changelog_has_v103_1_0() {
        let s = include_str!("../../CHANGELOG.md");
        assert!(s.contains("103.1.0"), "CHANGELOG must mention 103.1.0");
    }
}
```
