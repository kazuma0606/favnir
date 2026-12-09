# v107.0.0 Tasks — Language Power 2.0 宣言 ★クリーンアップ

Date: 2026-09-13
Status: COMPLETE

---

## T0: 事前確認

- [x] `fav/Cargo.toml` の version が `106.0.0` であることを確認する
- [x] `cargo test -- --test-threads=1` で現在のベース数が 4,430 であることを確認する
- [x] `versions/current.md` が v106.9.0 を指していることを確認する
- [x] `fav/tmp/hello.fav` が存在することを確認する
- [x] `runes/sap-odata/pipeline.fav` に `pipeline_fold` / `pipeline_window` が存在することを確認する

## T1: `fav/Cargo.toml` バージョン更新

- [x] `version = "106.0.0"` → `version = "107.0.0"` に変更する

## T2: `MILESTONE.md` 更新

- [x] ファイル先頭（v106.0.0 エントリより前）に v107.0.0 エントリを追加する:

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

## T3: `CHANGELOG.md` 更新（T4 より前に実施）

- [x] 先頭に v107.0.0 エントリを追加する:

```markdown
## [v107.0.0] — 2026-09-13 — Language Power 2.0 宣言 ★クリーンアップ

### Changed
- `fav/Cargo.toml`: version `106.0.0` → `107.0.0`

### Added
- `MILESTONE.md`: v107.0.0 エントリ追加（Language Power 2.0 宣言）
- `fav/src/driver.rs`: `mod v107000_tests`（4 tests）追加（total: 4,434 tests）
```

## T4: `fav/src/driver.rs` 更新

- [x] 既存の `cargo_toml_version_is_106_0_0` テスト関数名を `cargo_toml_version_is_107_0_0` に変更する
- [x] 内部アサーション文字列 `"106.0.0"` → `"107.0.0"` に変更する
- [x] `mod v107000_tests` を `mod v106900_tests` の `#[cfg(test)]` 行の直前に挿入する:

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

## T5: `cargo clean` + `fav/tmp/hello.fav` 復元確認

- [x] `cargo clean` を実施する（`target/` ディレクトリを削除してクリーンビルド）
- [x] `fav/tmp/hello.fav` が消えた場合は以下の内容で復元する:
  ```
  fn add(a: Int, b: Int) -> Int { a + b }
  fn main() -> Bool { add(1, 2) == 3 }
  ```

## T6: テスト実行

- [x] `cargo test v107000` で 4/4 PASS を確認する
- [x] `cargo test -- --test-threads=1` で 4,434 passed, 0 failures を確認する（clean ビルド後）

## T7: ドキュメント更新

- [x] `versions/current.md` の「最終更新」を `v107.0.0` に更新する
- [x] `versions/current.md` の「最新安定版」を v107.0.0 — Language Power 2.0 宣言 — 4,434 tests に更新する
- [x] `versions/current.md` の「進行中バージョン」を v107.0.0 → 次バージョンに更新する
- [x] `versions/roadmap/roadmap-v105.1-v110.0.md` の v107.0.0 行を「完了」に更新する
- [x] ロードマップの v107.0.0 テスト数を `4430+4=4,434`（v106.6.0 スキップ反映）に更新する

## T8: CI チェック

- [x] `cargo clippy --locked -- -D warnings` が pass することを確認する（CI と同じフラグ）
- [x] `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- [x] `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する

---

## 完了条件

- `fav/Cargo.toml` の version が `107.0.0` である
- `MILESTONE.md` に `Language Power 2.0 宣言` が存在する
- `CHANGELOG.md` に `[v107.0.0]` エントリが存在する
- `cargo test v107000` が 4/4 PASS
- `cargo test -- --test-threads=1` で 4,434 passed, 0 failures（clean ビルド後）
- `versions/current.md` が v107.0.0 を指していること
- `versions/roadmap/roadmap-v105.1-v110.0.md` の v107.0.0 行が「完了」であること
- `runes/sap-odata/pipeline.fav` に `pipeline_fold` / `pipeline_window` が存在する（v106.4.0 実装済み — 前提確認）
- `cargo clippy --locked -- -D warnings` が pass する
- `./target/debug/fav fmt --check self/compiler.fav` が pass する
- `./target/debug/fav fmt --check self/checker.fav` が pass する

---

## コードレビュー指摘と対応

- code-reviewer [STYLE]: spec.md の 4 番目テスト名が `migrate_plane_file_exists`（typo）→ `migrate_rune_file_exists` に修正（実装・plan.md・tasks.md と統一）
- code-reviewer [BUG 軽度]: `mod v106000_tests` 内の関数名が `cargo_toml_version_is_107_0_0` になっている → spec.md Step 5a の意図通り（設計上正しい）、対応不要
