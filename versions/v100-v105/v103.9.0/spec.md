# Spec: v103.9.0 — 安定化・コードフリーズ

## Background

v103.1.0〜v103.8.0 で SAP Data Products スプリントの全機能を実装した：
- `data_product` キーワード（v103.1.0）
- `fav catalog list` / `fav catalog diff` / `fav catalog export`（v103.2.0, v103.5.0, v103.6.0）
- `fav mesh validate` / `fav mesh check-sla`（v103.3.0, v103.4.0）
- E2E デモ（v103.7.0）
- サイトドキュメント（v103.8.0）

v103.9.0 は v104.0.0 宣言に向けた安定化・コードフリーズバージョン。
新機能の追加はなく、バージョン管理と CI 確認のみを行う。

## Goals

1. `fav/Cargo.toml` のバージョンを `103.8.0` → `103.9.0` に更新する
2. `CHANGELOG.md` に v103.9.0 エントリを追加する
3. `fav/src/driver.rs` に `mod v103900_tests` を追加する（2 tests）
   - `cargo_toml_version_is_103_9_0`
   - `changelog_has_v103_9_0`
4. 全 CI チェックが pass することを確認する
5. `versions/current.md` の「進行中バージョン」を `v104.0.0` に更新する

## 新機能

なし。安定化バージョン。

## Success Criteria

- `cargo test` で 4,366 tests（+2）, 0 failures
- `mod v103900_tests` に 2 テスト存在する（`cargo_toml_version_is_103_9_0` / `changelog_has_v103_9_0`）
- `cargo clippy --locked -- -D warnings` pass
- `./target/debug/fav fmt --check self/compiler.fav` pass
- `./target/debug/fav fmt --check self/checker.fav` pass

## Files to Modify

- `fav/Cargo.toml` — version: 103.8.0 → 103.9.0
- `CHANGELOG.md` — v103.9.0 エントリ追加
- `fav/src/driver.rs` — `mod v103900_tests` 追加（2 tests）+ replace_all 103.8.0 → 103.9.0
- `versions/current.md` — v103.9.0 に更新、進行中を v104.0.0 に
- `versions/roadmap/roadmap-v103.1-v104.0.md` — v103.9.0 を「完了 ✅」に更新
- `versions/roadmap/roadmap-v100.1-v105.0.md` — 同上
