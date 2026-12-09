# Spec: v103.6.0 — カタログ JSON 出力（`fav catalog export`）

Date: 2026-09-09
Status: 計画中

---

## Background

v103.5.0 で `fav catalog diff` によるスキーマ差分チェックが完成した。
v103.6.0 では `data_product` 宣言を OpenMetadata / DataHub 互換の JSON として出力する
`fav catalog export` コマンドを追加する。

`serde_json` クレートは `fav/Cargo.toml` で既に依存として定義されているため、
新たな依存追加は不要。

### スコープ縮小の理由

ロードマップは `fav catalog export ./products/ --format openmetadata` として
**ディレクトリ**を入力とするが、Favnir CLI の既存コマンドは単一ファイル入力を基本とするため、
v103.6.0 では **単一 `.fav` ファイル**を入力とする。

また、ロードマップが明示する `--format openmetadata` フラグは
v103.7.0（E2E デモ）以降で複数フォーマットが必要になった際に追加予定のため、
v103.6.0 では省略する（出力は常に OpenMetadata 互換フォーマット）。

### `sla` フィールドの扱い

`DataProductDecl.sla` は `Option<String>` 文字列型。
ロードマップが例示する `"sla": { "availability": 0.999, "max_latency_ms": 500 }` は
実行時メトリクスを含む構造体であり、静的解析ツールの範囲外。
v103.6.0 では `"sla": "99.9%"` のように宣言文字列をそのまま出力する。

---

## Goals

1. `fav catalog export <file.fav> [--out <output.json>]` コマンドを追加する
   - ファイル内のすべての `data_product` 宣言を収集する
   - OpenMetadata 互換 JSON を生成する
   - `--out` 省略時は stdout に出力する
   - `--out <file>` 指定時はファイルに書き込む
2. JSON に `schema` フィールドが宣言されている場合、参照する `type` の Record フィールドを出力する
3. `fav/src/driver.rs` に `mod v103600_tests`（2 tests）を追加する

---

## Syntax / API 例

### コマンド

```bash
# stdout 出力
$ fav catalog export pipeline.fav

# ファイル出力
$ fav catalog export pipeline.fav --out catalog.json
Exporting catalog...
  Output: catalog.json
  Exported: 2 data products
```

### 入力 `.fav` ファイル例

```favnir
type BusinessPartner = {
    id:      String,
    name:    String,
    country: String?
}

data_product BusinessPartnerProduct {
    owner:   "data-platform-team",
    version: "1.0.0",
    sla:     "99.9%",
    schema:  BusinessPartner
}

data_product SalesOrderProduct {
    owner:   "sales-team",
    version: "1.0.0",
    sla:     "99.5%"
}
```

### 出力 JSON

```json
{
  "entities": [
    {
      "name": "BusinessPartnerProduct",
      "owner": "data-platform-team",
      "version": "1.0.0",
      "sla": "99.9%",
      "schema": {
        "type": "record",
        "name": "BusinessPartner",
        "fields": [
          { "name": "id",      "type": "String" },
          { "name": "name",    "type": "String" },
          { "name": "country", "type": "String?" }
        ]
      }
    },
    {
      "name": "SalesOrderProduct",
      "owner": "sales-team",
      "version": "1.0.0",
      "sla": "99.5%",
      "schema": null
    }
  ]
}
```

### 終了コード

| 状況 | exit code |
|---|---|
| 正常終了 | 0 |
| ファイル読み込みエラー / parse エラー | 1 |
| `--out` ファイル書き込みエラー | 1 |

---

## Files to Modify / Create

| ファイル | 変更種別 | 内容 |
|---|---|---|
| `fav/Cargo.toml` | 修正 | `version = "103.6.0"` |
| `CHANGELOG.md` | 修正 | v103.6.0 エントリ追加 |
| `fav/src/driver.rs` | 修正 | `cmd_catalog_export` 関数追加・`mod v103600_tests` 追加・バージョン文字列更新 |
| `fav/src/main.rs` | 修正 | 既存の `Some("catalog")` アームに `"export"` ケース追加 |
| `versions/current.md` | 修正 | 最新安定版・進行中バージョン更新 |
| `versions/roadmap/roadmap-v100.1-v105.0.md` | 修正 | v103.6.0 行を「完了 ✅」に更新 |
| `versions/roadmap/roadmap-v103.1-v104.0.md` | 修正 | v103.6.0 を「完了 ✅」に更新・コマンド例をファイル入力形式に修正 |

---

## `cmd_catalog_export` 実装概要

```rust
pub fn cmd_catalog_export(file: &str, out_path: Option<&str>) {
    // 1. lex/parse（parse_file_for_diff を流用）
    // 2. data_product を収集
    // 3. 各 data_product の JSON エンティティを構築
    //    - schema が Some(name) → TypeDef を検索して Record フィールドを出力
    //    - schema が None / Record でない → "schema": null
    // 4. JSON 文字列を生成（serde_json::Value を使用）
    // 5. out_path が Some → ファイル書き込み、None → println!
}
```

### JSON 構造

```
{
  "entities": [ Entity, ... ]
}

Entity {
  "name":    String,
  "owner":   String | null,
  "version": String | null,
  "sla":     String | null,
  "schema":  SchemaObj | null
}

SchemaObj {
  "type":   "record",
  "name":   String,
  "fields": [ { "name": String, "type": String }, ... ]
}
```

---

## Success Criteria

- `cargo build` 成功
- `cargo test -- --test-threads=1` で **4,360 tests, 0 failures**
  （v103.5.0 実績 4,358 + 今回 2 tests）
- `cargo_toml_version_is_103_6_0` テストが通る
- `changelog_has_v103_6_0` テストが通る

---

## Error Codes

新規エラーコードなし（CLI のランタイムチェック）。

---

## Test Module

```rust
#[cfg(test)]
mod v103600_tests {
    #[test]
    fn cargo_toml_version_is_103_6_0() {
        let s = include_str!("../Cargo.toml");
        assert!(s.contains("version = \"103.6.0\""), "Cargo.toml must be 103.6.0");
    }
    #[test]
    fn changelog_has_v103_6_0() {
        let s = include_str!("../../CHANGELOG.md");
        assert!(s.contains("103.6.0"), "CHANGELOG must mention 103.6.0");
    }
}
```

---

## 注意: replace_all による既存テストへの副作用

driver.rs の `103.5.0` を `103.6.0` に `replace_all` する際、以下を手動で復元すること:

- `v103500_tests::changelog_has_v103_5_0` の `assert!(s.contains("103.5.0"), ...)` を復元する
- `v103500_tests::cargo_toml_version_is_103_5_0` のエラーメッセージを `"Cargo.toml must be 103.5.0"` に戻す
