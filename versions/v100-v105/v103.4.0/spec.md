# Spec: v103.4.0 — SLA 違反検出（`fav mesh check-sla`）

Date: 2026-09-09
Status: 計画中

---

## Background

v103.3.0 で `fav mesh validate` によるスキーマ契約チェックが完成した。
v103.4.0 では `fav mesh check-sla <file> --product <Name>` コマンドを追加し、
`data_product` 宣言の `sla:` フィールドを読み取って SLA 宣言状況を表示する。

Favnir は静的解析ツールであるため、実行時の可用性・レイテンシ実績値は持たない。
本コマンドは「宣言された SLA が存在するか」「SLA が未宣言のデータ製品がないか」を
コードレビュー段階で検出する静的チェックとして機能する。

`DataProductDecl.sla`（`Option<String>`）フィールドを直接参照して SLA 宣言の有無を判定する。
`SlaDefinition` 型は本バージョンでは**導入しない**（ロードマップ草案で言及されていたが、
静的解析ツールとして `Option<String>` で十分なため省略）。
`SlaViolation` は driver.rs ローカルの結果集約型として定義する。

---

## Goals

1. `fav mesh check-sla <file> [--product <Name>]` コマンドを追加する
2. SLA 未宣言（`sla: None`）の `data_product` を「SLA 違反」として検出する
3. `fav/src/driver.rs` に `mod v103400_tests`（2 tests）を追加する

---

## Syntax / API 例

```bash
# 全 data_product の SLA 宣言状況を確認
$ fav mesh check-sla pipeline.fav
SLA check: 2 data product(s)

  BusinessPartnerCatalog  sla: 99.9%   OK
  SalesOrderCatalog       sla: 99.5%   OK

Result: 0 violation(s)

# SLA 未宣言の製品がある場合
$ fav mesh check-sla pipeline.fav
SLA check: 2 data product(s)

  BusinessPartnerCatalog  sla: 99.9%   OK
  LegacyCatalog           sla: -       VIOLATION: sla not declared

Result: 1 violation(s)

# 特定製品のみ確認
$ fav mesh check-sla pipeline.fav --product LegacyCatalog
SLA check: LegacyCatalog
  sla: -
  Status: VIOLATION — sla not declared
```

### 終了コード

| 状況 | exit code |
|---|---|
| 違反 0 件 | 0 |
| 違反 1 件以上 | 1 |
| `--product` 指定で製品が見つからない | 1 |

---

## Files to Modify / Create

| ファイル | 変更種別 | 内容 |
|---|---|---|
| `fav/Cargo.toml` | 修正 | `version = "103.4.0"` |
| `CHANGELOG.md` | 修正 | v103.4.0 エントリ追加 |
| `fav/src/driver.rs` | 修正 | `SlaViolation` 型・`cmd_mesh_check_sla` 関数追加・`mod v103400_tests` 追加・バージョン文字列更新 |
| `fav/src/main.rs` | 修正 | `mesh check-sla` サブコマンドの dispatch 追加（既存 `Some("mesh")` アームに統合） |
| `versions/current.md` | 修正 | 最新安定版・進行中バージョン更新 |
| `versions/roadmap/roadmap-v100.1-v105.0.md` | 修正 | v103.4.0 行を「完了 ✅」に更新 |
| `versions/roadmap/roadmap-v103.1-v104.0.md` | 修正 | v103.3.0 を「完了 ✅」に、v103.4.0 を「完了 ✅」に更新 |

---

## `SlaViolation` 型と `cmd_mesh_check_sla` 実装概要

```rust
/// SLA チェック結果（v103.4.0）
struct SlaViolation {
    product_name: String,
    reason: String,
}

pub fn cmd_mesh_check_sla(file: &str, product_filter: Option<&str>) {
    // 1. ファイル読み込み → lex → parse
    // 2. data_product を収集（product_filter があれば絞り込み）
    // 3. sla フィールドが None の製品を SlaViolation として収集
    // 4. ヘッダー・行・Result 行を出力
    // 5. 違反あり → exit(1)、なし → exit(0)
}
```

---

## Success Criteria

- `cargo build` 成功
- `cargo test -- --test-threads=1` で **4,356 tests, 0 failures**
  （v103.3.0 実績 4,354 + 今回 2 tests）
- `cargo_toml_version_is_103_4_0` テストが通る
- `changelog_has_v103_4_0` テストが通る

---

## Error Codes

新規エラーコードなし（コンパイラエラーではなく CLI のランタイムチェック）。

---

## 注意: replace_all による既存テストへの副作用

driver.rs の `103.3.0` を `103.4.0` に `replace_all` する際、以下を手動で復元すること:

- `v103300_tests::changelog_has_v103_3_0` の `assert!(s.contains("103.3.0"), ...)` を `103.4.0` から `103.3.0` に戻す
- `v103300_tests::cargo_toml_version_is_103_3_0` のエラーメッセージを `"Cargo.toml must be 103.3.0"` に戻す

---

## Test Module

```rust
#[cfg(test)]
mod v103400_tests {
    #[test]
    fn cargo_toml_version_is_103_4_0() {
        let s = include_str!("../Cargo.toml");
        assert!(s.contains("version = \"103.4.0\""), "Cargo.toml must be 103.4.0");
    }
    #[test]
    fn changelog_has_v103_4_0() {
        let s = include_str!("../../CHANGELOG.md");
        assert!(s.contains("103.4.0"), "CHANGELOG must mention 103.4.0");
    }
}
```
