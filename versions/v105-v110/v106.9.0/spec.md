# v106.9.0 Spec — コードフリーズ・最終確認

Date: 2026-09-13
Status: 計画中

---

## Background

v106.8.0 で `const_def.fav`（コンパイル時定数スタブ）を追加し、Language Power 2.0 スプリント（v106.1〜v106.8）の実装フェーズが完了した。
v106.9.0 では v107.0.0 宣言に備えて、スプリント全体の成果を検証する 2 件のコードフリーズテストを追加する。

> **注**: v106.6.0（型エイリアス強化）は引き続きスキップ中。ベーステスト数は v106.8.0 完了時点の 4,428。
> **注**: `fav/Cargo.toml` の version は v106.x.0 スプリント全体を通じて `106.0.0` のまま維持する。v107.0.0 宣言時に `107.0.0` に更新する（スプリント中間版は crates.io 非公開のため）。

---

## Goals

1. `fav/src/driver.rs` に `mod v106900_tests`（2 tests）を追加する
   - `driver_has_all_v106_sprint_test_mods` — driver.rs 自身に全スプリントテストモジュールが存在するか検証
   - `changelog_has_all_v106_sprint_entries` — CHANGELOG に全スプリントエントリが存在するか検証
2. `roadmap-v106.1-v107.0.md` の Status を「完了」に更新する
3. `CHANGELOG.md` に v106.9.0 エントリを追加する

---

## 検証テスト仕様

```rust
#[cfg(test)]
mod v106900_tests {
    #[test]
    fn driver_has_all_v106_sprint_test_mods() {
        let src = include_str!("driver.rs");
        assert!(src.contains("mod v106100_tests"), "driver.rs must have mod v106100_tests");
        assert!(src.contains("mod v106200_tests"), "driver.rs must have mod v106200_tests");
        assert!(src.contains("mod v106300_tests"), "driver.rs must have mod v106300_tests");
        assert!(src.contains("mod v106400_tests"), "driver.rs must have mod v106400_tests");
        assert!(src.contains("mod v106500_tests"), "driver.rs must have mod v106500_tests");
        assert!(src.contains("mod v106700_tests"), "driver.rs must have mod v106700_tests");
        assert!(src.contains("mod v106800_tests"), "driver.rs must have mod v106800_tests");
    }

    #[test]
    fn changelog_has_all_v106_sprint_entries() {
        let src = include_str!("../../CHANGELOG.md");
        assert!(src.contains("[v106.1.0]"), "CHANGELOG must have v106.1.0 entry");
        assert!(src.contains("[v106.2.0]"), "CHANGELOG must have v106.2.0 entry");
        assert!(src.contains("[v106.3.0]"), "CHANGELOG must have v106.3.0 entry");
        assert!(src.contains("[v106.4.0]"), "CHANGELOG must have v106.4.0 entry");
        assert!(src.contains("[v106.5.0]"), "CHANGELOG must have v106.5.0 entry");
        assert!(src.contains("[v106.7.0]"), "CHANGELOG must have v106.7.0 entry");
        assert!(src.contains("[v106.8.0]"), "CHANGELOG must have v106.8.0 entry");
    }
}
```

> **注**: v106.6.0 はスキップのため CHANGELOG・driver.rs ともにエントリなし。検証対象から除外する。

---

## Error Codes

なし

---

## Success Criteria

- `cargo test v106900` が 2/2 PASS
- `cargo test -- --test-threads=1` で 4,430 passed, 0 failures
- `CHANGELOG.md` に v106.9.0 エントリが存在する
- `versions/current.md` が v106.9.0 を指していること
- `roadmap-v106.1-v107.0.md` の Status が「完了」になっていること
- `roadmap-v106.1-v107.0.md` の v106.9.0 行が「完了」であること
- `roadmap-v105.1-v110.0.md` の v106.9.0 行が「完了」であること
- `cargo clippy --locked -- -D warnings` が pass する
- `./target/debug/fav fmt --check self/compiler.fav` が pass する
- `./target/debug/fav fmt --check self/checker.fav` が pass する

---

## Files to Modify

| ファイル | 変更内容 |
|---|---|
| `fav/src/driver.rs` | `mod v106900_tests` 追加（2 tests） |
| `CHANGELOG.md` | v106.9.0 エントリ追加 |
| `versions/current.md` | 最終更新・最新安定版・進行中バージョンを v106.9.0 に更新 |
| `versions/roadmap/roadmap-v106.1-v107.0.md` | Status を「完了」に更新 / v106.9.0 行を「完了」に更新 |
| `versions/roadmap/roadmap-v105.1-v110.0.md` | v106.9.0 行を「完了」に更新 |
