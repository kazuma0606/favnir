# Plan: v104.0.0 — SAP Data Products 1.0 宣言 ★クリーンアップ

## 実装ステップ

### Step 1: バージョン更新
`fav/Cargo.toml` の `version` を `103.9.0` → `104.0.0` に更新する。

### Step 2: CHANGELOG 更新（テストより先に実施）
`CHANGELOG.md` の最上部に `## [v104.0.0]` エントリを追加する。
`changelog_has_v104_0_0` テストが先に通る必要があるため、テストモジュール追加より先に実施する。

エントリ内容:
- SAP Data Products 1.0 宣言
- `mod v104000_tests`（4 tests）追加（`sap_data_products_guide_exists` / `sap_products_dir_exists` 含む）

### Step 3: driver.rs — テストモジュール追加 + バージョン文字列更新

`mod v103900_tests` の直前に `mod v104000_tests` を追加する（**4 テスト**）：

```rust
#[cfg(test)]
mod v104000_tests {
    #[test]
    fn cargo_toml_version_is_104_0_0() {
        let s = include_str!("../Cargo.toml");
        assert!(s.contains("version = \"104.0.0\""), "Cargo.toml must be 104.0.0");
    }
    #[test]
    fn changelog_has_v104_0_0() {
        let s = include_str!("../../CHANGELOG.md");
        assert!(s.contains("104.0.0"), "CHANGELOG must mention 104.0.0");
    }
    #[test]
    fn sap_data_products_guide_exists() {
        let s = include_str!("../../site/content/docs/guides/sap-data-products.mdx");
        assert!(s.contains("data_product"), "sap-data-products.mdx must exist and contain data_product");
    }
    #[test]
    fn sap_products_dir_exists() {
        let s = include_str!("../../infra/e2e-demo/sap-odata/products/products.fav");
        assert!(s.contains("data_product"), "products/products.fav must exist and contain data_product");
    }
}
```

driver.rs 内の `103.9.0` を `104.0.0` に一括更新する（`replace_all: true`）。
その後、`v103900_tests` の `changelog_has_v103_9_0` アサート行と
`cargo_toml_version_is_103_9_0` エラーメッセージを元の値に復元する。

### Step 4: MILESTONE.md 更新
`MILESTONE.md` の先頭（v103.0.0 エントリの前）に v104.0.0 エントリを追加する。

形式:
```markdown
## v104.0.0（2026-09-09）— SAP Data Products 1.0 宣言

> 「SAP データが、製品になった。...」

**テスト数**: 4,370 tests, 0 failures

### 達成内容（v103.1.0〜v103.9.0）

- `data_product` キーワード（オーナー・SLA・スキーマ宣言）
- `fav catalog list` — データ製品一覧
- `fav mesh validate` — スキーマ契約チェック
- `fav mesh check-sla` — SLA 宣言チェック
- `fav catalog diff` — 後方互換性チェック
- `fav catalog export` — OpenMetadata 互換 JSON 出力
- E2E デモ（`infra/e2e-demo/sap-odata/products/products.fav`）
- Data Products 完全ガイド（`site/content/docs/guides/sap-data-products.mdx`）
```

### Step 5: ロードマップ更新
- `versions/roadmap/roadmap-v103.1-v104.0.md`: v104.0.0 を「完了 ✅」、スプリント終了チェックリスト全項目を `[x]` に更新
- `versions/roadmap/roadmap-v100.1-v105.0.md`: 該当行を「完了 ✅」に更新

### Step 6: `versions/current.md` 更新
- 「最終更新」行を `2026-09-09 (v104.0.0)` に更新
- 「最新安定版」を `v104.0.0 — SAP Data Products 1.0 — 4,370 tests` に更新
- 「進行中バージョン」を `v104.1.0` に更新（次スプリント開始まで暫定）
- マイルストーン一覧に `v104.0 — SAP Data Products 1.0 | **完了** | ...` を追加

### Step 7: ビルド & テスト（クリーンビルド前）
- `cargo build` 成功確認
- `cargo test -- --test-threads=1` で **4,370 tests, 0 failures** 確認

### Step 8: cargo clean + クリーンビルド & テスト
- `cargo clean` 実施
- `cargo build` で `./target/debug/fav` を再生成
- `cargo test -- --test-threads=1` で **4,370 tests, 0 failures** 再確認

### Step 9: CI チェック
- `cargo clippy --locked -- -D warnings` pass
- `./target/debug/fav fmt --check self/compiler.fav` pass
- `./target/debug/fav fmt --check self/checker.fav` pass
