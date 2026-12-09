# Plan: v102.6.0 — レスポンスページネーション

---

## 実装ステップ（依存順）

### Step 1: バージョン更新

`fav/Cargo.toml` の `version` を `102.5.0` → `102.6.0` に更新する。

---

### Step 2: CHANGELOG 更新（テストより先）

`CHANGELOG.md` 先頭に `## [v102.6.0]` エントリを追加する。
（`changelog_has_v102_6_0` テストがビルド時に通るよう、テストモジュール追加前に実施する）

内容:
- `fav/src/driver.rs`: `cmd_serve` に `Page<T>` ルートへの `Link:` / `X-Total-Count:` ヘッダー付与を追加
- `fav/src/driver.rs`: `mod v102600_tests`（2 tests）追加

---

### Step 3: `fav/src/driver.rs` — `routes` タプル拡張

`cmd_serve` 内の `routes` 収集ロジックを修正する。

**変更前:**
```rust
let routes: Vec<(String, String)> = api_decls.iter()
    .flat_map(|d| d.routes.iter().map(|r| (r.method.clone(), r.path.clone())))
    .collect();
```

**変更後:**
```rust
let routes: Vec<(String, String, String)> = api_decls.iter()
    .flat_map(|d| d.routes.iter().map(|r| (
        r.method.clone(),
        r.path.clone(),
        r.response_type.clone(),
    )))
    .collect();
```

`route_matches` の呼び出しで使うパターンマッチも `(m, p, _rt)` に変更する。

---

### Step 4: `fav/src/driver.rs` — `parse_query_param` ヘルパー追加

URL のクエリ文字列から特定パラメータ値を取得するヘルパーを追加する。

```rust
fn parse_query_param(url: &str, key: &str) -> Option<u64> {
    url.split('?').nth(1)?.split('&').find_map(|kv| {
        let mut parts = kv.splitn(2, '=');
        let k = parts.next()?;
        let v = parts.next()?;
        if k == key { v.parse::<u64>().ok() } else { None }
    })
}
```

---

### Step 5: `fav/src/driver.rs` — Page<T> ヘッダー付与ロジック追加

`cmd_serve` のリクエストループ内、マッチルート処理部分を修正する。

**変更前:**
```rust
let (status_code, body) = if let Some((m, p)) = matched {
    let json = format!("{{\"status\":\"ok\",\"route\":\"{} {}\"}}", m, p);
    (200u16, json)
} else { ... };
let response = tiny_http::Response::from_string(body)
    .with_status_code(status_code)
    .with_header(...Content-Type...);
let _ = request.respond(response);
```

**変更後:**
```rust
let (status_code, body, is_page) = if let Some((m, p, rt)) = matched {
    let json = format!("{{\"status\":\"ok\",\"route\":\"{} {}\"}}", m, p);
    let is_page = rt.starts_with("Page<");
    (200u16, json, is_page)
} else {
    let path_only = url.split('?').next().unwrap_or(&url);
    let json = format!("{{\"status\":\"not_found\",\"path\":\"{}\"}}", json_escape(path_only));
    (404u16, json, false)
};
let mut response = tiny_http::Response::from_string(body)
    .with_status_code(status_code)
    .with_header(
        tiny_http::Header::from_bytes("Content-Type", "application/json")
            .expect("static header is always valid")
    );
if is_page {
    let top = parse_query_param(&url, "top").unwrap_or(20);
    let skip = parse_query_param(&url, "skip").unwrap_or(0);
    let next_skip = skip + top;
    let path_only = url.split('?').next().unwrap_or(&url);
    let link_val = format!(
        "<http://localhost:{}/{}?top={}&skip={}>; rel=\"next\"",
        port, path_only.trim_start_matches('/'), top, next_skip
    );
    response = response
        .with_header(
            tiny_http::Header::from_bytes("Link", link_val.as_bytes())
                .expect("static header is always valid")
        )
        .with_header(
            tiny_http::Header::from_bytes("X-Total-Count", "0")
                .expect("static header is always valid")
        );
}
let _ = request.respond(response);
```

---

### Step 6: `fav/src/driver.rs` — `mod v102600_tests` 追加 + バージョン文字列更新

- `mod v102500_tests` の直前に `mod v102600_tests { ... }` を追加（2 テスト）
- driver.rs 内の `102.5.0` 参照を `102.6.0` に一括更新（`replace_all: true`）
- `grep "102\.5" fav/src/driver.rs` で旧バージョン文字列が残っていないことを確認

---

### Step 7: ロードマップ更新

- `roadmap-v102.1-v103.0.md`: v102.6.0 行を「完了 ✅」に更新
- `roadmap-v100.1-v105.0.md`: 同行を「完了 ✅」に更新

---

### Step 8: `versions/current.md` 更新

- 最終更新: `2026-09-08 (v102.6.0)`
- 最新安定版: `v102.6.0 — レスポンスページネーション — 4,337 tests`
- 進行中バージョン: `v102.7.0`

---

### Step 9: ビルド & テスト

```bash
cargo build
cargo test -- --test-threads=1
# 期待: 4,337 tests, 0 failures
```

---

### Step 10: 最終 CI チェック

```bash
cargo clippy --locked -- -D warnings
./target/debug/fav fmt --check self/compiler.fav
./target/debug/fav fmt --check self/checker.fav
```
