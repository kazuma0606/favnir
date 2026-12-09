# Plan: v101.8.0 — SAP HTTP クライアント完全ガイド

## 実装順序

### Step 1: `fav/Cargo.toml` — バージョン更新（最初に実施）

`version = "101.7.0"` → `version = "101.8.0"`

driver.rs 内の `contains("version = \"101.7.0\"")` および `contains("101.7.0")` を更新。

---

### Step 2: `site/content/docs/guides/sap-http-client.mdx` — 新規作成

以下の構成で作成する。

```mdx
---
title: "SAP HTTP Client Guide"
order: 15
category: "Guide"
description: "Favnir SAP HTTP クライアントの完全ガイド（認証・CSRF・ページネーション・リトライ・mock）"
---

# SAP HTTP Client Guide

（1）概要 → （2）fav.toml 設定 → （3）認証 → （4）CSRF トークン →
（5）OData ページネーション → （6）タイムアウト / リトライ → （7）write 操作 →
（8）fav sap ping → （9）fav sap-mock
```

重要: Favnir コード例は `let` でなく `bind` を使う。

---

### Step 3: `fav/src/driver.rs` — `mod v101800_tests` 追加

`mod v101700_tests` の直後に追加する。

```rust
#[cfg(test)]
mod v101800_tests {
    #[test]
    fn sap_http_client_guide_exists() {
        assert!(
            std::path::Path::new("../site/content/docs/guides/sap-http-client.mdx").exists(),
            "sap-http-client.mdx should exist in site/content/docs/guides/"
        );
    }

    #[test]
    fn sap_http_client_guide_covers_key_topics() {
        let src = std::fs::read_to_string("../site/content/docs/guides/sap-http-client.mdx")
            .expect("sap-http-client.mdx should be readable");
        assert!(src.contains("CSRF"), "guide should cover CSRF token");
        assert!(
            src.contains("OAuth2") || src.contains("Bearer"),
            "guide should cover OAuth2/Bearer auth"
        );
        assert!(
            src.contains("nextLink") || src.contains("ページネーション"),
            "guide should cover pagination"
        );
        assert!(src.contains("fav sap ping"), "guide should cover fav sap ping");
        assert!(src.contains("fav sap-mock"), "guide should cover fav sap-mock");
    }
}
```

---

### Step 4: `CHANGELOG.md` — v101.8.0 エントリ追加

最上部に追加。

---

### Step 5: `versions/current.md` — バージョン更新

---

### Step 6: ビルド & テスト

`cargo build` → `cargo test -j 8 -- --test-threads=1`（4,319 tests 目標）

---

### Step 7: 最終 CI チェック

`cargo clippy --locked -- -D warnings` / `fav fmt --check self/compiler.fav` / `self/checker.fav`
