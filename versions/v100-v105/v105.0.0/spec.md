# v105.0.0 Spec — SAP Real-World Platform 1.0 宣言

Date: 2026-09-11

---

## Background

v104.9.0 でコードフリーズ・最終確認が完了し、SAP Real-World Platform Sprint 5 の全バージョン（v104.1.0〜v104.9.0）が実装済みとなった。
v105.0.0 は「SAP Real-World Platform 1.0 宣言」マイルストーン版である。

宣言内容:

> 「Favnir SAP Platform が、実際に動くプラットフォームになった。
>
>  `Http.get_with_headers` が SAP OData に接続し、
>  CSRF トークンが write を守り、
>  `@odata.nextLink` を追って全データを取り尽くし、
>  `fav serve` でデータを REST API として公開し、
>  `data_product` でチームが SLA とともに管理する。
>
>  `fav doctor --sap` が設定を診断し、
>  `run-showcase.sh` が全層の動作を証明する。
>
>  設計から実装、公開、運用まで——
>  これが、SAP Real-World Platform 1.0 である。」

---

## Goals

1. `fav/Cargo.toml` の version を `104.0.0` → `105.0.0` に更新する
2. `MILESTONE.md` に v105.0.0 エントリを追加する
3. `fav/src/driver.rs` に `v105000_tests`（4 テスト）を追加する
4. `CHANGELOG.md` に v105.0.0 エントリを追加する
5. `versions/current.md` を v105.0.0 に更新する
6. 大クリーンアップを実施する（`cargo clean` → `hello.fav` 復元確認 → `cargo test` → `cargo build`）
7. 全 SAP ロードマップファイル（`roadmap-v100.1-v105.0.md`、`roadmap-v104.1-v105.0.md`）の Status を「完了」に更新する

---

## Deliverables

### fav/Cargo.toml

```toml
version = "105.0.0"
```

### MILESTONE.md — v105.0.0 エントリ追加

```markdown
## v105.0.0（2026-09-11）— SAP Real-World Platform 1.0 宣言

> 「Favnir SAP Platform が、実際に動くプラットフォームになった。
> ...（宣言文全文）...」

**テスト数**: 4,392 tests, 0 failures

### 達成内容（v104.1.0〜v104.9.0）

- 総合 E2E シナリオ（SAP → pipeline → API 公開 → Data Product 登録）
- `fav doctor --sap`（SAP 接続・設定・mock を 9 項目一括チェック）
- `fav infer --from sap-mock`（mock JSON から Favnir 型定義自動生成）
- SAP OData エラーコード診断メッセージ（E0430〜E0439）
- `favnir4-showcase` 全層縦断 E2E デモ（SAP → API → Data Product）
- SAP Real-World Platform 完全ガイド（MDX）
- OSS 公開準備（examples/ / CONTRIBUTING.md / GitHub テンプレート）
```

### driver.rs — v105000_tests（4 テスト）

```rust
#[cfg(test)]
mod v105000_tests {
    #[test]
    fn cargo_toml_version_is_105_0_0() {
        let toml = include_str!("../Cargo.toml");
        assert!(toml.contains("version = \"105.0.0\""), "Cargo.toml must be 105.0.0");
    }
    #[test]
    fn changelog_has_v105_0_0() {
        let cl = include_str!("../../CHANGELOG.md");
        assert!(cl.contains("[v105.0.0]"), "CHANGELOG.md must have v105.0.0 entry");
    }
    #[test]
    fn milestone_has_sap_real_world_platform() {
        let ms = include_str!("../../MILESTONE.md");
        assert!(ms.contains("SAP Real-World Platform 1.0 宣言"), "MILESTONE.md must have SAP Real-World Platform declaration");
    }
    #[test]
    fn sap_showcase_script_exists() {
        let _ = include_str!("../../infra/e2e-demo/favnir4-showcase/scripts/run-showcase.sh");
    }
}
```

### ロードマップ Status 更新

- `roadmap-v100.1-v105.0.md`: ファイル冒頭 `Status: 未着手` → `Status: 完了`、v105.0.0 の `未着手` → `完了`
- `roadmap-v104.1-v105.0.md`: ファイル冒頭 `Status: 未着手` → `Status: 完了`、v105.0.0 の `未着手` → `完了`

### 大クリーンアップ

1. `cargo clean`（target/ を削除）
2. `fav/tmp/hello.fav` が存在することを確認
3. `cargo test -- --test-threads=1` で 4,392 passed を確認
4. `cargo build` で `./target/debug/fav` を再生成

---

## Files to Modify

| ファイル | 変更内容 |
|----------|----------|
| `fav/Cargo.toml` | version → 105.0.0 |
| `fav/src/driver.rs` | `v105000_tests` 追加（4 テスト）|
| `CHANGELOG.md` | v105.0.0 エントリ追加 |
| `MILESTONE.md` | v105.0.0 エントリ追加 |
| `versions/current.md` | v105.0.0 に更新 |
| `versions/roadmap/roadmap-v100.1-v105.0.md` | Status → 完了、v105.0.0 → 完了 |
| `versions/roadmap/roadmap-v104.1-v105.0.md` | Status → 完了、v105.0.0 → 完了 |

---

## Success Criteria

- `cargo test v105000` で 4/4 PASS
- `cargo test -- --test-threads=1` で 4392 passed, 0 failures（大クリーンアップ後）
- `CHANGELOG.md` に v105.0.0 エントリが存在する
- `MILESTONE.md` に `SAP Real-World Platform 1.0 宣言` が存在する
- `fav/Cargo.toml` の version が `105.0.0` である
- `roadmap-v100.1-v105.0.md` の Status が「完了」
- `roadmap-v104.1-v105.0.md` の Status が「完了」
- `versions/current.md` が v105.0.0 を指している
