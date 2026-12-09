# Plan: v103.1.0 — `data_product` キーワード定義

---

## 実装ステップ（依存順）

### Step 1: バージョン更新

`fav/Cargo.toml` の `version` を `103.0.0` → `103.1.0` に更新する。

---

### Step 2: CHANGELOG 更新（テストより先）

`CHANGELOG.md` 先頭に `## [v103.1.0]` エントリを追加する。

内容:
- `fav/src/frontend/lexer.rs`: `TkDataProduct` トークン追加
- `fav/src/frontend/parser.rs`: `parse_data_product_decl` 追加
- `fav/src/ast.rs`: `DataProductDecl` ノード追加
- `fav/src/driver.rs`: `mod v103100_tests`（2 tests）追加

---

> **実装順序の方針**: v102.1.0（`api` キーワード）と同じパターン。AST 構造体定義 → lexer トークン → parser ルールの順で追加する。

### Step 3: `fav/src/ast.rs` — `DataProductDecl` ノード追加

```rust
#[derive(Debug, Clone)]
pub struct DataProductDecl {
    pub name: String,
    pub owner: Option<String>,
    pub sla: Option<String>,
    pub schema: Option<String>,
}
```

`TopLevelDecl` enum に `DataProduct(DataProductDecl)` バリアントを追加する。

---

### Step 4: `fav/src/frontend/lexer.rs` — `TkDataProduct` トークン追加

キーワード `data_product` を認識する `TkDataProduct` トークンを追加する。
既存の `keywords` マッチロジックに `"data_product" => TkDataProduct` を追加する。

---

### Step 5: `fav/src/frontend/parser.rs` — `parse_data_product_decl` 追加

```
data_product <Name> {
    owner: "<string>"
    sla: "<string>"
    schema: <Identifier>
}
```

のパースロジックを実装する。`parse_top_level` に `TkDataProduct` ケースを追加する。

---

### Step 6: `fav/src/driver.rs` — `mod v103100_tests` 追加 + バージョン文字列更新

- `mod v103000_tests` の直前に `mod v103100_tests { ... }` を追加（2 テスト）
- driver.rs 内の `103.0.0` を `103.1.0` に一括更新（`replace_all: true`）
  - ただし `v103000_tests::changelog_has_v103_0_0` の `103.0.0` は保持
- `grep "103\.0" fav/src/driver.rs` で確認（`v103000_tests` 内の適切な件数のみ残ること）

---

### Step 7: `versions/current.md` 更新

- 最終更新: `2026-09-08 (v103.1.0)`
- 最新安定版: `v103.1.0 — data_product キーワード定義 — 4,350 tests`
- 進行中バージョン: `v103.2.0`

---

### Step 8: ロードマップ更新

- `roadmap-v100.1-v105.0.md`: v103.1.0 行を「完了 ✅」に更新

---

### Step 9: ビルド & テスト

```bash
cargo build
cargo test -p fav -- --test-threads=1
# 期待: 4,350 tests, 0 failures
```

---

### Step 10: 最終 CI チェック

```bash
cargo clippy --locked -- -D warnings
./target/debug/fav fmt --check self/compiler.fav
./target/debug/fav fmt --check self/checker.fav
```
