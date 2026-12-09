# v104.9.0 Spec — コードフリーズ・最終確認

Date: 2026-09-10

---

## Background

v104.8.0 で OSS 公開準備が完了し、SAP Real-World Platform Sprint 5 の全機能実装が終わった。
v104.9.0 はコードフリーズ版として、v105.0.0「SAP Real-World Platform 1.0 宣言」の直前確認を行う。
新機能の追加はなく、全 CI チェック通過・ロードマップ更新・品質確認が主な作業となる。

`fav/Cargo.toml` の version は `104.0.0` のまま維持する。バージョン文字列の更新は v105.0.0 でのみ実施する。

---

## Goals

1. 全テスト通過確認（4,388 tests, 0 failures）
2. `cargo clippy --locked -- -D warnings` 通過確認
3. `fav fmt --check` 通過確認（compiler.fav / checker.fav）
4. `infra/e2e-demo/favnir4-showcase/scripts/run-showcase.sh` の ALL PASSED 文字列存在確認（静的）
5. `fav doctor --sap` の 9 チェック項目が MDX ガイドに記載されていることを確認（静的）
   ※ mock 起動時の動的実行確認は v105.0.0「スプリント終了時確認」で実施
6. 全 SAP ロードマップファイルの v104.1.0〜v104.8.0 エントリの Status を「完了」に更新
7. `versions/current.md` の次バージョン欄を v105.0.0 に更新

---

## Deliverables

### driver.rs — v104900_tests（2 テスト）

```rust
#[cfg(test)]
mod v104900_tests {
    // use super::* は不要（include_str! / std::fs のみ使用）
    #[test]
    fn showcase_script_all_passed_exists() {
        let script = std::fs::read_to_string(
            "../infra/e2e-demo/favnir4-showcase/scripts/run-showcase.sh"
        ).expect("run-showcase.sh should be readable");
        assert!(script.contains("SAP Real-World Platform showcase: ALL PASSED"));
    }
    #[test]
    fn sap_doctor_nine_checks_documented() {
        let guide = include_str!("../../site/content/docs/guides/sap-real-world-platform.mdx");
        assert!(guide.contains("9 項目"), "guide must document 9 doctor checks");
    }
}
```

### ロードマップ Status 更新

`versions/roadmap/roadmap-v104.1-v105.0.md` のバージョン一覧表:

| バージョン | 状態変更 |
|---|---|
| v104.1.0 | 未着手 → 完了 |
| v104.2.0 | 未着手 → 完了 |
| v104.3.0 | 未着手 → 完了 |
| v104.4.0 | 未着手 → 完了 |
| v104.5.0 | 未着手 → 完了 |
| v104.6.0 | 未着手 → 完了 |
| v104.7.0 | 未着手 → 完了 |
| v104.8.0 | 未着手 → 完了 |

`roadmap-v104.1-v105.0.md` のファイル冒頭 `Status: 未着手` は維持する（v104.9.0 と v105.0.0 が残っているため）。

> **注意**: ロードマップには「全 SAP ロードマップファイル（v100.1〜v105.0）の Status を更新」とあるが、
> v104.9.0 では `roadmap-v104.1-v105.0.md` の v104.1.0〜v104.8.0 のみ更新する（今スプリント担当分）。
> v100.1〜v104.0 スパンのファイル更新は v105.0.0「SAP Real-World Platform 1.0 宣言（大クリーンアップ）」で実施する。

### versions/current.md 更新

「進行中バージョン」欄を v104.9.0 に、「次に切る版」欄を v105.0.0 に更新する。

---

## Files to Modify

| ファイル | 変更内容 |
|----------|----------|
| `fav/src/driver.rs` | `v104900_tests` 追加 |
| `CHANGELOG.md` | v104.9.0 エントリ追加 |
| `versions/roadmap/roadmap-v104.1-v105.0.md` | v104.1.0〜v104.8.0 の Status を「完了」に更新 |
| `versions/current.md` | v104.9.0 に更新、次バージョン v105.0.0 に更新 |

---

## Success Criteria

- `cargo test v104900` で 2/2 PASS
- `cargo test -- --test-threads=1` で 4388 passed, 0 failures
- `CHANGELOG.md` に v104.9.0 エントリが存在する
- `roadmap-v104.1-v105.0.md` の v104.1.0〜v104.8.0 がすべて「完了」
- `versions/current.md` が v104.9.0 を指している
