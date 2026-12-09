# v104.7.0 Plan — 総合ドキュメント整備

Date: 2026-09-10
Status: 未着手

---

## 実装ステップ

### Step 1: 事前確認

- `fav/Cargo.toml` の version が `104.0.0` であることを確認する
- `fav/src/driver.rs` に `mod v104600_tests` が存在することを確認する
- `cargo test -- --test-threads=1` で現在のベース数が 4382 であることを確認する
- `fav/tmp/hello.fav` が存在することを確認する

### Step 2: MDX ガイド作成

`site/content/docs/guides/sap-real-world-platform.mdx` を新規作成する。

フロントマター:
```yaml
---
title: SAP Real-World Platform ガイド
description: Favnir を使った SAP S/4HANA 連携の完全ガイド（v101〜v104）
---
```

以下の 6 セクションを含む:
1. はじめに（対象読者・`fav doctor --sap` による確認）
2. E2E セットアップ（Docker + `fav run` + `fav serve`）
3. HTTP クライアント設定（CSRF / OAuth2 / ページネーション）
4. REST API 公開（`api` キーワード / `fav serve` / Lambda）
5. Data Product 管理（`data_product` / `fav catalog` / `fav mesh`）
6. トラブルシューティング（`fav doctor --sap` / `fav sap ping` / E0430〜E0439）

### Step 3: CHANGELOG 更新

`CHANGELOG.md` の先頭に v104.7.0 エントリを追加する。

### Step 4: driver.rs に v104700_tests 追加

- `v104600_tests` の `#[cfg(test)]` 行の直前に挿入する
- `#[cfg(test)]` を 1 つだけ付与する
- `include_str!` を使用する（コンパイル時パス、`fav/src/` 基点）

```rust
#[cfg(test)]
mod v104700_tests {
    #[test]
    fn sap_real_world_guide_exists() {
        let _ = include_str!("../../site/content/docs/guides/sap-real-world-platform.mdx");
    }
    #[test]
    fn sap_real_world_guide_has_troubleshooting() {
        let guide = include_str!("../../site/content/docs/guides/sap-real-world-platform.mdx");
        assert!(guide.contains("fav doctor --sap"), "guide must contain fav doctor --sap");
    }
}
```

### Step 5: テスト実行

- `cargo test v104700` で 2/2 PASS を確認する
- `cargo test -- --test-threads=1` で 4384 passed, 0 failures を確認する

### Step 6: versions/current.md 更新

最新安定版を v104.7.0 に更新する。

### Step 7: CI チェック

- `cargo clippy --locked -- -D warnings`
- `./target/debug/fav fmt --check self/compiler.fav`
- `./target/debug/fav fmt --check self/checker.fav`

---

## 注意事項

- `include_str!` のパスは `fav/src/` からの相対パス → `"../../site/content/docs/guides/sap-real-world-platform.mdx"`
- `include_str!` を使うためテストに `use super::*;` は不要
- `v104700_tests` は `v104600_tests` の `#[cfg(test)]` 行の直前に挿入する
- MDX は Favnir コードサンプルに `bind` を使う（`let` は使わない）
