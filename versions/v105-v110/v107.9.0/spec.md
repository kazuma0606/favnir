# v107.9.0 Spec — コードフリーズ・最終確認

Date: 2026-09-14
Status: 未着手

---

## Background

v107.1.0〜v107.8.0 で Platform Hardening 1.0 スプリントの全フィーチャー（RetryPolicy・CircuitBreaker・タイムアウト管理・接続プーリング・レート制限・分散トレーシング・ヘルスチェック・ベンチマーク強化）を実装した。

v107.9.0 はコードフリーズバージョンであり、v108.0.0 宣言に向けて以下を確認・整備する:

- テスト数が 4,452 に達していること（v107.1〜v107.8 の +2×8=+16 が積み上がっていること）
- `RetryPolicy` が `ast.rs` に存在すること
- 新規 Rune ファイル群が存在すること
- 全 mod vXXXXXX_tests に `#[cfg(test)]` が付与されていること
- CI チェック（clippy / fmt）がすべて PASS すること

新規機能の実装はない。driver.rs に `mod v107900_tests`（2 テスト）を追加し、確認ログをテストとして記録する。

---

## Goals

- `mod v107900_tests` を driver.rs に追加する（2 tests）
- スプリント全体の整合性を確認テストで保証する
- CHANGELOG.md に v107.9.0 エントリを追加する
- roadmap-v107.1-v108.0.md の v107.9.0 行を「完了」に更新する

---

## テスト設計

```rust
#[cfg(test)]
mod v107900_tests {
    #[test]
    fn sprint_hardening_all_runes_exist() {
        // v107.1〜v107.8 の全 Rune ファイルが存在することを確認
        let runes = [
            "../../runes/sap-odata/retry_policy.fav",
            "../../runes/sap-odata/circuit_breaker.fav",
            "../../runes/sap-odata/timeout_mgr.fav",
            "../../runes/sap-odata/pool.fav",
            "../../runes/sap-odata/rate_limiter.fav",
            "../../runes/sap-odata/tracing.fav",
            "../../runes/sap-odata/health_check.fav",
            "../../runes/sap-odata/bench_sap.fav",
        ];
        for path in &runes {
            assert!(
                std::path::Path::new(path).exists(),
                "{} should exist",
                path
            );
        }
    }

    #[test]
    fn sprint_hardening_retry_policy_in_ast() {
        let src = std::fs::read_to_string("src/ast.rs")
            .expect("ast.rs should exist");
        assert!(
            src.contains("RetryPolicy"),
            "ast.rs should contain RetryPolicy"
        );
    }
}
```

---

## Success Criteria

- `cargo test v107900` が 2/2 PASS
- `cargo test -- --test-threads=1` で 4,452 passed, 0 failures
- `CHANGELOG.md` に `[v107.9.0]` エントリが存在する
- `roadmap-v107.1-v108.0.md` の v107.9.0 行が「完了」
- `roadmap-v105.1-v110.0.md` の v107.9.0 行が「完了」
- `versions/current.md` が v107.9.0（最新安定版）、進行中 = v108.0.0 を指していること

---

## Error Codes

新規エラーコードなし。

---

## Files to Modify

- `fav/src/driver.rs` — `mod v107900_tests` 追加（`#[cfg(test)]` アノテーション付き）
- `CHANGELOG.md` — v107.9.0 エントリ追加
- `versions/current.md` — 最新安定版・進行中バージョン更新
- `versions/roadmap/roadmap-v107.1-v108.0.md` — v107.9.0 行を「完了」に更新
- `versions/roadmap/roadmap-v105.1-v110.0.md` — v107.9.0 行を「完了」に更新
