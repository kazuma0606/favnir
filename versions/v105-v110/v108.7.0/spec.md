# v108.7.0 Spec — Playground 更新（SAP サンプルコード）

Date: 2026-09-15
Status: DRAFT

---

## Background

ブラウザ上の Favnir Playground に SAP サンプルコードを追加する。
Playground は WASM で動作し、実際の SAP 接続は行わず型チェックのみを動的に確認できる。

v108.7.0 では以下の 2 点を実施する:
1. `playground_sap_samples` スタブ関数を `driver.rs` に追加する（サンプル名リストを返す）
2. `site/content/docs/playground/sap-samples.mdx` を新規作成する（サンプルガイドページ）

---

## Goals

1. `playground_sap_samples` スタブ関数を `fav/src/driver.rs` に追加する。
   - SAP Playground サンプル名（4 件）の `Vec<&'static str>` を返す。
2. `mod v108700_tests` を `driver.rs` に追加し、2 テストで動作確認する。
3. `site/content/docs/playground/sap-samples.mdx` を新規作成する。

---

## API / 関数シグネチャ

```rust
/// v108.7.0: Playground 更新 — SAP サンプルコード一覧を返す（スタブ）
/// NOTE: v108.7.0 はスタブ実装。後続バージョンで Playground WASM 統合予定。
pub fn playground_sap_samples() -> Vec<&'static str> {
    vec![
        "Hello SAP",
        "BusinessPartner Fetch",
        "Batch Request",
        "Schema Migration",
    ]
}
```

### ロードマップの Playground サンプル一覧

```
Playground サンプル一覧:
  - Hello SAP: ctx.sap.get() の基本的な使い方
  - BusinessPartner Fetch: $filter / $top / $select の型安全クエリ
  - Batch Request: batch.execute() で複数エンティティを一括取得
  - Schema Migration: migrate ブロックの使い方
```

---

## テスト

```rust
#[cfg(test)]
mod v108700_tests {
    #[test]
    fn playground_sap_function_defined() {
        let src = std::fs::read_to_string("src/driver.rs")
            .expect("src/driver.rs should be readable");
        assert!(
            src.contains("Hello SAP"),
            "driver.rs playground_sap_samples should contain Hello SAP sample"
        );
    }
    #[test]
    fn playground_sap_has_four_samples() {
        let samples = super::playground_sap_samples();
        assert_eq!(samples.len(), 4, "playground should have exactly 4 SAP samples");
    }
}
```

---

## site/ MDX ファイル

`site/content/docs/playground/sap-samples.mdx` を新規作成する。内容は SAP Playground サンプルの紹介ページ（スタブ）。

---

## Success Criteria

- `playground_sap_samples` が `fav/src/driver.rs` に存在する
- `site/content/docs/playground/sap-samples.mdx` が存在する
- `cargo test v108700 --bin fav` が 2/2 PASS
- `cargo test -j8 -- --test-threads=1` で 4,470 passed, 0 failures
- `CHANGELOG.md` に `[v108.7.0]` エントリが存在する
- `versions/current.md` が v108.7.0 を指している
- `versions/roadmap/roadmap-v108.1-v109.0.md` の v108.7.0 行が「完了」
- `versions/roadmap/roadmap-v105.1-v110.0.md` の v108.7.0 行が「完了」

---

## Files to Modify

| ファイル | 変更内容 |
|---|---|
| `fav/src/driver.rs` | `playground_sap_samples` 関数追加 + `mod v108700_tests` 追加 |
| `site/content/docs/playground/sap-samples.mdx` | 新規作成（SAP Playground サンプルガイド） |
| `CHANGELOG.md` | v108.7.0 エントリ追加 |
| `versions/current.md` | 最新安定版・進行中バージョン・次に切る版・インストールコマンド更新 |
| `versions/roadmap/roadmap-v108.1-v109.0.md` | v108.7.0 行を「完了」に更新 |
| `versions/roadmap/roadmap-v105.1-v110.0.md` | v108.7.0 行を「完了」に更新 |
