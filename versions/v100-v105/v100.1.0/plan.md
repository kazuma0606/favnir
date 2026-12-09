# Plan: v100.1.0 — `Http.get_with_headers` VM 実装

## 依存関係

AST / パーサー変更なし。VM ディスパッチ追加のみ。

---

## 実装ステップ

### Step 1: `fav/src/backend/vm.rs` — ディスパッチ追加

`"Http.get_raw_headers"` ブロック（行 14752 付近）の直後に
`"Http.get_with_headers"` ブロックを追加する。

実装内容:
- `args.len() != 2` チェック
- `args[0]`: `vm_string` で URL 取得
- `args[1]`: `VMValue::List` を受け取り、各要素を `VMValue::Record{_0, _1}` として展開
- `ureq::get(&url)` に `.set(k, v)` でヘッダーを設定
- 成功: `Ok(ok_vm(VMValue::Str(body)))` — レスポンスボディを `Result.ok(String)` で返す
- HTTP エラー（4xx/5xx）: `Ok(err_vm(VMValue::Str("HTTP N: ...")))`
- Transport エラー: `Ok(err_vm(VMValue::Str(err.to_string())))`

### Step 2: `fav/Cargo.toml` — バージョン更新

`version = "100.0.0"` → `version = "100.1.0"`

### Step 3: `CHANGELOG.md` — エントリ追加

v100.1.0 エントリを最上部に追加。

### Step 4: `fav/src/driver.rs` — テスト追加

`mod v100100_tests` を追加。テスト 2 件:

1. `http_get_with_headers_dispatch_exists`
   - `vm.rs` のソースに `"Http.get_with_headers"` 文字列が含まれることを確認
   - `include_str!("backend/vm.rs").contains("Http.get_with_headers")`

2. `cargo_toml_version_is_100_1_0`
   - `fav/Cargo.toml` に `version = "100.1.0"` が含まれることを確認

### Step 5: ビルド & テスト確認

```bash
cd fav && cargo build 2>&1 | tail -5
cd fav && cargo test -j 8 -- --test-threads=8 2>&1 | tail -5
```

### Step 6: CI チェック

```bash
cargo clippy --locked -- -D warnings
./target/debug/fav fmt --check self/compiler.fav
./target/debug/fav fmt --check self/checker.fav
```
