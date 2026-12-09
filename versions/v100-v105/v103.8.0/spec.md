# Spec: v103.8.0 — サイトドキュメント（Data Products ガイド）

## Background

v103.1.0〜v103.7.0 で SAP Data Products 基盤（`data_product` キーワード・`fav catalog` / `fav mesh` コマンド群・E2E デモ）を構築した。
ユーザーがこれらの機能を利用できるよう、公式サイトにガイドドキュメントを追加する。

## Goals

1. `site/content/docs/guides/sap-data-products.mdx` を新規作成する
   - `data_product` 宣言構文の説明
   - `fav catalog list` / `fav catalog diff` / `fav catalog export` の使い方
   - `fav mesh validate` / `fav mesh check-sla` の使い方
   - E2E デモ手順（`products.fav` ベース）
2. `fav/src/driver.rs` に `mod v103800_tests` を追加する（2 tests）
   - `cargo_toml_version_is_103_8_0`
   - `changelog_has_v103_8_0`

> **テスト数**: ロードマップは +2（4,362 → 4,364）。`mod v103800_tests` は `cargo_toml + changelog`
> の 2 件のみ。
>
> **v104.0.0 への引き継ぎ**: ガイド存在確認テスト `sap_data_products_guide_exists` は
> v104.0.0 の `v104000_tests`（+4 テスト）で追加される。ファイルは必ず本バージョンで作成すること。

## MDX ドキュメント内容

### ファイル: `site/content/docs/guides/sap-data-products.mdx`

**frontmatter**:
- `title: "SAP Data Products Guide"`
- `order: 14`
- `category: "Guide"`
- `description: "SAP データを data_product として管理する完全ガイド（fav catalog / fav mesh）"`

**セクション構成**:
1. 全体像（コマンド一覧テーブル）
2. `data_product` 宣言構文
3. `fav catalog list` — データ製品一覧
4. `fav mesh validate` — スキーマ契約チェック
5. `fav mesh check-sla` — SLA 宣言チェック
6. `fav catalog diff` — スキーマ差分（後方互換性チェック）
7. `fav catalog export` — JSON カタログ出力（OpenMetadata 互換）
8. E2E デモ手順

## Success Criteria

- `site/content/docs/guides/sap-data-products.mdx` が存在する
- `cargo test` で 4,364 tests（+2）, 0 failures
- `mod v103800_tests` に 2 テスト存在する（`cargo_toml_version_is_103_8_0` / `changelog_has_v103_8_0`）
- `cargo clippy --locked -- -D warnings` pass

## Files to Modify

- `fav/Cargo.toml` — version: 103.7.0 → 103.8.0
- `CHANGELOG.md` — v103.8.0 エントリ追加
- `fav/src/driver.rs` — `mod v103800_tests` 追加
- `versions/current.md` — v103.8.0 に更新

## Files to Create

- `site/content/docs/guides/sap-data-products.mdx`
