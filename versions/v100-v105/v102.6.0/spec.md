# Spec: v102.6.0 — レスポンスページネーション

Date: 2026-09-08
Status: 計画中

---

## Background

v102.2.0 で追加した `fav serve` はスタブ JSON を返すシンプルな REST サーバーである。
`Page<T>` 型を返すルートであっても、現状はページネーション情報（次ページ URL・総件数）をレスポンスに含まない。

v102.6.0 では、`api` 宣言のルートが `Page<T>` を返す場合に OData スタイルのページネーション
HTTP ヘッダーを自動付与する。

---

## Goals

1. `Page<T>` を返すルートへのリクエストに対して以下のレスポンスヘッダーを自動付与する:
   - `Link: <http://host/path?top=N&skip=M>; rel="next"` （次ページ URL）
   - `X-Total-Count: <total>` （スタブ総件数 = 0）
2. `top` / `skip` クエリパラメータを URL から解析し、`next_skip = skip + top` を計算する
3. `runes/sap-odata/types.fav` の `Page<T>` 型定義との整合を確認する（コード変更なし）

---

## Syntax / API Examples

```bash
$ fav serve api.fav --port 8080

$ curl -v "http://localhost:8080/partners?top=10&skip=0"
< HTTP/1.1 200 OK
< Content-Type: application/json
< Link: <http://localhost:8080/partners?top=10&skip=10>; rel="next"
< X-Total-Count: 0
{"status":"ok","route":"GET /partners"}

$ curl -v "http://localhost:8080/partners?top=5&skip=20"
< Link: <http://localhost:8080/partners?top=5&skip=25>; rel="next"
< X-Total-Count: 0
```

```favnir
-- api 宣言（Page<T> を返すルート）
api BusinessPartnerApi {
    GET /partners -> Page<BusinessPartner>
    GET /partners/{id: String} -> BusinessPartner
}
```

`GET /partners` → `Page<BusinessPartner>` なのでページネーションヘッダーが付く。
`GET /partners/{id}` → `BusinessPartner` なのでヘッダーは付かない。

---

## Implementation Design

### `routes` タプル拡張

現在の `routes: Vec<(String, String)>` を `Vec<(String, String, String)>` に変更する。
タプル構成: `(method, path_pattern, response_type)`

`response_type` は `ApiRoute.response_type` をそのまま格納する。

### Page<T> 判定

`response_type.starts_with("Page<")` で判定する。

### ヘッダー生成ロジック

```
URL から top / skip を取得（なければ top=20, skip=0）
next_skip = skip + top
path_only = URL の ? より前の部分
next_url = format!("http://localhost:{}/{}?top={}&skip={}", port, path_only, top, next_skip)
```

- `Link: <next_url>; rel="next"` ヘッダーを追加
- `X-Total-Count: 0` ヘッダーを追加（スタブ値）

### `tiny_http::Header` 追加方法

```rust
let response = response
    .with_header(
        tiny_http::Header::from_bytes("Link", link_value.as_bytes())
            .expect("static header is always valid")
    )
    .with_header(
        tiny_http::Header::from_bytes("X-Total-Count", "0")
            .expect("static header is always valid")
    );
```

---

## Files to Modify

| ファイル | 変更内容 |
|---|---|
| `fav/src/driver.rs` | `routes` タプルを 3-tuple に拡張・Page<T> ヘッダー付与ロジック追加・`mod v102600_tests` 追加 |
| `fav/Cargo.toml` | バージョンを `102.6.0` に更新 |
| `CHANGELOG.md` | v102.6.0 エントリ追加 |
| `versions/current.md` | 最新安定版・進行中バージョン更新 |
| `versions/roadmap/roadmap-v102.1-v103.0.md` | v102.6.0 行を「完了 ✅」に更新 |
| `versions/roadmap/roadmap-v100.1-v105.0.md` | 同上 |

確認のみ（コード変更なし）:
| ファイル | 内容 |
|---|---|
| `runes/sap-odata/types.fav` | `PagedResult` 型定義の確認 |
| `runes/sap-odata/query_builder.fav` （実装済み） | `Page<T>` / `next_link` フィールドの確認 |

> **実装前確認**: `fav/src/ast.rs` の `ApiRoute.response_type` フィールドが `Page<BusinessPartner>` のように型名文字列をそのまま保持していることを grep で確認してから着手すること（`starts_with("Page<")` 判定が機能する前提）。サイトドキュメントは v102.8.0 で追加予定（今バージョンでは対象外）。

---

## Success Criteria

- `cargo build` 成功
- `cargo test -- --test-threads=1` で **4,337 tests, 0 failures**
- `cargo_toml_version_is_102_6_0` テストが通る
- `changelog_has_v102_6_0` テストが通る
- `Page<T>` を返すルートへのレスポンスに `Link:` / `X-Total-Count:` ヘッダーが付与される（ロジック上）
- `Page<T>` 以外を返すルートにはヘッダーが付与されない

---

## Error Codes

新規エラーコードなし。

---

## Test Module

```rust
#[cfg(test)]
mod v102600_tests {
    #[test]
    fn cargo_toml_version_is_102_6_0() {
        let s = include_str!("../Cargo.toml");
        assert!(s.contains("version = \"102.6.0\""), "Cargo.toml must be 102.6.0");
    }
    #[test]
    fn changelog_has_v102_6_0() {
        let s = include_str!("../../CHANGELOG.md");
        assert!(s.contains("102.6.0"), "CHANGELOG must mention 102.6.0");
    }
}
```
