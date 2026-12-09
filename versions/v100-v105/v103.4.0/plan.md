# Plan: v103.4.0 — SLA 違反検出（`fav mesh check-sla`）

---

## 実装ステップ（依存順）

### Step 1: バージョン更新

`fav/Cargo.toml` の `version` を `103.3.0` → `103.4.0` に更新する。

---

### Step 2: CHANGELOG 更新（テストより先）

`CHANGELOG.md` 先頭に `## [v103.4.0]` エントリを追加する。

内容:
- `fav/src/driver.rs`: `SlaViolation` 型・`cmd_mesh_check_sla` 関数追加
- `fav/src/main.rs`: `mesh check-sla` サブコマンド dispatch 追加
- `fav/src/driver.rs`: `mod v103400_tests`（2 tests）追加

---

### Step 3: `fav/src/driver.rs` — `SlaViolation` 型と `cmd_mesh_check_sla` 実装

`cmd_mesh_validate` の直後（`v103300_tests` の前）に追加する。

```rust
/// SLA チェック結果（v103.4.0）
struct SlaViolation {
    product_name: String,
    reason: String,
}

/// `fav mesh check-sla <file> [--product <Name>]` — data_product の SLA 宣言チェック（v103.4.0）
pub fn cmd_mesh_check_sla(file: &str, product_filter: Option<&str>) {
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

    // data_product を収集
    let products: Vec<&crate::ast::DataProductDecl> = program
        .items
        .iter()
        .filter_map(|item| {
            if let crate::ast::Item::DataProduct(dp) = item { Some(dp) } else { None }
        })
        .collect();

    // --product フィルタが指定された場合は絞り込む
    if let Some(name) = product_filter {
        let dp = products.iter().find(|p| p.name == name);
        match dp {
            None => {
                eprintln!("error: data_product '{name}' not found in {file}");
                std::process::exit(1);
            }
            Some(dp) => {
                println!("SLA check: {}", dp.name);
                let sla = dp.sla.as_deref().unwrap_or("-");
                println!("  sla: {sla}");
                if dp.sla.is_none() {
                    println!("  Status: VIOLATION — sla not declared");
                    std::process::exit(1);
                } else {
                    println!("  Status: OK");
                }
            }
        }
        return;
    }

    // 全件チェック
    println!("SLA check: {} data product(s)\n", products.len());
    let mut violations: Vec<SlaViolation> = Vec::new();
    for dp in &products {
        let sla_str = dp.sla.as_deref().unwrap_or("-");
        if dp.sla.is_none() {
            println!("  {:<30} sla: {:<10} VIOLATION: sla not declared", dp.name, sla_str);
            violations.push(SlaViolation {
                product_name: dp.name.clone(),
                reason: "sla not declared".to_string(),
            });
        } else {
            println!("  {:<30} sla: {:<10} OK", dp.name, sla_str);
        }
    }
    println!("\nResult: {} violation(s)", violations.len());
    if !violations.is_empty() {
        std::process::exit(1);
    }
}
```

---

### Step 4: `fav/src/main.rs` — `mesh check-sla` dispatch 追加

既存の `Some("mesh")` アームに `"check-sla"` ケースを追加する。

```rust
"check-sla" => {
    let file = args.iter().skip(3).find(|a| !a.starts_with('-'))
        .map(String::as_str)
        .unwrap_or_else(|| {
            eprintln!("usage: fav mesh check-sla <file.fav> [--product <Name>]");
            std::process::exit(1);
        });
    let product = args.windows(2)
        .find(|w| w[0] == "--product")
        .map(|w| w[1].as_str());
    driver::cmd_mesh_check_sla(file, product);
}
```

---

### Step 5: `fav/src/driver.rs` — `mod v103400_tests` 追加 + バージョン文字列更新

- `mod v103300_tests` の直前に `mod v103400_tests { ... }` を追加（2 テスト）
- driver.rs 内の `103.3.0` を `103.4.0` に一括更新（`replace_all: true`）
- `v103300_tests::changelog_has_v103_3_0` の `103.3.0` を復元する
- `v103300_tests::cargo_toml_version_is_103_3_0` のエラーメッセージを `"Cargo.toml must be 103.3.0"` に修正する

---

### Step 6: ロードマップ更新

- `roadmap-v100.1-v105.0.md`: v103.4.0 行を「完了 ✅」に更新
- `roadmap-v103.1-v104.0.md`: v103.3.0 と v103.4.0 を「完了 ✅」に更新

---

### Step 7: `versions/current.md` 更新

- 最終更新: `2026-09-09 (v103.4.0)`
- 最新安定版: `v103.4.0 — fav mesh check-sla — 4,356 tests`
- 進行中バージョン: `v103.5.0`

---

### Step 8: ビルド & テスト

```bash
cargo build
cargo test -- --test-threads=1
# 期待: 4,356 tests, 0 failures
```

---

### Step 9: 最終 CI チェック

```bash
cargo clippy --locked -- -D warnings
./target/debug/fav fmt --check self/compiler.fav
./target/debug/fav fmt --check self/checker.fav
```
