# v105.1.0 Spec — driver.rs 技術的負債解消 + `$batch` リクエスト Rune

Date: 2026-09-11
Status: 計画中

---

## Background

v105.0.0 のコードレビューで以下の技術的負債が発見された。

1. **`#[cfg(test)]` 欠落**: v100.1〜v104.0 の 15 モジュールに `#[cfg(test)]` が付いていない。
   リリースビルドにテストコードが混入し、`include_str!` がリリースコンパイル時にも評価される。

2. **アサーションメッセージ不整合**: `cargo_toml_version_is_XXX` テスト群の
   assertion message が旧バージョン番号（`"103.x.0"` 等）のまま残存している。
   assert 本体は `"105.0.0"` を正しくチェックしているが、失敗時のメッセージが誤解を招く。

3. **`std::fs::read_to_string` 並列テスト非対応**: `v100000_tests` の 3 テストが
   `std::fs::read_to_string` を使用しており、`set_current_dir` を伴う並列テストで
   CWD がずれて NotFound エラーとなる。

**これら 3 点はすでに v105.0.0 コードレビュー対応として本セッション中に修正済み。**

本バージョンの本体は SAP OData `$batch` API の Rune 実装である。
`$batch` は複数の OData リクエストを 1 回の HTTP 呼び出しで送信する SAP 標準プロトコルで、
ラウンドトリップを削減して本番環境でのパフォーマンスを向上させる。

---

## Goals

- `runes/sap-odata/batch.fav` を新規作成し、`execute` と `batch_get` を公開する
- `mod v105100_tests` を `driver.rs` に追加し、2 テストで `batch.fav` の存在を確認する
- `CHANGELOG.md` に v105.1.0 エントリを追加する
- 技術的負債解消（コードレビュー対応）を tasks.md に記録する

---

## Syntax / API Examples

```favnir
import rune "sap-odata/batch"

-- 複数エンティティを 1 リクエストで取得
stage FetchMultiple {
  bind results <- batch.execute(ctx.sap, [
    batch.get("/A_BusinessPartner?$top=10"),
    batch.get("/A_SalesOrder?$top=10"),
    batch.get("/A_Material?$top=10")
  ])
  Result.ok(results)
}

pipeline BatchFetch = FetchMultiple
```

### `batch.fav` 公開 API（v105.1.0 スコープ）

```favnir
-- バッチ GET リクエストを作成する
public fn batch_get(path: String) -> String

-- バッチリクエストを実行する（複数 GET を 1 HTTP で送信）
public fn execute(sap_client: String, requests: List[String]) -> Result<String, String>
```

**Note**: `change_set`（write 系バッチ）は v105.3.0 で追加予定。

---

## Files to Modify

| ファイル | 変更種別 | 内容 |
|---|---|---|
| `runes/sap-odata/batch.fav` | 新規作成 | `batch_get` / `execute` 実装 |
| `fav/src/driver.rs` | 更新 | `mod v105100_tests` 追加（2 テスト） |
| `CHANGELOG.md` | 更新 | v105.1.0 エントリ追加 |

**Note**: `fav/Cargo.toml` の version は `105.0.0` のまま維持（マイルストーン宣言版 v106.0.0 まで変更しない）。

---

## Success Criteria

- `cargo test v105100` で 2/2 PASS
- `cargo test -- --test-threads=8` で 4,394 passed, 0 failures
- `runes/sap-odata/batch.fav` が存在し `public fn execute` と `public fn batch_get` を含む
- `driver.rs` の全 `mod vXXXXX_tests` に `#[cfg(test)]` が付与されている（技術的負債解消済み）

---

## Error Codes

新規エラーコードなし。

---

## Cargo.toml バージョン方針

`fav/Cargo.toml` の version は `105.0.0` のまま維持する。
マイルストーン宣言（v106.0.0）で `106.0.0` に更新する。
これは `cargo_toml_version_is_105_0_0` テストが v105.1〜v105.9 を通じて pass し続けることを意味する。
