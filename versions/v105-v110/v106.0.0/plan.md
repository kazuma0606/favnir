# v106.0.0 Plan — SAP Advanced Integration 1.0 宣言

---

## 実装ステップ

### Step 1: 事前確認

この確認は v105.9.0 が完了済みであることを前提とする。

- `fav/Cargo.toml` の version が `105.0.0` であることを確認する
- `fav/src/driver.rs` に `mod v105900_tests` が存在することを確認する
- `cargo test -- --test-threads=1` で 4,410 tests pass（0 failures）を確認する
- Sprint 1 の全 Rune ファイルが存在することを確認する
  - `runes/sap-odata/batch.fav` / `deep_insert.fav` / `session.fav` / `retry.fav` / `metrics.fav`
- `driver.rs` 内の全 `cargo_toml_version_is_XXX` アサーションメッセージが `"Cargo.toml must be 105.0.0"` に統一されていることを確認する（旧番号残存がないこと）

### Step 2: `fav/Cargo.toml` のバージョン更新

```toml
version = "106.0.0"
```

### Step 3: MILESTONE.md 更新

`MILESTONE.md` の先頭に v106.0.0 エントリを追加する。

```markdown
## v106.0.0 — SAP Advanced Integration 1.0 宣言（2026-09-13）

Favnir で本番 SAP 環境に必要な高度な統合パターンがすべて書けるようになった。
$batch・Deep Insert・Change Set による効率的な API 操作、
マルチシステム・マルチテナント対応による柔軟な環境管理、
セッション管理・エラーリカバリ・メトリクス収集による信頼性の基盤——
これらを Favnir の宣言的パイプラインで簡潔に表現できる。

- 実装 Rune: batch / deep_insert / session / retry / metrics（各スタブ、v108.0 で本実装予定）
- tests: 4,414
```

### Step 4: CHANGELOG 更新

`CHANGELOG.md` の先頭に v106.0.0 エントリを追加する。

```markdown
## [v106.0.0] — 2026-09-13 — SAP Advanced Integration 1.0 宣言

### Added
- `fav/src/driver.rs`: `mod v106000_tests`（4 tests: `cargo_toml_version_is_106_0_0` / `changelog_has_v106_0_0` / `milestone_has_sap_advanced_integration` / `sap_batch_rune_exists`）追加（total: 4,414 tests）
- `MILESTONE.md`: v106.0.0 SAP Advanced Integration 1.0 宣言エントリ追加

### Changed
- `fav/Cargo.toml`: version `105.0.0` → `106.0.0`
- `fav/src/driver.rs`: 全 `cargo_toml_version_is_XXX` テストの期待値を `106.0.0` に更新
```

### Step 5: `driver.rs` に `mod v106000_tests` 追加 + 既存テスト更新

**5-1: `mod v106000_tests` を `mod v105900_tests` の直前に挿入する**

```rust
#[cfg(test)]
mod v106000_tests {
    #[test]
    fn cargo_toml_version_is_106_0_0() {
        let src = include_str!("../Cargo.toml");
        assert!(
            src.contains("version = \"106.0.0\""),
            "Cargo.toml must be 106.0.0"
        );
    }

    #[test]
    fn changelog_has_v106_0_0() {
        let src = include_str!("../../CHANGELOG.md");
        assert!(
            src.contains("v106.0.0"),
            "CHANGELOG.md must have v106.0.0 entry"
        );
    }

    #[test]
    fn milestone_has_sap_advanced_integration() {
        let src = include_str!("../../MILESTONE.md");
        assert!(
            src.contains("SAP Advanced Integration"),
            "MILESTONE.md must have SAP Advanced Integration declaration"
        );
    }

    #[test]
    fn sap_batch_rune_exists() {
        let src = include_str!("../../runes/sap-odata/batch.fav");
        assert!(
            src.contains("public fn batch_execute"),
            "batch.fav must have public fn batch_execute"
        );
        assert!(
            src.contains("public fn batch_change_set"),
            "batch.fav must have public fn batch_change_set"
        );
    }
}
```

**5-2: 既存の `cargo_toml_version_is_XXX` テスト全件の期待値を更新する**

`driver.rs` 内に存在する `"Cargo.toml must be 105.0.0"` という文字列を
`"Cargo.toml must be 106.0.0"` に `replace_all: true` で一括変換する。

### Step 6: ロードマップ・current.md 更新

- `roadmap-v105.1-v106.0.md` の Status を `進行中（v105.9.0 コードフリーズ）` → `完了` に更新
- `roadmap-v105.1-v110.0.md` の v106.0.0 行の状態を「完了」に更新
- `versions/current.md` の最新安定版・進行中バージョンを v106.0.0 に更新

### Step 7: `cargo clean` + テスト実行

```bash
cargo clean
cargo test -- --test-threads=1   # 4414 passed, 0 failures 確認（クリーンビルド）
cargo test -- --test-threads=8   # 並列テスト対応確認
```

### Step 8: CI チェック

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
Step 2（Cargo.toml バージョン更新）
  ↓
Step 3（MILESTONE.md 更新）
  ↓
Step 4（CHANGELOG 更新）  ← v106.0.0 エントリが先に必要
  ↓
Step 5（driver.rs: v106000_tests 追加 + 既存テスト更新）
  ↓
Step 6（ロードマップ・current.md 更新）
  ↓
Step 7（cargo clean + テスト実行）
  ↓
Step 8（CI チェック）
```
