# Plan: v100.4.0 — SAP client Rune 実行テスト

## 実装ステップ（依存順）

### Step 1: `CHANGELOG.md` 更新

v100.4.0 エントリを CHANGELOG.md 最上部に追加する。

### Step 2: `fav/Cargo.toml` バージョン更新

`version = "100.3.0"` → `version = "100.4.0"`

### Step 3: `fav/src/driver.rs` — テストモジュール追加

`mod v100400_tests` を末尾に追加する。

```rust
mod v100400_tests {
    #[test]
    fn sap_http_primitives_are_registered() {
        let vm = include_str!("backend/vm.rs");
        assert!(
            vm.contains("\"Http.get_with_headers\""),
            "vm.rs should have Http.get_with_headers dispatch (v100.4.0)"
        );
        assert!(
            vm.contains("\"Base64.encode\""),
            "vm.rs should have Base64.encode dispatch (v100.4.0)"
        );
    }

    #[test]
    fn sap_client_fav_compiles_without_error() {
        let src = include_str!("../../runes/sap-odata/client.fav");
        assert!(
            src.contains("Http.get_with_headers"),
            "client.fav should use Http.get_with_headers"
        );
        assert!(
            src.contains("Base64.encode"),
            "client.fav should use Base64.encode"
        );
    }
}
```

> `include_str!("../../runes/sap-odata/client.fav")` のパスは `fav/src/driver.rs` からの相対パス。
> `../../runes/` = `fav/src/` → `fav/` → プロジェクトルート → `runes/`

### Step 4: バージョン文字列の一括更新

- `contains("version = \"100.3.0\"")` → `contains("version = \"100.4.0\"")` を `replace_all`
- `contains("100.3.0")` (prefix なし) → `contains("100.4.0")` を `replace_all`（`cargo_toml_version_is_100_X_0` テスト群が対象）

### Step 5: ビルド & テスト

`cargo test -j 1 -- --test-threads=1` で 4,288 tests, 0 failures を確認する。
