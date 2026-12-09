# Spec: v103.0.0 — SAP API Exposure 1.0 宣言 ★クリーンアップ

Date: 2026-09-08
Status: 計画中

---

## Background

v102.1.0〜v102.9.0 で SAP API Exposure のすべての機能・ドキュメント・安定化が完了した:
- `api` キーワード宣言（v102.1.0）
- `fav serve` ローカル REST サーバー（v102.2.0）
- `fav build --target lambda-api` Lambda ハンドラ自動生成（v102.3.0）
- `fav api-spec --format openapi` OpenAPI スキーマ出力（v102.4.0）
- Bearer トークン認証（v102.5.0）
- レスポンスページネーション（v102.6.0）
- E2E デモファイル（v102.7.0）
- サイトドキュメント（v102.8.0）
- 安定化・コードフリーズ（v102.9.0）

v103.0.0 は Sprint 3 の宣言バージョン。SAP API Exposure 1.0 を宣言し、`cargo clean` によるクリーンアップを実施する。

---

## 宣言文

> 「SAP のデータが、REST API になった。
>
>  `api` 宣言が型からエンドポイントを生み、
>  `fav serve` がローカルで動き、
>  Lambda ハンドラが自動生成され、
>  OpenAPI スキーマが外部ツールとつながる。
>
>  SAP → Favnir → 外の世界——これが、SAP API Exposure 1.0 である。」

---

## Goals

1. `fav/src/driver.rs` に `mod v103000_tests`（4 tests）を追加する
   - `cargo_toml_version_is_103_0_0`
   - `changelog_has_v103_0_0`
   - `sap_api_exposure_guide_exists`（`site/content/docs/guides/sap-api-exposure.mdx` が存在し `BusinessPartnerApi` を含む）
   - `sap_e2e_api_fav_exists`（`infra/e2e-demo/sap-odata/api.fav` が存在し `BusinessPartnerApi` を含む）
2. `CHANGELOG.md` に v103.0.0 エントリを追加する
3. `MILESTONE.md` に v103.0.0（SAP API Exposure 1.0）エントリを追加する
4. `versions/current.md` を v103.0.0 に更新する
5. `roadmap-v102.1-v103.0.md` / `roadmap-v100.1-v105.0.md` の Sprint 3 状態を「完了」に更新する
6. `cargo clean` → `cargo test`（4,348 tests）→ `cargo build` の順でクリーンアップを実施する

---

## Files to Modify / Create

| ファイル | 変更種別 | 内容 |
|---|---|---|
| `fav/Cargo.toml` | 修正 | `version = "103.0.0"` |
| `CHANGELOG.md` | 修正 | v103.0.0 エントリ追加 |
| `MILESTONE.md` | 修正 | v103.0.0（SAP API Exposure 1.0）エントリ追加 |
| `fav/src/driver.rs` | 修正 | `mod v103000_tests` 追加（4 tests）・バージョン文字列更新 |
| `versions/current.md` | 修正 | 最新安定版・進行中バージョン更新 |
| `versions/roadmap/roadmap-v102.1-v103.0.md` | 修正 | Sprint 3 状態を「完了」・v103.0.0 行を「完了 ✅」 |
| `versions/roadmap/roadmap-v100.1-v105.0.md` | 修正 | Sprint 3 状態を「完了」・v103.0.0 行を「完了 ✅」 |

---

## Success Criteria

- `cargo build` 成功
- `cargo test -- --test-threads=1` で **4,348 tests, 0 failures**
  （v102.9.0 実績 4,344 + 今回 4 tests）
- `cargo_toml_version_is_103_0_0` テストが通る
- `changelog_has_v103_0_0` テストが通る
- `sap_api_exposure_guide_exists` テストが通る（`site/content/docs/guides/sap-api-exposure.mdx` 存在確認）
- `sap_e2e_api_fav_exists` テストが通る（`infra/e2e-demo/sap-odata/api.fav` 存在確認）
- `cargo clean` 後に `cargo test` で 4,348 tests, 0 failures を再確認
- `cargo clippy --locked -- -D warnings` pass
- `./target/debug/fav fmt --check self/compiler.fav` pass
- `./target/debug/fav fmt --check self/checker.fav` pass

---

## Error Codes

新規エラーコードなし。

---

## Test Module

```rust
#[cfg(test)]
mod v103000_tests {
    #[test]
    fn cargo_toml_version_is_103_0_0() {
        let s = include_str!("../Cargo.toml");
        assert!(s.contains("version = \"103.0.0\""), "Cargo.toml must be 103.0.0");
    }
    #[test]
    fn changelog_has_v103_0_0() {
        let s = include_str!("../../CHANGELOG.md");
        assert!(s.contains("103.0.0"), "CHANGELOG must mention 103.0.0");
    }
    #[test]
    fn sap_api_exposure_guide_exists() {
        let s = include_str!("../../site/content/docs/guides/sap-api-exposure.mdx");
        assert!(s.contains("BusinessPartnerApi"), "sap-api-exposure.mdx must contain BusinessPartnerApi");
    }
    #[test]
    fn sap_e2e_api_fav_exists() {
        let s = include_str!("../../infra/e2e-demo/sap-odata/api.fav");
        assert!(s.contains("BusinessPartnerApi"), "api.fav must declare BusinessPartnerApi");
    }
}
```
