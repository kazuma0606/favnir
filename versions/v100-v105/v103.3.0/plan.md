# Plan: v103.3.0 — データ製品間スキーマ契約チェック（`fav mesh validate`）

---

## 実装ステップ（依存順）

### Step 1: バージョン更新

`fav/Cargo.toml` の `version` を `103.2.0` → `103.3.0` に更新する。

---

### Step 2: CHANGELOG 更新（テストより先）

`CHANGELOG.md` 先頭に `## [v103.3.0]` エントリを追加する。

内容:
- `fav/src/driver.rs`: `cmd_mesh_validate` 関数追加
- `fav/src/main.rs`: `mesh validate` サブコマンド dispatch 追加
- `fav/src/driver.rs`: `mod v103300_tests`（2 tests）追加

---

### Step 3: `fav/src/driver.rs` — `cmd_mesh_validate` 実装

`cmd_catalog_list` の直後に追加する。

```rust
/// v103.3.0: `fav mesh validate <file>` — data_product のスキーマ契約チェック
pub fn cmd_mesh_validate(file: &str) {
    let src = std::fs::read_to_string(file).unwrap_or_else(|e| {
        eprintln!("error: cannot read {file}: {e}");
        std::process::exit(1);
    });
    let tokens = crate::frontend::lexer::Lexer::new(&src, file)
        .tokenize()
        .unwrap_or_else(|e| {
            eprintln!("error: lex error in {file}: {e}");
            std::process::exit(1);
        });
    let program = crate::frontend::parser::Parser::new(tokens)
        .parse_program()
        .unwrap_or_else(|e| {
            eprintln!("error: parse error in {file}: {e}");
            std::process::exit(1);
        });

    // 定義済み型名を収集
    let defined_types: std::collections::HashSet<String> = program
        .items
        .iter()
        .filter_map(|item| {
            if let crate::ast::Item::TypeDef(td) = item { Some(td.name.clone()) } else { None }
        })
        .collect();

    // data_product を収集してスキーマ検証
    let mut errors: Vec<String> = Vec::new();
    let mut count = 0usize;
    for item in &program.items {
        if let crate::ast::Item::DataProduct(dp) = item {
            count += 1;
            if let Some(schema) = &dp.schema {
                if !defined_types.contains(schema) {
                    errors.push(format!(
                        "error: data_product '{}': schema '{}' is not defined",
                        dp.name, schema
                    ));
                }
            }
        }
    }

    if errors.is_empty() {
        println!("OK: {count} data product(s) validated");
    } else {
        for e in &errors {
            eprintln!("{e}");
        }
        std::process::exit(1);
    }
}
```

---

### Step 4: `fav/src/main.rs` — `mesh validate` dispatch 追加

既存の `Some("mesh")` アームがあればそこに追加し、なければ新規で追加する。

```rust
Some("mesh") => {
    let sub = args.get(2).map(String::as_str).unwrap_or("");
    match sub {
        "validate" => {
            let file = args.get(3).map(String::as_str).unwrap_or_else(|| {
                eprintln!("usage: fav mesh validate <file.fav>");
                std::process::exit(1);
            });
            driver::cmd_mesh_validate(file);
        }
        _ => {
            eprintln!("unknown mesh subcommand '{sub}'; supported: validate");
            std::process::exit(1);
        }
    }
}
```

---

### Step 5: `fav/src/driver.rs` — `mod v103300_tests` 追加 + バージョン文字列更新

- `mod v103200_tests` の直前に `mod v103300_tests { ... }` を追加（2 テスト）
- driver.rs 内の `103.2.0` を `103.3.0` に一括更新（`replace_all: true`）
- `v103200_tests::changelog_has_v103_2_0` の `103.2.0` を復元する
- `v103200_tests::cargo_toml_version_is_103_2_0` のエラーメッセージを `"Cargo.toml must be 103.2.0"` に修正する

---

### Step 6: `versions/current.md` 更新

- 最終更新: `2026-09-08 (v103.3.0)`
- 最新安定版: `v103.3.0 — fav mesh validate — 4,354 tests`
- 進行中バージョン: `v103.4.0`

---

### Step 7: ロードマップ更新

- `roadmap-v100.1-v105.0.md`: v103.3.0 行を「完了 ✅」に更新

---

### Step 8: ビルド & テスト

```bash
cargo build
cargo test -- --test-threads=1
# 期待: 4,354 tests, 0 failures
```

---

### Step 9: 最終 CI チェック

```bash
cargo clippy --locked -- -D warnings
./target/debug/fav fmt --check self/compiler.fav
./target/debug/fav fmt --check self/checker.fav
```

> **注意**: main.rs に `Some("mesh")` が既に存在する場合は新規アームを追加せず既存 match に `"validate"` を統合すること（`catalog` での unreachable_patterns 教訓）。
