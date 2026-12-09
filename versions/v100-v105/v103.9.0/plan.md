# Plan: v103.9.0 — 安定化・コードフリーズ

## 実装ステップ

### Step 1: バージョン更新
`fav/Cargo.toml` の `version` を `103.8.0` → `103.9.0` に更新する。

### Step 2: CHANGELOG 更新（テストより先に実施）
`CHANGELOG.md` の最上部に `## [v103.9.0]` エントリを追加する。
`changelog_has_v103_9_0` テストが先に通る必要があるため、テストモジュール追加より先に実施する。

エントリ内容:
- 安定化・コードフリーズ（新機能なし）
- `mod v103900_tests`（2 tests）追加

### Step 3: driver.rs — テストモジュール追加 + バージョン文字列更新

`mod v103800_tests` の直前に `mod v103900_tests` を追加する：

```rust
#[cfg(test)]
mod v103900_tests {
    #[test]
    fn cargo_toml_version_is_103_9_0() {
        let s = include_str!("../Cargo.toml");
        assert!(s.contains("version = \"103.9.0\""), "Cargo.toml must be 103.9.0");
    }
    #[test]
    fn changelog_has_v103_9_0() {
        let s = include_str!("../../CHANGELOG.md");
        assert!(s.contains("103.9.0"), "CHANGELOG must mention 103.9.0");
    }
}
```

driver.rs 内の `103.8.0` を `103.9.0` に一括更新する（`replace_all: true`）。
その後、`v103800_tests` の `changelog_has_v103_8_0` アサート行と
`cargo_toml_version_is_103_8_0` エラーメッセージを元の値に復元する。

### Step 4: ロードマップ更新
- `versions/roadmap/roadmap-v103.1-v104.0.md`: v103.9.0 を「完了 ✅」に更新
- `versions/roadmap/roadmap-v100.1-v105.0.md`: 該当行を「完了 ✅」に更新

### Step 5: `versions/current.md` 更新
- 「最終更新」行を `2026-09-09 (v103.9.0)` に更新
- 「最新安定版」を `v103.9.0 — 安定化・コードフリーズ — 4,366 tests` に更新
- 「進行中バージョン」を `v104.0.0` に更新

### Step 6: ビルド & テスト
- `cargo build` 成功確認
- `cargo test -- --test-threads=1` で **4,366 tests, 0 failures** 確認

### Step 7: CI チェック
- `cargo clippy --locked -- -D warnings` pass
- `./target/debug/fav fmt --check self/compiler.fav` pass
- `./target/debug/fav fmt --check self/checker.fav` pass
