# v107.0.0 Spec — Language Power 2.0 宣言 ★クリーンアップ

Date: 2026-09-13
Status: 計画中

---

## Background

v106.9.0 でコードフリーズ・最終確認が完了した。
v107.0.0 では Language Power 2.0 スプリント（v106.1〜v106.9）の成果を正式宣言し、`fav/Cargo.toml` のバージョンを `107.0.0` に更新する大クリーンアップを行う。

> **テスト数について**: ロードマップの完了条件は `4,436`（v106.6.0 完了を前提）だが、v106.6.0 をスキップしたため実際の完了テスト数は `4,430+4=4,434` となる。

### 宣言文

> 「Favnir の言語表現力が、SAP データ処理の現場要求に応えるレベルになった。
>  型安全なフィルター・宣言的スキーマ進化・エンティティバリデーター——
>  SAP コードを書く際の「これはどう書くのか？」という問いに、
>  Favnir は型安全かつ宣言的な答えを持つようになった。
>  Language Power 2.0 宣言。」

---

## Goals

1. `fav/Cargo.toml` の version を `106.0.0` → `107.0.0` に変更する
2. `MILESTONE.md` に v107.0.0 エントリを追加する
3. `CHANGELOG.md` に v107.0.0 エントリを追加する
4. `fav/src/driver.rs` に `mod v107000_tests`（4 tests）を追加する
5. 既存の `cargo_toml_version_is_106_0_0` テストを `cargo_toml_version_is_107_0_0` に更新する
6. `cargo clean` を実施してクリーンビルドを確認する

---

## Tests（mod v107000_tests）

```rust
#[cfg(test)]
mod v107000_tests {
    #[test]
    fn cargo_toml_version_is_107_0_0() {
        let src = include_str!("../Cargo.toml");
        assert!(src.contains("version = \"107.0.0\""), "Cargo.toml must be 107.0.0");
    }

    #[test]
    fn changelog_has_v107_0_0() {
        let src = include_str!("../../CHANGELOG.md");
        assert!(src.contains("[v107.0.0]"), "CHANGELOG must have v107.0.0 entry");
    }

    #[test]
    fn milestone_has_language_power_2() {
        let src = include_str!("../../MILESTONE.md");
        assert!(src.contains("Language Power 2.0"), "MILESTONE.md must have Language Power 2.0 entry");
    }

    #[test]
    fn migrate_rune_file_exists() {
        let src = include_str!("../../runes/sap-odata/migrate.fav");
        assert!(src.contains("migrate_plan"), "runes/sap-odata/migrate.fav must contain migrate_plan");
    }
}
```

---

## Error Codes

なし

---

## Success Criteria

- `fav/Cargo.toml` の version が `107.0.0` である
- `MILESTONE.md` に `Language Power 2.0 宣言` が存在する
- `CHANGELOG.md` に `[v107.0.0]` エントリが存在する
- `cargo test v107000` が 4/4 PASS
- `cargo test -- --test-threads=1` で 4,434 passed, 0 failures（clean ビルド後）
- `versions/current.md` が v107.0.0 を指していること
- `roadmap-v105.1-v110.0.md` の v107.0.0 行が「完了」であること
- `runes/sap-odata/pipeline.fav` に `pipeline_fold` / `pipeline_window` が存在する（v106.4.0 実装済み — 前提確認）
- `cargo clippy --locked -- -D warnings` が pass する
- `./target/debug/fav fmt --check self/compiler.fav` が pass する
- `./target/debug/fav fmt --check self/checker.fav` が pass する

---

## Files to Modify

| ファイル | 変更内容 |
|---|---|
| `fav/Cargo.toml` | `version = "106.0.0"` → `version = "107.0.0"` |
| `MILESTONE.md` | v107.0.0 エントリ追加（Language Power 2.0 宣言文） |
| `CHANGELOG.md` | v107.0.0 エントリ追加 |
| `fav/src/driver.rs` | `mod v107000_tests` 追加（4 tests）/ `cargo_toml_version_is_106_0_0` → `cargo_toml_version_is_107_0_0` に更新 |
| `versions/current.md` | 最終更新・最新安定版・進行中バージョンを v107.0.0 に更新 |
| `versions/roadmap/roadmap-v105.1-v110.0.md` | v107.0.0 行を「完了」に更新・テスト数を 4,434 に修正 |
