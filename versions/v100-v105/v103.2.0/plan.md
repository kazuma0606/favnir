# Plan: v103.2.0 — `fav catalog list`

---

## 実装ステップ（依存順）

### Step 1: バージョン更新

`fav/Cargo.toml` の `version` を `103.1.0` → `103.2.0` に更新する。

---

### Step 2: CHANGELOG 更新（テストより先）

`CHANGELOG.md` 先頭に `## [v103.2.0]` エントリを追加する。

内容:
- `fav/src/driver.rs`: `cmd_catalog_list` 関数追加
- `fav/src/main.rs`: `catalog list` サブコマンド dispatch 追加
- `fav/src/driver.rs`: `mod v103200_tests`（2 tests）追加

---

### Step 3: `fav/src/driver.rs` — `cmd_catalog_list` 実装

v102.x.0 の `cmd_api_spec` パターンに倣って実装する。

```rust
/// v103.2.0: `fav catalog list <file>` — data_product 宣言の一覧表示
pub fn cmd_catalog_list(file: &str) {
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
    let products: Vec<&crate::ast::DataProductDecl> = program
        .items
        .iter()
        .filter_map(|item| {
            if let crate::ast::Item::DataProduct(dp) = item { Some(dp) } else { None }
        })
        .collect();
    if products.is_empty() {
        println!("(no data products found)");
        return;
    }
    println!("{:<30} {:<20} {:<10} {}", "NAME", "OWNER", "SLA", "SCHEMA");
    for dp in products {
        println!(
            "{:<30} {:<20} {:<10} {}",
            dp.name,
            dp.owner.as_deref().unwrap_or("-"),
            dp.sla.as_deref().unwrap_or("-"),
            dp.schema.as_deref().unwrap_or("-"),
        );
    }
}
```

---

### Step 4: `fav/src/main.rs` — `catalog list` dispatch 追加

既存の `["api-spec", ...]` dispatch パターンの直後に追加する:

```rust
["catalog", "list", file] => driver::cmd_catalog_list(file),
```

---

### Step 5: `fav/src/driver.rs` — `mod v103200_tests` 追加 + バージョン文字列更新

- `mod v103100_tests` の直前に `mod v103200_tests { ... }` を追加（2 テスト）
- driver.rs 内の `103.1.0` を `103.2.0` に一括更新（`replace_all: true`）
- `v103100_tests::changelog_has_v103_1_0` の `103.1.0` を復元する

---

### Step 6: `versions/current.md` 更新

- 最終更新: `2026-09-08 (v103.2.0)`
- 最新安定版: `v103.2.0 — fav catalog list — 4,352 tests`
- 進行中バージョン: `v103.3.0`

---

### Step 7: ロードマップ更新

- `roadmap-v100.1-v105.0.md`: v103.2.0 行を「完了 ✅」に更新

---

### Step 8: ビルド & テスト

```bash
cargo build
cargo test -- --test-threads=1
# 期待: 4,352 tests, 0 failures
```

---

### Step 9: 最終 CI チェック

```bash
cargo clippy --locked -- -D warnings
./target/debug/fav fmt --check self/compiler.fav
./target/debug/fav fmt --check self/checker.fav
```
