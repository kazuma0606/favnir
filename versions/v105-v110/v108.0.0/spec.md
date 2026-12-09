# v108.0.0 Spec — Platform Hardening 1.0 宣言

Date: 2026-09-14
Status: 未着手

---

## Background

v107.1.0〜v107.9.0 で Platform Hardening 1.0 スプリント（リトライポリシー・サーキットブレーカー・タイムアウト管理・接続プーリング・レート制限・分散トレーシング・ヘルスチェック・ベンチマーク強化・コードフリーズ確認）が完了した。

v108.0.0 は宣言バージョン（★クリーンアップ）であり、以下を実施する:

1. `fav/Cargo.toml` のバージョンを `107.0.0` → `108.0.0` に更新する
2. `MILESTONE.md` に Platform Hardening 1.0 宣言エントリを追加する
3. `CHANGELOG.md` に v108.0.0 エントリを追加する
4. `fav/src/driver.rs` に `mod v108000_tests`（4 テスト）を追加する
5. 既存の `cargo_toml_version_is_XXX` テスト（全件）を `"108.0.0"` に一括更新する
6. `cargo clean` を実施してクリーンビルドを確認する
7. 各種ドキュメントを更新する

### 宣言文

> 「Favnir SAP アプリが、本番環境の障害に耐えられるようになった。
>  リトライポリシー・サーキットブレーカー・タイムアウト管理・
>  接続プーリング・レート制限・分散トレーシング——
>  これらが Favnir の宣言的構文で記述でき、
>  自動的に本番グレードの信頼性が得られる。
>  Platform Hardening 1.0 宣言。」

---

## Goals

- `fav/Cargo.toml` version = `108.0.0` に更新する
- `MILESTONE.md` に `Platform Hardening 1.0 宣言` エントリを追加する
- `mod v108000_tests`（4 tests）を driver.rs に追加する
- 既存の `cargo_toml_version_is_XXX` テスト全件を `"108.0.0"` に更新する
- `cargo clean` 後のクリーンビルドで 4,456 tests PASS を確認する

---

## テスト設計

```rust
#[cfg(test)]
mod v108000_tests {
    #[test]
    fn cargo_toml_version_is_108_0_0() {
        let src = include_str!("../Cargo.toml");
        assert!(src.contains("version = \"108.0.0\""), "Cargo.toml must be 108.0.0");
    }

    #[test]
    fn changelog_has_v108_0_0() {
        let src = include_str!("../../CHANGELOG.md");
        assert!(src.contains("[v108.0.0]"), "CHANGELOG.md must have v108.0.0 entry");
    }

    #[test]
    fn milestone_has_platform_hardening() {
        let src = include_str!("../../MILESTONE.md");
        assert!(
            src.contains("Platform Hardening 1.0"),
            "MILESTONE.md must contain Platform Hardening 1.0"
        );
    }

    #[test]
    fn retry_policy_in_ast() {
        let src = include_str!("ast.rs");
        assert!(src.contains("RetryPolicy"), "ast.rs must contain RetryPolicy");
    }
}
```

**注**: `retry_policy_in_ast` は `sprint_hardening_retry_policy_in_ast`（v107900_tests）と同じ内容だが、宣言バージョンの完了条件として独立して持つ。

---

## Success Criteria

- `fav/Cargo.toml` の version が `108.0.0` である
- `CHANGELOG.md` に `[v108.0.0]` エントリが存在する
- `MILESTONE.md` に `Platform Hardening 1.0 宣言` が存在する
- `fav/src/ast.rs` に `RetryPolicy` が存在する
- `runes/sap-odata/circuit_breaker.fav` が存在する
- `runes/sap-odata/pool.fav` が存在する
- `runes/sap-odata/rate_limiter.fav` が存在する
- `cargo clean` 後に `cargo test -- --test-threads=1` で 4,456 passed, 0 failures
- `cargo clippy --locked -- -D warnings` が pass する
- `./target/debug/fav fmt --check self/compiler.fav` が pass する
- `./target/debug/fav fmt --check self/checker.fav` が pass する
- `versions/current.md` が v108.0.0 を指している
- `roadmap-v107.1-v108.0.md` の Status が「完了」
- `roadmap-v105.1-v110.0.md` の v108.0.0 行が「完了」

---

## Error Codes

新規エラーコードなし。

---

## Files to Modify

> **注**: v108.0.0 は宣言バージョン（★クリーンアップ）であり、`site/` MDX の更新は不要。ロードマップの作業内容にも含まれていない。

- `fav/Cargo.toml` — version を `108.0.0` に更新
- `MILESTONE.md` — v108.0.0 / Platform Hardening 1.0 宣言エントリ追加
- `CHANGELOG.md` — v108.0.0 エントリ追加（T3 より前に実施）
- `fav/src/driver.rs` — `mod v108000_tests` 追加（4 tests）+ `cargo_toml_version_is_XXX` 全件を `"108.0.0"` に更新
- `versions/current.md` — 最新安定版 = v108.0.0 に更新
- `versions/roadmap/roadmap-v107.1-v108.0.md` — Status を「完了」に更新
- `versions/roadmap/roadmap-v105.1-v110.0.md` — v108.0.0 行を「完了」に更新
