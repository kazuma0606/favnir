# v106.0.0 Spec — SAP Advanced Integration 1.0 宣言

Date: 2026-09-13
Status: 計画中

---

## Background

v105.1.0〜v105.9.0 で SAP Advanced Integration Sprint 1 の全成果物を実装・確認した。
本バージョンでは `fav/Cargo.toml` のバージョンを `105.0.0` → `106.0.0` に昇格させ、
SAP Advanced Integration 1.0 を正式宣言する。

### 宣言文

> 「Favnir で本番 SAP 環境に必要な高度な統合パターンがすべて書けるようになった。
>  $batch・Deep Insert・Change Set による効率的な API 操作、
>  マルチシステム・マルチテナント対応による柔軟な環境管理、
>  セッション管理・エラーリカバリ・メトリクス収集による信頼性の基盤——
>  これらを Favnir の宣言的パイプラインで簡潔に表現できる。
>  SAP Advanced Integration 1.0 宣言。」

---

## Goals

- `fav/Cargo.toml` の version を `105.0.0` → `106.0.0` に変更する
- `MILESTONE.md` に v106.0.0 エントリを追加する
- `CHANGELOG.md` に v106.0.0 エントリを追加する
- `fav/src/driver.rs` に `mod v106000_tests` を追加する（4 テスト）
- 既存の `cargo_toml_version_is_XXX` テスト（全件）の期待値を `"106.0.0"` に更新する
- `cargo clean` を実施する（target/ 削除・クリーンビルド確認）
- ロードマップ・`versions/current.md` を v106.0.0 完了状態に更新する

---

## Tests — `mod v106000_tests`（4 テスト）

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

---

## Files to Modify

| ファイル | 変更種別 | 内容 |
|---|---|---|
| `fav/Cargo.toml` | 更新 | version `105.0.0` → `106.0.0` |
| `MILESTONE.md` | 更新 | v106.0.0 エントリ追加 |
| `CHANGELOG.md` | 更新 | v106.0.0 エントリ追加 |
| `fav/src/driver.rs` | 更新 | `mod v106000_tests` 追加（4 テスト）+ `cargo_toml_version_is_XXX` 期待値更新 |
| `versions/current.md` | 更新 | 進行中・最新安定版を v106.0.0 に更新 |
| `versions/roadmap/roadmap-v105.1-v106.0.md` | 更新 | Status を「完了」に更新 |
| `versions/roadmap/roadmap-v105.1-v110.0.md` | 更新 | v106.0.0 行を「完了」に更新 |

---

## Success Criteria

- `cargo test -- --test-threads=1` で 4,414 passed, 0 failures（cargo clean 後のクリーンビルド）
- `fav/Cargo.toml` の version が `106.0.0` である
- `CHANGELOG.md` に v106.0.0 エントリが存在する
- `MILESTONE.md` に `SAP Advanced Integration` が存在する
- `roadmap-v105.1-v106.0.md` の Status が「完了」
- `roadmap-v105.1-v110.0.md` の v106.0.0 行が「完了」
- `versions/current.md` が v106.0.0 を指している
- `cargo clippy --locked -- -D warnings` が pass する
- `./target/debug/fav fmt --check self/compiler.fav` が pass する
- `./target/debug/fav fmt --check self/checker.fav` が pass する

---

## Error Codes

新規エラーコードなし。
