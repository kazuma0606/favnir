# v108.9.0 Spec — コードフリーズ・最終確認

Date: 2026-09-15
Status: DRAFT

---

## Background

v108.1.0〜v108.8.0 のスプリント成果を確認し、v109.0.0 宣言に備えるコードフリーズバージョン。
新機能追加はせず、以下の確認と `code_freeze_checkpoint` スタブ関数の追加のみを実施する。

v108.9.0 では以下の 2 点を実施する:
1. `code_freeze_checkpoint` スタブ関数を `fav/src/driver.rs` に追加する
2. `mod v108900_tests` を `driver.rs` に追加し、2 テストで成果物の存在を確認する

---

## Goals

1. `code_freeze_checkpoint() -> &'static str` スタブ関数を `fav/src/driver.rs` に追加する。
   - スプリント最終確認フェーズを示す文字列 `"v108-sprint-complete"` を返す。
2. `mod v108900_tests` を `driver.rs` に追加し、2 テストで動作確認する。
3. ロードマップの確認項目（run-mini-smoke.sh・sap-samples.mdx の存在確認）をテストで網羅する。

---

## API / 関数シグネチャ

```rust
/// v108.9.0: コードフリーズ・最終確認 — スプリント完了チェックポイントを返す（スタブ）
/// NOTE: v108.9.0 はスタブ実装。v109.0.0 宣言準備のためのコードフリーズバージョン。
pub fn code_freeze_checkpoint() -> &'static str {
    "v108-sprint-complete"
}
```

---

## テスト

```rust
#[cfg(test)]
mod v108900_tests {
    #[test]
    fn code_freeze_sprint_complete() {
        let checkpoint = super::code_freeze_checkpoint();
        assert_eq!(checkpoint, "v108-sprint-complete", "checkpoint should indicate sprint complete");
    }
    #[test]
    fn sprint_artifacts_exist() {
        assert!(
            std::path::Path::new("../infra/e2e-demo/sap-odata/scripts/run-mini-smoke.sh").exists(),
            "run-mini-smoke.sh should exist as sprint artifact"
        );
        assert!(
            std::path::Path::new("../site/content/docs/playground/sap-samples.mdx").exists(),
            "sap-samples.mdx should exist as sprint artifact"
        );
    }
}
```

---

## Success Criteria

- `code_freeze_checkpoint` が `fav/src/driver.rs` に存在する
- `cargo test v108900 --bin fav` が 2/2 PASS
- `cargo test -j8 -- --test-threads=1` で 4,474 passed, 0 failures
- `CHANGELOG.md` に `[v108.9.0]` エントリが存在する
- `versions/current.md` が v108.9.0 を指している
- `versions/roadmap/roadmap-v108.1-v109.0.md` の v108.9.0 行が「完了」
- `versions/roadmap/roadmap-v105.1-v110.0.md` の v108.9.0 行が「完了」
- `cargo clippy --locked -- -D warnings` が pass する
- `./target/debug/fav fmt --check self/compiler.fav` が pass する
- `./target/debug/fav fmt --check self/checker.fav` が pass する

---

## Files to Modify

| ファイル | 変更内容 |
|---|---|
| `fav/src/driver.rs` | `code_freeze_checkpoint` 関数追加 + `mod v108900_tests` 追加 |
| `CHANGELOG.md` | v108.9.0 エントリ追加 |
| `versions/current.md` | 最新安定版・進行中バージョン・次に切る版・インストールコマンド更新 |
| `versions/roadmap/roadmap-v108.1-v109.0.md` | v108.9.0 行を「完了」に更新 |
| `versions/roadmap/roadmap-v105.1-v110.0.md` | v108.9.0 行を「完了」に更新 |
