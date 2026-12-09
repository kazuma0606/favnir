# Spec: v103.3.0 — データ製品間スキーマ契約チェック（`fav mesh validate`）

Date: 2026-09-08
Status: 計画中

---

## Background

v103.1.0 で `data_product` 宣言構文が完成し、v103.2.0 で `fav catalog list` コマンドが追加された。
v103.3.0 では `fav mesh validate <file.fav>` コマンドを追加し、
`data_product` 宣言が参照するスキーマ型（`schema:` フィールド）が実際にファイル内で定義されているかを検証する。

「データメッシュ」の文脈では、データ製品が正しいスキーマ契約を持つことが品質保証の第一歩。
このコマンドは SAP データ製品のスキーマ整合性を静的に検証する。

---

## Goals

1. `fav mesh validate <file.fav>` コマンドを追加する
2. `fav/src/driver.rs` に `mod v103300_tests`（2 tests）を追加する

---

## 検証ロジック

`fav mesh validate` は以下をチェックする:

1. 各 `data_product` の `schema:` フィールドが指す型名が、同一ファイル内の `type` 宣言として定義されているか
2. 違反があれば `error: data_product '<Name>': schema '<TypeName>' is not defined` を stderr に出力し exit(1)
3. 全件 OK なら `OK: N data product(s) validated` を stdout に出力し exit(0)
4. `schema:` フィールドが `None`（省略）の場合はチェックをスキップ（警告なし）

---

## Syntax / API 例

```bash
# 正常ケース
$ fav mesh validate pipeline.fav
OK: 2 data product(s) validated

# スキーマ未定義ケース
$ fav mesh validate pipeline.fav
error: data_product 'BusinessPartnerCatalog': schema 'BusinessPartner' is not defined
```

### 入力例（pipeline.fav）

```favnir
type BusinessPartner {
    id: String
    name: String
}

data_product BusinessPartnerCatalog {
    owner: "sap-team"
    sla: "99.9%"
    schema: BusinessPartner
}

data_product SalesOrderCatalog {
    owner: "sales-team"
    sla: "99.5%"
    schema: SalesOrder   # SalesOrder 未定義 → エラー
}
```

---

## Files to Modify / Create

| ファイル | 変更種別 | 内容 |
|---|---|---|
| `fav/Cargo.toml` | 修正 | `version = "103.3.0"` |
| `CHANGELOG.md` | 修正 | v103.3.0 エントリ追加 |
| `fav/src/driver.rs` | 修正 | `cmd_mesh_validate` 関数追加・`mod v103300_tests` 追加・バージョン文字列更新 |
| `fav/src/main.rs` | 修正 | `mesh validate` サブコマンドの dispatch 追加 |
| `versions/current.md` | 修正 | 最新安定版・進行中バージョン更新 |
| `versions/roadmap/roadmap-v100.1-v105.0.md` | 修正 | v103.3.0 行を「完了 ✅」に更新 |

---

## `cmd_mesh_validate` 実装概要

```rust
pub fn cmd_mesh_validate(file: &str) {
    // 1. ファイル読み込み → lex → parse
    // 2. 定義済み型名を HashSet<String> に収集（Item::TypeDef）
    // 3. data_product を収集
    // 4. schema フィールドが Some(name) であれば型名セットに存在するか確認
    // 5. 違反を収集して報告（exit(1)）または OK を表示（exit(0)）
}
```

---

## Success Criteria

- `cargo build` 成功
- `cargo test -- --test-threads=1` で **4,354 tests, 0 failures**
  （v103.2.0 実績 4,352 + 今回 2 tests）
- `cargo_toml_version_is_103_3_0` テストが通る
- `changelog_has_v103_3_0` テストが通る

---

## Error Codes

新規エラーコードなし（コンパイラエラーではなく CLI のランタイムチェック）。

---

## 注意: replace_all による既存テストへの副作用

driver.rs の `103.2.0` を `103.3.0` に `replace_all` する際、以下を手動で復元すること:

- `v103200_tests::changelog_has_v103_2_0` の `assert!(s.contains("103.2.0"), ...)` を `103.3.0` から `103.2.0` に戻す
- `v103200_tests::cargo_toml_version_is_103_2_0` のエラーメッセージを `"Cargo.toml must be 103.2.0"` に戻す

---

## Test Module

```rust
#[cfg(test)]
mod v103300_tests {
    #[test]
    fn cargo_toml_version_is_103_3_0() {
        let s = include_str!("../Cargo.toml");
        assert!(s.contains("version = \"103.3.0\""), "Cargo.toml must be 103.3.0");
    }
    #[test]
    fn changelog_has_v103_3_0() {
        let s = include_str!("../../CHANGELOG.md");
        assert!(s.contains("103.3.0"), "CHANGELOG must mention 103.3.0");
    }
}
```
