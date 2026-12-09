# v105.4.0 Plan — マルチシステム接続

---

## 実装ステップ

### Step 1: 事前確認

- `fav/Cargo.toml` の version が `105.0.0` であることを確認する
- `fav/src/driver.rs` に `mod v105300_tests` が存在することを確認する
- `cargo test -- --test-threads=1` で 4,398 tests pass（0 failures）を確認する
- `runes/sap-odata/sap_odata.fav` が存在することを確認する

### Step 2: `runes/sap-odata/sap_odata.fav` に `sap_system` を追加

ファイル末尾に以下を追記する。

```favnir
-- 名前付き SAP システムの接続識別子を返す
-- sap_client: ベース SAP 接続（デフォルト環境）
-- system_name: fav.toml [sap.systems.*] で定義したシステム名（例: "dev" / "prod"）
-- NOTE: v105.4.0 はスタブ実装。後続バージョンで fav.toml [sap.systems.*] を読み込む実装に昇格予定。
public fn sap_system(sap_client: String, system_name: String) -> String {
    sap_client ++ "?system=" ++ system_name
}
```

### Step 3: CHANGELOG + `versions/current.md` 更新

`CHANGELOG.md` の先頭（v105.3.0 エントリの直前）に v105.4.0 エントリを追加する。

```markdown
## [v105.4.0] — 2026-09-12 — マルチシステム接続

### Added
- `runes/sap-odata/sap_odata.fav`: `public fn sap_system` 追加（名前付き SAP システム接続スタブ）
- `fav/src/driver.rs`: `mod v105400_tests`（2 tests: `sap_odata_fav_has_sap_system` / `sap_odata_fav_exists`）追加（total: 4,400 tests）
```

`versions/current.md` の進行中バージョン欄を v105.4.0 に更新する。

### Step 4: `driver.rs` に `mod v105400_tests` 追加

`mod v105300_tests` の `#[cfg(test)]` 行の直前に以下を挿入する。

```rust
#[cfg(test)]
mod v105400_tests {
    // use super::* は不要（include_str! のみ使用）
    #[test]
    fn sap_odata_fav_has_sap_system() {
        let src = include_str!("../../runes/sap-odata/sap_odata.fav");
        assert!(
            src.contains("public fn sap_system"),
            "sap_odata.fav must have public fn sap_system"
        );
    }

    #[test]
    fn sap_odata_fav_exists() {
        let src = include_str!("../../runes/sap-odata/sap_odata.fav");
        assert!(
            src.contains("SapConfig"),
            "sap_odata.fav must exist and contain SapConfig"
        );
    }
}
```

### Step 5: テスト実行

```bash
cargo test v105400 -- --test-threads=1   # 2/2 PASS 確認
cargo test -- --test-threads=1           # 4400 passed, 0 failures 確認
cargo test -- --test-threads=8           # 並列テスト対応確認
```

### Step 6: CI チェック

```bash
cargo clippy --locked -- -D warnings
./target/debug/fav fmt --check self/compiler.fav
./target/debug/fav fmt --check self/checker.fav
```

---

## 依存関係図

```
Step 1（事前確認）
  ↓
Step 2（sap_odata.fav に sap_system 追加）
  ↓
Step 3（CHANGELOG + current.md 更新）
  ↓
Step 4（driver.rs テスト追加）
  ↓
Step 5（テスト実行）
  ↓
Step 6（CI チェック）
```
