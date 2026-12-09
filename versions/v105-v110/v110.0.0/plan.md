# v110.0.0 Plan — SAP Platform 2.0 宣言

---

## 実装順序

> tasks.md との対応: Step 1 = T1、Step 2 = T2、Step 3 = T3、Step 4 = T4、Step 5 = T5、Step 6 = T6、Step 7 = T7、Step 8 = T8
> （T0: 事前確認 は tasks.md 固有タスクのため plan.md の Step には含まない）

### Step 1: `CHANGELOG.md` 更新（T4 テスト前に実施）

`CHANGELOG.md` 先頭に v110.0.0 エントリを追加する。
`changelog_has_v110_0_0` テストが先に通る必要があるため、Cargo.toml 更新より先に実施する。

追加内容:
```markdown
## [v110.0.0] — 2026-09-16 — SAP Platform 2.0 宣言

### Declaration
- SAP Platform Expansion Era（v105.0.0〜v110.0.0）完成宣言
- `fav/Cargo.toml` version: `109.0.0` → `110.0.0`

### Added
- `MILESTONE.md` に v110.0.0「SAP Platform 2.0 宣言」エントリを追加
- `mod v110000_tests` を `driver.rs` に追加（4 tests: cargo_toml_version_is_110_0_0 / changelog_has_v110_0_0 / milestone_has_sap_platform_2 / e2e_workflow_exists）

Total: 4,500 tests
```

### Step 2: `MILESTONE.md` 更新

既存の最新エントリの前に v110.0.0 エントリを追加する。
`milestone_has_sap_platform_2` テストが先に通る必要があるため、driver.rs 更新より先に実施する。

### Step 3: `fav/Cargo.toml` 更新

`version = "109.0.0"` → `version = "110.0.0"` に変更する。

### Step 4: `fav/src/driver.rs` 更新

2 つの変更をセットで実施する:

**4-A: `cargo_toml_version_is_XXX` 一括更新**

`replace_all: true` で以下を一括置換する:
- `"version = \"109.0.0\""` → `"version = \"110.0.0\""`
- `"Cargo.toml must be 109.0.0"` → `"Cargo.toml must be 110.0.0"`

**4-B: `mod v110000_tests` 挿入**

`mod v109900_tests` の直前に挿入する。挿入後の順序:

```
[新規] #[cfg(test)] mod v110000_tests   ← ここに追加
[既存] #[cfg(test)] mod v109900_tests
[既存] #[cfg(test)] mod v109800_tests
```

4 テスト:
1. `cargo_toml_version_is_110_0_0` — `include_str!("../Cargo.toml")` で `"110.0.0"` を確認
2. `changelog_has_v110_0_0` — `include_str!("../../CHANGELOG.md")` で `"[v110.0.0]"` を確認
3. `milestone_has_sap_platform_2` — `include_str!("../../MILESTONE.md")` で `"SAP Platform 2.0"` を確認
4. `e2e_workflow_exists` — `Path::new("../.github/workflows/e2e.yml").exists()` を確認

### Step 5: テスト実行

```bash
cargo test v110000 --bin fav          # 4/4 PASS を確認
cargo test --bin fav -- --test-threads=1  # 4,500 passed, 0 failures を確認
```

### Step 6: `cargo clean` + 再ビルド + クリーンテスト

```bash
cargo clean                           # target/ 削除
# fav/tmp/hello.fav が残っていることを確認
cargo build                           # ./target/debug/fav を再生成
cargo test --bin fav -- --test-threads=1  # クリーンビルド後 4,500 passed を再確認
```

**注意**: `cargo clean` 後も `fav/tmp/hello.fav` が存在することを確認する。
消えていた場合は以下の内容で復元する:
```
fn add(a: Int, b: Int) -> Int { a + b }
fn main() -> Bool { add(1, 2) == 3 }
```

### Step 7: ドキュメント更新

- `versions/current.md` を v110.0.0 に更新し、次バージョン欄を v111.0.0 に設定する
- `versions/roadmap/roadmap-v109.1-v110.0.md` の `4,502` を `4,500` に修正し、Status を「完了」に更新する
- `versions/roadmap/roadmap-v105.1-v110.0.md` の v110.0.0 行を「完了」に更新し、`4,502` を `4,500` に修正し、Status を「完了」に更新する

### Step 8: CI チェック

```bash
cargo clippy --locked -- -D warnings
./target/debug/fav fmt --check self/compiler.fav
./target/debug/fav fmt --check self/checker.fav
```
