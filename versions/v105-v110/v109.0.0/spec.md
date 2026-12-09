# v109.0.0 Spec — Developer Experience 3.0 宣言 ★クリーンアップ

Date: 2026-09-15
Status: DRAFT

---

## Background

v108.1.0〜v108.9.0 のスプリント成果（LSP v3 強化・`fav doctor` v2・`fav repl` SAP モード・
Playground 更新・ミニスモーク）を統合し、Developer Experience 3.0 を宣言するバージョン。

宣言文:
> 「Favnir の開発体験が第 3 世代になった。
>  LSP Inlay Hints・Semantic Tokens・Rename Symbol で IDE 統合が洗練され、
>  `fav doctor` v2 が 15 項目を包括チェックし、
>  `fav repl --sap` で SAP コンテキストをインタラクティブに探索できる。
>  そして——`fav run` が実際に SAP mock に接続して動いた。
>  静的テストから動的確認へ。最初の一歩を踏んだ。
>  Developer Experience 3.0 宣言。」

---

## Goals

1. `fav/Cargo.toml` の version を `108.0.0` → `109.0.0` に変更する。
2. `MILESTONE.md` に v109.0.0 Developer Experience 3.0 宣言エントリを追加する。
3. `CHANGELOG.md` に v109.0.0 エントリを追加する。
4. `fav/src/driver.rs` に `mod v109000_tests` を追加する（4 テスト）。
5. 既存の `cargo_toml_version_is_XXX` テスト（全件）を `"108.0.0"` → `"109.0.0"` に一括更新する。
6. `cargo clean` を実施してクリーンビルドで 4,478 tests を確認する。

---

## テスト（`mod v109000_tests` — 4 件）

```rust
#[cfg(test)]
mod v109000_tests {
    #[test]
    fn cargo_toml_version_is_109_0_0() {
        let src = include_str!("../Cargo.toml");
        assert!(src.contains("version = \"109.0.0\""), "Cargo.toml must be 109.0.0");
    }
    #[test]
    fn changelog_has_v109_0_0() {
        let src = include_str!("../../CHANGELOG.md");
        assert!(src.contains("[v109.0.0]"), "CHANGELOG.md must have v109.0.0 entry");
    }
    #[test]
    fn milestone_has_developer_experience_3() {
        let src = include_str!("../../MILESTONE.md");
        assert!(
            src.contains("Developer Experience 3.0"),
            "MILESTONE.md must contain Developer Experience 3.0"
        );
    }
    #[test]
    fn mini_smoke_script_exists() {
        assert!(
            std::path::Path::new("../infra/e2e-demo/sap-odata/scripts/run-mini-smoke.sh").exists(),
            "run-mini-smoke.sh should exist"
        );
    }
}
```

---

## Success Criteria

- `fav/Cargo.toml` の version が `109.0.0` である
- `MILESTONE.md` に `Developer Experience 3.0` の記述が存在する
- `CHANGELOG.md` に `[v109.0.0]` エントリが存在する
- `cargo test v109000 --bin fav` が 4/4 PASS
- `cargo test -- --test-threads=1` で 4,478 passed, 0 failures（`cargo clean` 後のクリーンビルド）
- `site/content/docs/playground/sap-samples.mdx` が存在する
- `versions/current.md` が v109.0.0 を指していること
- `versions/roadmap/roadmap-v108.1-v109.0.md` の Status が「完了」
- `versions/roadmap/roadmap-v105.1-v110.0.md` の v109.0.0 行が「完了」
- `cargo clippy --locked -- -D warnings` が pass する
- `./target/debug/fav fmt --check self/compiler.fav` が pass する
- `./target/debug/fav fmt --check self/checker.fav` が pass する

---

## Files to Modify

| ファイル | 変更内容 |
|---|---|
| `fav/Cargo.toml` | version `108.0.0` → `109.0.0` |
| `fav/src/driver.rs` | `mod v109000_tests` 追加（4 テスト） + `cargo_toml_version_is_XXX` 全件を `"109.0.0"` に更新 |
| `MILESTONE.md` | v109.0.0 Developer Experience 3.0 宣言エントリを先頭に追加 |
| `CHANGELOG.md` | v109.0.0 エントリを先頭に追加 |
| `versions/current.md` | 最新安定版・進行中バージョン・次に切る版・インストールコマンド更新 |
| `versions/roadmap/roadmap-v108.1-v109.0.md` | Status を「完了」に更新 |
| `versions/roadmap/roadmap-v105.1-v110.0.md` | v109.0.0 行を「完了」に更新 |
