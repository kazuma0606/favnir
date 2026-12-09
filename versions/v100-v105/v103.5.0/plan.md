# Plan: v103.5.0 — データ製品バージョン管理（`fav catalog diff`）

---

## 実装ステップ（依存順）

### Step 1: バージョン更新

`fav/Cargo.toml` の `version` を `103.4.0` → `103.5.0` に更新する。

---

### Step 2: CHANGELOG 更新（テストより先）

`CHANGELOG.md` 先頭に `## [v103.5.0]` エントリを追加する。

内容:
- `fav/src/ast.rs`: `DataProductDecl` に `version: Option<String>` フィールド追加
- `fav/src/frontend/parser.rs`: `parse_data_product_decl` で `version:` キー解析
- `fav/src/driver.rs`: `type_expr_to_str` ヘルパー + `cmd_catalog_diff` 関数追加
- `fav/src/main.rs`: `catalog diff` サブコマンド dispatch 追加
- `fav/src/driver.rs`: `mod v103500_tests`（2 tests）追加

---

### Step 3: `fav/src/ast.rs` — `DataProductDecl.version` フィールド追加

`DataProductDecl` 構造体に `pub version: Option<String>` フィールドを追加する（`owner` の直後）。

追加後、プロジェクト全体で `DataProductDecl {` を検索し、全初期化箇所に `version: None` を追加すること:
```bash
grep -rn "DataProductDecl {" fav/src/
```
通常は `parse_data_product_decl` の 1 箇所のみだが、他ファイルへの影響を必ず確認する。

```rust
pub struct DataProductDecl {
    pub name: String,
    pub owner: Option<String>,
    pub version: Option<String>,   // ← 追加（v103.5.0）
    pub sla: Option<String>,
    pub schema: Option<String>,
    pub span: Span,
}
```

---

### Step 4: `fav/src/frontend/parser.rs` — `version:` キー解析

`parse_data_product_decl` の `while` ループ内で `"version"` キーを処理する。
`"owner"` / `"sla"` / `"schema"` と同じパターンで文字列値を `expect_str()` で読む。

```rust
"version" => decl.version = Some(self.expect_str()?),
```

---

### Step 5: `fav/src/driver.rs` — `type_expr_to_str` ヘルパー + `cmd_catalog_diff` 実装

`cmd_catalog_diff` を `cmd_catalog_list` の直後（`cmd_mesh_validate` の前）に追加する。

#### `type_expr_to_str` ヘルパー

実際の `TypeExpr` バリアント（`fav/src/ast.rs` line 101〜）:
- `Named(String, Vec<TypeExpr>, Span)` — 3要素（名前, 型引数, Span）
- `Optional(Box<TypeExpr>, Span)` — 2要素（内側の型, Span）
- `List<T>` は `Named("List", [T], _)` として表現される

```rust
fn type_expr_to_str(ty: &crate::ast::TypeExpr) -> String {
    match ty {
        crate::ast::TypeExpr::Named(n, args, _) => {
            if args.is_empty() {
                n.clone()
            } else {
                format!("{}<{}>", n, args.iter().map(type_expr_to_str).collect::<Vec<_>>().join(", "))
            }
        }
        crate::ast::TypeExpr::Optional(inner, _) => format!("{}?", type_expr_to_str(inner)),
        _ => format!("{ty:?}"),
    }
}
```

#### `cmd_catalog_diff` 関数

```rust
pub fn cmd_catalog_diff(product: &str, from_file: &str, to_file: &str) {
    // 1. 両ファイルを lex/parse
    // 2. 各ファイルから data_product を名前で検索（見つからなければ exit(1)）
    // 3. schema: フィールドを取得（なければ exit(1)）
    // 4. TypeDef を検索して TypeBody::Record のフィールドを HashMap<String, String> に変換
    //    （Record 以外は exit(1)）
    // 5. ADDED / REMOVED / CHANGED(compatible: T→T?) / CHANGED(BREAKING) を計算して出力
    // 6. BREAKING_CHANGE があれば exit(1)、なければ exit(0)
}
```

---

### Step 6: `fav/src/main.rs` — `catalog diff` dispatch 追加

既存の `Some("catalog")` アームに `"diff"` ケースを追加する。

```rust
"diff" => {
    let product = args.windows(2)
        .find(|w| w[0] == "--product")
        .map(|w| w[1].as_str())
        .unwrap_or_else(|| {
            eprintln!("usage: fav catalog diff --product <Name> --from <old.fav> --to <new.fav>");
            std::process::exit(1);
        });
    let from_file = args.windows(2)
        .find(|w| w[0] == "--from")
        .map(|w| w[1].as_str())
        .unwrap_or_else(|| {
            eprintln!("usage: fav catalog diff --product <Name> --from <old.fav> --to <new.fav>");
            std::process::exit(1);
        });
    let to_file = args.windows(2)
        .find(|w| w[0] == "--to")
        .map(|w| w[1].as_str())
        .unwrap_or_else(|| {
            eprintln!("usage: fav catalog diff --product <Name> --from <old.fav> --to <new.fav>");
            std::process::exit(1);
        });
    driver::cmd_catalog_diff(product, from_file, to_file);
}
```

---

### Step 7: `fav/src/driver.rs` — `mod v103500_tests` 追加 + バージョン文字列更新

- `mod v103400_tests` の直前に `mod v103500_tests { ... }` を追加（2 テスト）
- driver.rs 内の `103.4.0` を `103.5.0` に一括更新（`replace_all: true`）
- `v103400_tests::changelog_has_v103_4_0` の `103.4.0` を復元する
- `v103400_tests::cargo_toml_version_is_103_4_0` のエラーメッセージを `"Cargo.toml must be 103.4.0"` に戻す

---

### Step 8: ロードマップ更新

- `roadmap-v100.1-v105.0.md`: v103.5.0 行を「完了 ✅」に更新
- `roadmap-v103.1-v104.0.md`: v103.5.0 を「完了 ✅」に更新

---

### Step 9: `versions/current.md` 更新

- 最終更新: `2026-09-09 (v103.5.0)`
- 最新安定版: `v103.5.0 — fav catalog diff — 4,358 tests`
- 進行中バージョン: `v103.6.0`

---

### Step 10: ビルド & テスト

```bash
cargo build
cargo test -- --test-threads=1
# 期待: 4,358 tests, 0 failures
```

---

### Step 11: 最終 CI チェック

```bash
cargo clippy --locked -- -D warnings
./target/debug/fav fmt --check self/compiler.fav
./target/debug/fav fmt --check self/checker.fav
```

---

## 注意事項

### `TypeExpr` バリアント確認

`type_expr_to_str` を実装する前に、`fav/src/ast.rs` の `TypeExpr` enum のバリアント一覧を確認すること。
`Named` / `Option` / `List` 以外のバリアント（`Tuple`, `Fn`, etc.）は `format!("{ty:?}")` でフォールバックする。

### `DataProductDecl.version` 追加後のコンパイルエラー対応

`DataProductDecl` にフィールドを追加すると、構造体を初期化している箇所（`parse_data_product_decl` の `DataProductDecl { ... }`）でコンパイルエラーが発生する。
初期値として `version: None` を追加すること。

### `cmd_catalog_list` への影響なし

`cmd_catalog_list` は `dp.name` / `dp.owner` / `dp.sla` / `dp.schema` のみ参照するため、
`version` フィールド追加による修正は不要。
