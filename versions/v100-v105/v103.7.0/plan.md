# Plan: v103.7.0 — E2E デモ（SAP Data Products）

## 実装ステップ

### Step 1: バージョン更新
`fav/Cargo.toml` の `version` を `103.6.0` → `103.7.0` に更新する。

### Step 2: CHANGELOG 更新（テストより先に実施）
`CHANGELOG.md` の最上部に `## [v103.7.0]` エントリを追加する。
`changelog_has_v103_7_0` テストが先に通る必要があるため、テストモジュール追加より先に実施する。

エントリ内容:
- `infra/e2e-demo/sap-odata/products/products.fav` 作成（2 data_product 宣言）
- `infra/e2e-demo/sap-odata/products/README.md` 作成（E2E デモ手順）
- `mod v103700_tests`（2 tests）追加

### Step 3: E2E デモファイル作成

#### 3-1: `infra/e2e-demo/sap-odata/products/products.fav`
BusinessPartner / SalesOrder の型定義と data_product 宣言を含む単一ファイル。

**BusinessPartner**:
- `partner_id: String` / `company_name: String` / `country: String` / `email: String?` / `category: String`
- `BusinessPartnerProduct`: owner `"data-platform-team"`, version `"1.0.0"`, sla `"99.9%"`, schema `BusinessPartner`

**SalesOrder**:
- `order_id: String` / `partner_id: String` / `amount: Float` / `currency: String` / `status: String`
- `SalesOrderProduct`: owner `"sales-team"`, version `"1.0.0"`, sla `"99.5%"`, schema `SalesOrder`

#### 3-2: `infra/e2e-demo/sap-odata/products/README.md`
デモ手順を記載する：
1. `fav catalog list` で製品一覧表示
2. `fav mesh validate` でスキーマ契約チェック
3. `fav mesh check-sla` で SLA 宣言チェック
4. `fav catalog export --out catalog.json` でカタログ JSON 出力

### Step 4: driver.rs — テストモジュール追加 + バージョン文字列更新

`mod v103600_tests` の直前に `mod v103700_tests` を追加する：

```rust
#[cfg(test)]
mod v103700_tests {
    #[test]
    fn cargo_toml_version_is_103_7_0() {
        let s = include_str!("../Cargo.toml");
        assert!(s.contains("version = \"103.7.0\""), "Cargo.toml must be 103.7.0");
    }
    #[test]
    fn changelog_has_v103_7_0() {
        let s = include_str!("../../CHANGELOG.md");
        assert!(s.contains("103.7.0"), "CHANGELOG must mention 103.7.0");
    }
}
```

デモファイルの存在確認テスト（`sap_products_fav_exists` / `sap_products_readme_exists`）は
v104.0.0 の `v104000_tests`（+4 テスト）で行う。本バージョンは +2（4,362）のまま。

driver.rs 内の `103.6.0` を `103.7.0` に一括更新する（`replace_all: true`）。
その後、`v103600_tests` の `changelog_has_v103_6_0` アサート行と
`cargo_toml_version_is_103_6_0` エラーメッセージを元の値に復元する。

### Step 5: ロードマップ更新
- `versions/roadmap/roadmap-v103.1-v104.0.md`: v103.7.0 を「完了 ✅」に更新
- `versions/roadmap/roadmap-v100.1-v105.0.md`: 該当行を「完了 ✅」に更新

### Step 6: `versions/current.md` 更新
- 「最終更新」行を `2026-09-09 (v103.7.0)` に更新
- 「最新安定版」を `v103.7.0 — SAP E2E デモ — 4,362 tests` に更新
- 「進行中バージョン」を `v103.8.0` に更新

### Step 7: ビルド & テスト
- `cargo build` 成功確認
- `cargo test -- --test-threads=1` で **4,362 tests, 0 failures** 確認

### Step 8: CI チェック
- `cargo clippy --locked -- -D warnings` pass
- `./target/debug/fav fmt --check self/compiler.fav` pass
- `./target/debug/fav fmt --check self/checker.fav` pass
