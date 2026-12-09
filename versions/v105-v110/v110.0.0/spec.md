# v110.0.0 Spec — SAP Platform 2.0 宣言

Date: 2026-09-16
Status: COMPLETE

---

## Background

v109.1.0〜v109.9.0 で SAP OData E2E インフラが完全に整備された:
- Docker Compose sap-mock（v109.1.0）
- E2E スクリプト群（pipeline/serve/csrf/pagination/doctor/showcase/full）（v109.2.0〜v109.9.0）
- GitHub Actions e2e.yml（v109.8.0）
- コードフリーズ・最終確認（v109.9.0）

v110.0.0 は宣言バージョンであり、SAP Platform Expansion Era（v105.0.0〜v110.0.0）の完成を宣言する。
`fav/Cargo.toml` のバージョンを `109.0.0` → `110.0.0` に更新し、
`MILESTONE.md` に「SAP Platform 2.0 宣言」エントリを追加する。

---

## Goals

1. `fav/Cargo.toml` の version を `109.0.0` → `110.0.0` に更新する
2. `MILESTONE.md` に v110.0.0「SAP Platform 2.0 宣言」エントリを追加する
3. `CHANGELOG.md` に v110.0.0 エントリを追加する
4. `fav/src/driver.rs` に `mod v110000_tests`（4 テスト）を追加する
5. 既存の `cargo_toml_version_is_XXX` テスト全件の `"109.0.0"` を `"110.0.0"` に一括更新する
6. `cargo clean` を実施し、クリーンビルドで全テストが通ることを確認する

### ロードマップとのスコープ差異

| 項目 | ロードマップ表 | ロードマップ完了条件 | 採用値 |
|---|---|---|---|
| 完了後テスト数 | `4496+4=4500` | `4,502 passed` | **4,500**（表の算術値を採用） |

ロードマップ完了条件の `4,502` は v109.9.0 以前に記述された誤記と判断し、
ロードマップ表の `4,496 + 4 = 4,500` を正として実装する。

---

## `mod v110000_tests`（4 テスト）

```rust
#[cfg(test)]
mod v110000_tests {
    use std::path::Path;

    #[test]
    fn cargo_toml_version_is_110_0_0() {
        let src = include_str!("../Cargo.toml");
        assert!(src.contains("version = \"110.0.0\""), "Cargo.toml must be 110.0.0");
    }

    #[test]
    fn changelog_has_v110_0_0() {
        let src = include_str!("../../CHANGELOG.md");
        assert!(src.contains("[v110.0.0]"), "CHANGELOG.md must have [v110.0.0]");
    }

    #[test]
    fn milestone_has_sap_platform_2() {
        let src = include_str!("../../MILESTONE.md");
        assert!(src.contains("SAP Platform 2.0"), "MILESTONE.md must have SAP Platform 2.0");
    }

    #[test]
    fn e2e_workflow_exists() {
        assert!(
            Path::new("../.github/workflows/e2e.yml").exists(),
            "e2e.yml が存在しない"
        );
    }
}
```

**注記**: `v109800_tests` にも `e2e_workflow_exists` が存在するが、Rust の module スコープが異なるため名前衝突なし。
`Path::new("../.github/workflows/e2e.yml")` は `cargo test` が `fav/` ディレクトリで実行されるため `<repo-root>/.github/` を指す（実行時パス解決）。

---

## 既存テストの一括更新

`fav/src/driver.rs` 内の `cargo_toml_version_is_XXX` テストは全件、以下を一括置換する:

- `"version = \"109.0.0\""` → `"version = \"110.0.0\""`
- `"Cargo.toml must be 109.0.0"` → `"Cargo.toml must be 110.0.0"`

`replace_all: true` で実施する。

---

## MILESTONE.md 追加エントリ

既存の最新エントリ（v109.0.0 または直近）の**前**に追加する:

```markdown
## v110.0.0 — SAP Platform 2.0 宣言（2026-09-16）

> 「Favnir SAP Platform が、検証済みのプラットフォームになった。
>
>  Docker Compose が SAP mock を起動し、
>  `fav run` が OData エンドポイントに接続し、
>  `fav serve` が REST API を公開し、
>  `fav doctor --sap` が 9/9 チェックをパスし、
>  `run-showcase.sh` が実際に全層を走り抜ける。
>
>  そして GitHub Actions が、PR のたびにそれを証明する。
>
>  設計だけでなく、動作が保証される——
>  これが、SAP Platform 2.0 である。」

- SAP Platform Expansion Era（v105.0.0〜v110.0.0）完成
- tests: 4,500
```

---

## Success Criteria

- `fav/Cargo.toml` の version が `110.0.0` である
- `CHANGELOG.md` に `[v110.0.0]` エントリが存在する
- `MILESTONE.md` に `SAP Platform 2.0` が存在する
- `cargo test v110000 --bin fav` が 4/4 PASS
- `cargo test --bin fav -- --test-threads=1` で 4,500 passed, 0 failures（クリーンビルド後）
- `versions/current.md` が v110.0.0 を指していること
- `versions/roadmap/roadmap-v109.1-v110.0.md` の Status が「完了」
- `versions/roadmap/roadmap-v105.1-v110.0.md` の v110.0.0 行および Status が「完了」
- `cargo clippy --locked -- -D warnings` が pass する
- `./target/debug/fav fmt --check self/compiler.fav` が pass する
- `./target/debug/fav fmt --check self/checker.fav` が pass する

---

## Files to Modify

| ファイル | 変更種別 |
|---|---|
| `fav/Cargo.toml` | 更新（version: 109.0.0 → 110.0.0） |
| `fav/src/driver.rs` | 更新（`mod v110000_tests` 追加 + `cargo_toml_version_is_XXX` 一括更新） |
| `CHANGELOG.md` | 更新（v110.0.0 エントリ追加） |
| `MILESTONE.md` | 更新（v110.0.0 エントリ追加） |
| `versions/current.md` | 更新（v110.0.0 → 最新安定版、次バージョン = v111.0.0） |
| `versions/roadmap/roadmap-v109.1-v110.0.md` | 更新（Status → 完了） |
| `versions/roadmap/roadmap-v105.1-v110.0.md` | 更新（v110.0.0 行 + Status → 完了） |
