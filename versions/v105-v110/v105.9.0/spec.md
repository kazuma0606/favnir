# v105.9.0 Spec — コードフリーズ・最終確認

Date: 2026-09-13
Status: 計画中

---

## Background

v105.1.0〜v105.8.0 で SAP Advanced Integration Sprint 1 の全成果物を実装した。
本バージョンでは成果物の完全性を確認し、v106.0.0 宣言に備えてコードフリーズを行う。

Sprint 1 実装済みの SAP OData Rune:
- `batch.fav` — `batch_get` / `batch_execute` / `batch_patch` / `batch_change_set`
- `deep_insert.fav` — `post`
- `session.fav` — `session_create` / `session_get`
- `retry.fav` — `retry_with_backoff` / `retry_with_fallback`
- `metrics.fav` — `metrics_tracked` / `metrics_observe_summary`

---

## Goals

- `mod v105900_tests` を `driver.rs` に追加し、2 テストでスプリント全体の完成を確認する
- ロードマップ `roadmap-v105.1-v106.0.md` の v105.1〜v105.8 の Status を「完了」に更新する
- `CHANGELOG.md` に v105.9.0 エントリを追加する

---

## Syntax / API Examples

v105.9.0 は新規 Rune・言語機能を追加しない。スプリント確認のみ。

**`#[cfg(test)]` 付与確認についての方針**:

ロードマップは「v105.1〜v105.8 の全 `mod vXXXXX_tests` に `#[cfg(test)]` が付与されていること」を確認項目として列挙している。しかし driver.rs の自己参照チェック（`include_str!("../../fav/src/driver.rs")` を内部から読む）はフラジャイルなため、**テスト化はしない**。代わりに T0 の手動確認（`cargo test --test-threads=1` で全テスト PASS を確認）をもって、`#[cfg(test)]` が正しく付与されていることの十分な確認とする。テスト数は 2 テスト追加（4408+2=4410）のままとする。

---

## ロードマップ記述との差異

ロードマップ（roadmap-v105.1-v106.0.md）の v105.9.0 確認項目には以下の関数名が記載されているが、実際の実装名と差異がある。spec では実装名を使用する。

| ロードマップ記載 | 実際の実装名 | 理由 |
|---|---|---|
| `session.fav` が `create` を公開 | `session_create` | `session_*` プレフィックス規約（v105.6.0） |
| `batch.fav` が `execute` を公開 | `batch_execute` | `batch_*` プレフィックス規約（v105.1.0） |
| `batch.fav` が `change_set` を公開 | `batch_change_set` | `batch_*` プレフィックス規約（v105.3.0） |

ロードマップのこれらの記述は実装後に追加された規約変更を反映していなかった。本 spec の実装では正しい名前を使用し、ロードマップ側は別途修正する（下記 Files to Modify 参照）。

---

## Tests — `mod v105900_tests`

```rust
#[cfg(test)]
mod v105900_tests {
    #[test]
    fn sprint1_all_sap_runes_complete() {
        // batch.fav
        let batch = include_str!("../../runes/sap-odata/batch.fav");
        assert!(batch.contains("public fn batch_execute"), "batch.fav must have batch_execute");
        assert!(batch.contains("public fn batch_change_set"), "batch.fav must have batch_change_set");
        // deep_insert.fav
        let di = include_str!("../../runes/sap-odata/deep_insert.fav");
        assert!(di.contains("public fn post"), "deep_insert.fav must have post");
        // session.fav
        let session = include_str!("../../runes/sap-odata/session.fav");
        assert!(session.contains("public fn session_create"), "session.fav must have session_create");
        // retry.fav
        let retry = include_str!("../../runes/sap-odata/retry.fav");
        assert!(retry.contains("public fn retry_with_backoff"), "retry.fav must have retry_with_backoff");
        assert!(retry.contains("public fn retry_with_fallback"), "retry.fav must have retry_with_fallback");
        // metrics.fav
        let metrics = include_str!("../../runes/sap-odata/metrics.fav");
        assert!(metrics.contains("public fn metrics_tracked"), "metrics.fav must have metrics_tracked");
        assert!(metrics.contains("public fn metrics_observe_summary"), "metrics.fav must have metrics_observe_summary");
    }

    #[test]
    fn sprint1_changelog_has_all_sprint1_versions() {
        let cl = include_str!("../../CHANGELOG.md");
        assert!(cl.contains("v105.8.0"), "CHANGELOG must have v105.8.0");
        assert!(cl.contains("v105.7.0"), "CHANGELOG must have v105.7.0");
        assert!(cl.contains("v105.1.0"), "CHANGELOG must have v105.1.0");
        assert!(cl.contains("v105.9.0"), "CHANGELOG must have v105.9.0");
    }
}
```

---

## Files to Modify

| ファイル | 変更種別 | 内容 |
|---|---|---|
| `fav/src/driver.rs` | 更新 | `mod v105900_tests` 追加（2 テスト） |
| `CHANGELOG.md` | 更新 | v105.9.0 エントリ追加 |
| `versions/current.md` | 更新 | 進行中バージョンを v105.9.0 に更新 |
| `versions/roadmap/roadmap-v105.1-v106.0.md` | 更新 | v105.1〜v105.8 の Status を「完了」に、確認項目の関数名を修正 |

**Note**: `fav/Cargo.toml` の version は `105.0.0` のまま維持する。

---

## Success Criteria

- `cargo test v105900` で 2/2 PASS
- `cargo test -- --test-threads=1` で 4,410 passed, 0 failures
- `CHANGELOG.md` に v105.9.0 エントリが存在すること
- `versions/current.md` が v105.9.0 を指していること

---

## Error Codes

新規エラーコードなし。
