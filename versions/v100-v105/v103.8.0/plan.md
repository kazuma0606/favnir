# Plan: v103.8.0 — サイトドキュメント（Data Products ガイド）

## 実装ステップ

### Step 1: バージョン更新
`fav/Cargo.toml` の `version` を `103.7.0` → `103.8.0` に更新する。

### Step 2: CHANGELOG 更新（テストより先に実施）
`CHANGELOG.md` の最上部に `## [v103.8.0]` エントリを追加する。
`changelog_has_v103_8_0` テストが先に通る必要があるため、テストモジュール追加より先に実施する。

エントリ内容:
- `site/content/docs/guides/sap-data-products.mdx` 作成（SAP Data Products ガイド）
- `mod v103800_tests`（2 tests）追加

### Step 3: `site/content/docs/guides/sap-data-products.mdx` 作成

既存ガイド（`sap-api-exposure.mdx` など）の形式に倣い、以下の frontmatter で作成する:

```
---
title: "SAP Data Products Guide"
order: 14
category: "Guide"
description: "SAP データを data_product として管理する完全ガイド（fav catalog / fav mesh）"
---
```

セクション構成（詳細は spec.md 参照）:
1. 全体像テーブル（`data_product` → `fav catalog list` → `fav mesh validate` → `fav mesh check-sla` → `fav catalog diff` → `fav catalog export`）
2. `data_product` 宣言構文（products.fav の BusinessPartner 例をベースに）
3. `fav catalog list <file>` — コマンド例 + 期待出力
4. `fav mesh validate <file>` — コマンド例 + 期待出力
5. `fav mesh check-sla <file>` — コマンド例 + 期待出力
6. `fav catalog diff --product <Name> --from <old.fav> --to <new.fav>` — コマンド例 + 互換性出力
7. `fav catalog export <file> --out catalog.json` — コマンド例 + JSON 出力
8. E2E デモ（products.fav ベース、Step 1〜4 の通し手順）

### Step 4: driver.rs — テストモジュール追加 + バージョン文字列更新

`mod v103700_tests` の直前に `mod v103800_tests` を追加する：

```rust
#[cfg(test)]
mod v103800_tests {
    #[test]
    fn cargo_toml_version_is_103_8_0() {
        let s = include_str!("../Cargo.toml");
        assert!(s.contains("version = \"103.8.0\""), "Cargo.toml must be 103.8.0");
    }
    #[test]
    fn changelog_has_v103_8_0() {
        let s = include_str!("../../CHANGELOG.md");
        assert!(s.contains("103.8.0"), "CHANGELOG must mention 103.8.0");
    }
}
```

driver.rs 内の `103.7.0` を `103.8.0` に一括更新する（`replace_all: true`）。
その後、`v103700_tests` の `changelog_has_v103_7_0` アサート行と
`cargo_toml_version_is_103_7_0` エラーメッセージを元の値に復元する。

### Step 5: ロードマップ更新
- `versions/roadmap/roadmap-v103.1-v104.0.md`: v103.8.0 を「完了 ✅」に更新
- `versions/roadmap/roadmap-v100.1-v105.0.md`: 該当行を「完了 ✅」に更新

### Step 6: `versions/current.md` 更新
- 「最終更新」行を `2026-09-09 (v103.8.0)` に更新
- 「最新安定版」を `v103.8.0 — SAP Data Products ガイド — 4,364 tests` に更新
- 「進行中バージョン」を `v103.9.0` に更新

### Step 7: ビルド & テスト
- `cargo build` 成功確認
- `cargo test -- --test-threads=1` で **4,364 tests, 0 failures** 確認

### Step 8: CI チェック
- `cargo clippy --locked -- -D warnings` pass
- `./target/debug/fav fmt --check self/compiler.fav` pass
- `./target/debug/fav fmt --check self/checker.fav` pass
