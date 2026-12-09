# v107.0.0 Plan — Language Power 2.0 宣言 ★クリーンアップ

Date: 2026-09-13
Status: 計画中

---

## 実装ステップ

### Step 1: 事前確認

- `fav/Cargo.toml` の version が `106.0.0` であることを確認する
- `cargo test -- --test-threads=1` で現在のベース数が 4,430 であることを確認する
- `versions/current.md` が v106.9.0 を指していることを確認する
- `fav/tmp/hello.fav` が存在することを確認する
- `runes/sap-odata/pipeline.fav` に `pipeline_fold` / `pipeline_window` が存在することを確認する

### Step 2: `fav/Cargo.toml` バージョン更新

`version = "106.0.0"` → `version = "107.0.0"` に変更する。

### Step 3: `MILESTONE.md` 更新

ファイル先頭（v106.0.0 エントリより前）に v107.0.0 エントリを追加する:

```markdown
## v107.0.0（2026-09-13）— Language Power 2.0 宣言

> 「Favnir の言語表現力が、SAP データ処理の現場要求に応えるレベルになった。
>  型安全なフィルター・宣言的スキーマ進化・エンティティバリデーター——
>  SAP コードを書く際の「これはどう書くのか？」という問いに、
>  Favnir は型安全かつ宣言的な答えを持つようになった。
>  Language Power 2.0 宣言。」

- 実装 Rune: filter / migrate / validator / pipeline / par_timeout / derive / const_def（スタブ実装、後続バージョンで本実装予定）
- tests: 4,434

---
```

### Step 4: `CHANGELOG.md` 更新

先頭に v107.0.0 エントリを追加する（`driver.rs` テスト追加より前に実施）:

```markdown
## [v107.0.0] — 2026-09-13 — Language Power 2.0 宣言 ★クリーンアップ

### Changed
- `fav/Cargo.toml`: version `106.0.0` → `107.0.0`

### Added
- `MILESTONE.md`: v107.0.0 エントリ追加（Language Power 2.0 宣言）
- `fav/src/driver.rs`: `mod v107000_tests`（4 tests）追加（total: 4,434 tests）
```

### Step 5: `fav/src/driver.rs` 更新

#### 5a: `cargo_toml_version_is_106_0_0` → `cargo_toml_version_is_107_0_0` に更新

既存テスト関数名および内部の `"106.0.0"` アサーション文字列を `"107.0.0"` に変更する。

#### 5b: `mod v107000_tests` を `mod v106900_tests` の直前に挿入する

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
    fn migrate_plane_file_exists() {
        let src = include_str!("../../runes/sap-odata/migrate.fav");
        assert!(src.contains("migrate_plan"), "runes/sap-odata/migrate.fav must contain migrate_plan");
    }
}
```

### Step 6: `cargo clean` + テスト実行

- `cargo clean` を実施する（`target/` ディレクトリを削除してクリーンビルド）
- `fav/tmp/hello.fav` が消えた場合は復元する（内容: `fn add(a: Int, b: Int) -> Int { a + b }` + `fn main() -> Bool { add(1, 2) == 3 }`）
- `cargo test v107000` で 4/4 PASS を確認する
- `cargo test -- --test-threads=1` で 4,434 passed, 0 failures を確認する

### Step 7: ドキュメント更新

- `versions/current.md` の「最終更新」「最新安定版」「進行中バージョン」を v107.0.0 に更新する
- `roadmap-v105.1-v110.0.md` の v107.0.0 行を「完了」に更新する
- ロードマップの v107.0.0 テスト数を `4430+4=4,434`（v106.6.0 スキップ反映）に更新する

### Step 8: CI チェック

- `cargo clippy --locked -- -D warnings` が pass することを確認する
- `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する
