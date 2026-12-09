# Spec: v104.0.0 — SAP Data Products 1.0 宣言 ★クリーンアップ

## Background

v103.1.0〜v103.9.0 で SAP Data Products スプリントの全機能を実装・安定化した。
v104.0.0 はそれらの成果を宣言するマイルストーンバージョン。
`data_product` キーワードから `fav catalog` / `fav mesh` コマンド群・E2E デモ・ガイドまで、
SAP データを型安全な製品として管理する基盤が完成したことを宣言する。

## 宣言文

> 「SAP データが、製品になった。
>
>  `data_product` でオーナーと SLA を宣言し、
>  `fav catalog list` でチームが管理し、
>  `fav mesh validate` で契約の整合性を保ち、
>  `fav mesh check-sla` で品質を測る。
>
>  SAP データは今、型安全な製品として流通する——
>  これが、SAP Data Products 1.0 である。」

## Goals

1. `fav/Cargo.toml` のバージョンを `103.9.0` → `104.0.0` に更新する
2. `CHANGELOG.md` に v104.0.0 エントリを追加する
3. `fav/src/driver.rs` に `mod v104000_tests` を追加する（**4 tests**）
   - `cargo_toml_version_is_104_0_0`
   - `changelog_has_v104_0_0`
   - `sap_data_products_guide_exists` — `site/content/docs/guides/sap-data-products.mdx` の存在確認
   - `sap_products_dir_exists` — `infra/e2e-demo/sap-odata/products/products.fav` の存在確認（ディレクトリを代表するファイルで検証）
4. `MILESTONE.md` に v104.0.0 エントリを追加する（宣言文 + 達成内容）
5. `cargo clean` を実施し、クリーンビルド + テスト全通過を確認する

## テスト数

- ベースライン: 4,366（v103.9.0 完了）
- 追加: +4（`v104000_tests` の 4 件）
- 目標: **4,370 tests, 0 failures**

## `v104000_tests` 実装詳細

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
        // fav/src/ から ../../site/content/docs/guides/sap-data-products.mdx
        let s = include_str!("../../site/content/docs/guides/sap-data-products.mdx");
        assert!(s.contains("data_product"), "sap-data-products.mdx must exist and contain data_product");
    }
    #[test]
    fn sap_products_dir_exists() {
        // ディレクトリ存在確認はファイルを include_str! することで代用
        // fav/src/ から ../../infra/e2e-demo/sap-odata/products/products.fav
        let s = include_str!("../../infra/e2e-demo/sap-odata/products/products.fav");
        assert!(s.contains("data_product"), "products/products.fav must exist and contain data_product");
    }
}
```

## Success Criteria

- `cargo test`（`cargo clean` 後）で **4,370 tests, 0 failures**
- `mod v104000_tests` に 4 テスト存在する
- `MILESTONE.md` に v104.0.0 エントリが存在する
- `cargo clippy --locked -- -D warnings` pass
- `./target/debug/fav fmt --check self/compiler.fav` pass
- `./target/debug/fav fmt --check self/checker.fav` pass

## Files to Modify

- `fav/Cargo.toml` — version: 103.9.0 → 104.0.0
- `CHANGELOG.md` — v104.0.0 エントリ追加
- `fav/src/driver.rs` — `mod v104000_tests` 追加（4 tests）+ replace_all 103.9.0 → 104.0.0
- `MILESTONE.md` — v104.0.0 エントリ追加
- `versions/current.md` — v104.0.0 に更新
- `versions/roadmap/roadmap-v103.1-v104.0.md` — v104.0.0 を「完了 ✅」、スプリント終了チェックリストを更新
- `versions/roadmap/roadmap-v100.1-v105.0.md` — 同上
