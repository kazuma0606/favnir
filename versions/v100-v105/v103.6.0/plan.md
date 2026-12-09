# Plan: v103.6.0 — カタログ JSON 出力（`fav catalog export`）

---

## 実装ステップ（依存順）

### Step 1: バージョン更新

`fav/Cargo.toml` の `version` を `103.5.0` → `103.6.0` に更新する。

---

### Step 2: CHANGELOG 更新（テストより先）

`CHANGELOG.md` 先頭に `## [v103.6.0]` エントリを追加する。

内容:
- `fav/src/driver.rs`: `cmd_catalog_export` 関数追加（OpenMetadata 互換 JSON 出力）
- `fav/src/main.rs`: `catalog export` サブコマンド dispatch 追加
- `fav/src/driver.rs`: `mod v103600_tests`（2 tests）追加

---

### Step 3: `fav/src/driver.rs` — `cmd_catalog_export` 実装

`cmd_catalog_diff` の直後に追加する。

`parse_file_for_diff` を流用してファイルをパースし、
`serde_json::Value` で JSON エンティティを構築する。

`parse_file_for_diff` は内部で `std::process::exit(1)` を呼ぶため、
ファイル不在・lex エラー・parse エラーの場合は exit code 1 で終了する（Result を返さない）。

`serde_json::json!` マクロで `Option<String>` を渡すと
`None → null`、`Some("value") → "value"` に自動変換される（serde の Serialize 実装）。

```rust
pub fn cmd_catalog_export(file: &str, out_path: Option<&str>) {
    let program = parse_file_for_diff(file);

    // data_product を収集
    let products: Vec<&crate::ast::DataProductDecl> = program.items.iter()
        .filter_map(|item| if let crate::ast::Item::DataProduct(dp) = item { Some(dp) } else { None })
        .collect();

    // 各エンティティを構築
    let entities: Vec<serde_json::Value> = products.iter().map(|dp| {
        // schema フィールドが Some の場合、TypeDef を検索して Record フィールドを取得
        let schema_val = build_schema_json(dp.schema.as_deref(), &program);

        serde_json::json!({
            "name":    dp.name,
            "owner":   dp.owner,
            "version": dp.version,
            "sla":     dp.sla,
            "schema":  schema_val,
        })
    }).collect();

    let output = serde_json::json!({ "entities": entities });
    let json_str = serde_json::to_string_pretty(&output).unwrap_or_else(|e| {
        eprintln!("error: JSON serialization failed: {e}");
        std::process::exit(1);
    });

    match out_path {
        None => println!("{json_str}"),
        Some(path) => {
            std::fs::write(path, &json_str).unwrap_or_else(|e| {
                eprintln!("error: cannot write to {path}: {e}");
                std::process::exit(1);
            });
            println!("Exporting catalog...");
            println!("  Output: {path}");
            println!("  Exported: {} data products", products.len());
        }
    }
}

/// schema 名から SchemaObj JSON を構築するヘルパー
fn build_schema_json(schema_name: Option<&str>, program: &crate::ast::Program) -> serde_json::Value {
    let name = match schema_name {
        None => return serde_json::Value::Null,
        Some(n) => n,
    };
    let typedef = program.items.iter().find_map(|item| {
        if let crate::ast::Item::TypeDef(td) = item {
            if td.name == name { Some(td) } else { None }
        } else {
            None
        }
    });
    match typedef {
        None => serde_json::Value::Null,
        Some(td) => match &td.body {
            crate::ast::TypeBody::Record(fields) => {
                let field_vals: Vec<serde_json::Value> = fields.iter().map(|f| {
                    serde_json::json!({
                        "name": f.name,
                        "type": type_expr_to_str(&f.ty),
                    })
                }).collect();
                serde_json::json!({
                    "type":   "record",
                    "name":   name,
                    "fields": field_vals,
                })
            }
            _ => serde_json::Value::Null,
        }
    }
}
```

---

### Step 4: `fav/src/main.rs` — `catalog export` dispatch 追加

既存の `Some("catalog")` アームの `"diff"` ケースの直後に `"export"` ケースを追加する。

```rust
// v103.6.0: fav catalog export <file.fav> [--out <output.json>]
Some("export") => {
    let file = args.iter().skip(3).find(|a| !a.starts_with('-'))
        .map(String::as_str)
        .unwrap_or_else(|| {
            eprintln!("usage: fav catalog export <file.fav> [--out <output.json>]");
            std::process::exit(1);
        });
    let out_path = args.windows(2)
        .find(|w| w[0] == "--out")
        .map(|w| w[1].as_str());
    driver::cmd_catalog_export(file, out_path);
}
```

---

### Step 5: `fav/src/driver.rs` — `mod v103600_tests` 追加 + バージョン文字列更新

- `mod v103500_tests` の直前に `mod v103600_tests { ... }` を追加（2 テスト）
- driver.rs 内の `103.5.0` を `103.6.0` に一括更新（`replace_all: true`）
- `v103500_tests::changelog_has_v103_5_0` の `103.5.0` を復元する
- `v103500_tests::cargo_toml_version_is_103_5_0` のエラーメッセージを `"Cargo.toml must be 103.5.0"` に戻す

---

### Step 6: ロードマップ更新

- `roadmap-v100.1-v105.0.md`: v103.6.0 行を「完了 ✅」に更新
- `roadmap-v103.1-v104.0.md`: v103.6.0 を「完了 ✅」に更新・コマンド例をファイル入力形式に修正

---

### Step 7: `versions/current.md` 更新

- 最終更新: `2026-09-09 (v103.6.0)`
- 最新安定版: `v103.6.0 — fav catalog export — 4,360 tests`
- 進行中バージョン: `v103.7.0`

---

### Step 8: ビルド & テスト

```bash
cargo build
cargo test -- --test-threads=1
# 期待: 4,360 tests, 0 failures
```

---

### Step 9: 最終 CI チェック

```bash
cargo clippy --locked -- -D warnings
./target/debug/fav fmt --check self/compiler.fav
./target/debug/fav fmt --check self/checker.fav
```

---

## 注意事項

### `serde_json::json!` マクロの使用

`serde_json` クレートは `fav/Cargo.toml` に既存依存として定義されている。
`serde_json::json!({...})` マクロで `Option<String>` フィールドを渡すと
`None` は `null`、`Some("value")` は `"value"` として自動シリアライズされる。

### `parse_file_for_diff` の流用

`parse_file_for_diff` と `extract_record_fields` は v103.5.0 で定義した関数。
`cmd_catalog_export` からこれらを直接呼び出すのではなく、
より汎用的な `build_schema_json` ヘルパーを新規に定義して使う。
（`extract_record_fields` は BTreeMap を返す点が異なるため）
