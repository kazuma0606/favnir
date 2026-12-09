# Spec: v103.2.0 — `fav catalog list`

Date: 2026-09-08
Status: 計画中

---

## Background

v103.1.0 で `data_product` 宣言構文（AST・lexer・parser）が完成した。
v103.2.0 では `fav catalog list <file.fav>` コマンドを追加し、
`.fav` ファイルに定義されたデータ製品の一覧を表形式で表示できるようにする。

v102.x.0 の `fav api-spec` / `fav serve` と同じパターン（`cmd_catalog_list` を driver.rs に実装 → main.rs で dispatch）。

---

## Goals

1. `fav catalog list <file.fav>` コマンドを追加する
2. `fav/src/driver.rs` に `mod v103200_tests`（2 tests）を追加する

---

## Syntax / API 例

```bash
$ fav catalog list pipeline.fav
NAME                   OWNER         SLA     SCHEMA
BusinessPartnerCatalog sap-team      99.9%   BusinessPartner
SalesOrderCatalog      sales-team    99.5%   SalesOrder
```

- ヘッダー行: `NAME OWNER SLA SCHEMA`（タブ区切り or スペースパディング）
- フィールドが `None` の場合は `-` を出力する
- 製品がゼロ件の場合は `(no data products found)` を出力する

---

## Files to Modify / Create

| ファイル | 変更種別 | 内容 |
|---|---|---|
| `fav/Cargo.toml` | 修正 | `version = "103.2.0"` |
| `CHANGELOG.md` | 修正 | v103.2.0 エントリ追加 |
| `fav/src/driver.rs` | 修正 | `cmd_catalog_list` 関数追加・`mod v103200_tests` 追加・バージョン文字列更新 |
| `fav/src/main.rs` | 修正 | `catalog list` サブコマンドの dispatch 追加 |
| `versions/current.md` | 修正 | 最新安定版・進行中バージョン更新 |
| `versions/roadmap/roadmap-v100.1-v105.0.md` | 修正 | v103.2.0 行を「完了 ✅」に更新 |

---

## `cmd_catalog_list` 実装概要

```rust
pub fn cmd_catalog_list(file: &str) {
    // 1. ファイル読み込み → lex → parse
    // 2. program.items から Item::DataProduct を収集
    // 3. 0件なら "(no data products found)" を表示して終了
    // 4. ヘッダー行 "NAME  OWNER  SLA  SCHEMA" を出力
    // 5. 各 DataProductDecl を行として出力
    //    - None フィールドは "-" で表示
}
```

## CLI dispatch（`fav/src/main.rs`）

```
fav catalog list <file>
```

既存の `["api-spec", file, ...]` dispatch パターンと同様に追加する。

---

## Success Criteria

- `cargo build` 成功
- `cargo test -- --test-threads=1` で **4,352 tests, 0 failures**
  （v103.1.0 実績 4,350 + 今回 2 tests）
- `cargo_toml_version_is_103_2_0` テストが通る
- `changelog_has_v103_2_0` テストが通る

---

## Error Codes

新規エラーコードなし。

---

## 注意: replace_all による既存テストへの副作用

driver.rs の `103.1.0` を `103.2.0` に `replace_all` する際、以下を手動で復元すること:

- `v103100_tests::changelog_has_v103_1_0` の `assert!(s.contains("103.1.0"), ...)` を `103.2.0` から `103.1.0` に戻す
- `v103100_tests::cargo_toml_version_is_103_1_0` のエラーメッセージ `"Cargo.toml must be 103.X.0"` を `103.1.0` に戻す（`contains` 自体は `103.2.0` のままでよい）

---

## Test Module

```rust
#[cfg(test)]
mod v103200_tests {
    #[test]
    fn cargo_toml_version_is_103_2_0() {
        let s = include_str!("../Cargo.toml");
        assert!(s.contains("version = \"103.2.0\""), "Cargo.toml must be 103.2.0");
    }
    #[test]
    fn changelog_has_v103_2_0() {
        let s = include_str!("../../CHANGELOG.md");
        assert!(s.contains("103.2.0"), "CHANGELOG must mention 103.2.0");
    }
}
```
