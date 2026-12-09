# Plan: v101.7.0 — `Http.post_with_headers` / `Http.patch_with_headers` / `Http.delete_with_headers`

## 背景

3 プリミティブはすでに v100.7.0 で実装済み。本バージョンは確認テスト追加とバージョン管理のみ。

## 実装順序

### Step 1: `fav/Cargo.toml` — バージョン更新（最初に実施）

`version = "101.6.0"` → `version = "101.7.0"`

driver.rs 内の `contains("version = \"101.6.0\"")` および `contains("101.6.0")` を
`contains("version = \"101.7.0\"")` / `contains("101.7.0")` に更新。

---

### Step 2: `fav/src/driver.rs` — `mod v101700_tests` 追加

`mod v101600_tests` の直後に追加する。

```rust
#[cfg(test)]
mod v101700_tests {
    // use super::* は不要（外部シンボル未使用）
    #[test]
    fn checker_rs_registers_http_write_primitives() {
        let src = include_str!("middle/checker.rs");
        assert!(
            src.contains("\"post_with_headers\""),
            "checker.rs should register post_with_headers"
        );
        assert!(
            src.contains("\"patch_with_headers\""),
            "checker.rs should register patch_with_headers"
        );
        assert!(
            src.contains("\"delete_with_headers\""),
            "checker.rs should register delete_with_headers"
        );
    }

    #[test]
    fn client_fav_write_functions_use_http_primitives() {
        let src = std::fs::read_to_string("../runes/sap-odata/client.fav")
            .expect("runes/sap-odata/client.fav should be readable");
        assert!(
            src.contains("Http.post_with_headers"),
            "client.fav odata_create should use Http.post_with_headers"
        );
        assert!(
            src.contains("Http.patch_with_headers"),
            "client.fav odata_update should use Http.patch_with_headers"
        );
        assert!(
            src.contains("Http.delete_with_headers"),
            "client.fav odata_delete should use Http.delete_with_headers"
        );
    }
}
```

---

### Step 3: `CHANGELOG.md` — v101.7.0 エントリ追加

最上部に追加。

---

### Step 4: `versions/current.md` — バージョン更新

---

### Step 5: ビルド & テスト

`cargo build` → `cargo test -j 8 -- --test-threads=1`（4,317 tests 目標）

---

### Step 6: 最終 CI チェック

`cargo clippy --locked -- -D warnings` / `fav fmt --check self/compiler.fav` / `self/checker.fav`
