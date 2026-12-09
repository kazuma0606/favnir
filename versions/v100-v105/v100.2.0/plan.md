# Plan: v100.2.0 — `Base64.encode` / `Base64.decode` VM 実装

## 依存関係

AST / パーサー変更なし。VM ディスパッチ追加のみ。
v100.1.0 完了（`Http.get_with_headers` 追加済み）が前提。

---

## 実装ステップ

### Step 1: `fav/src/backend/vm.rs` — ディスパッチ追加

`"String.base64_encode"` ブロック（行 14922 付近）の直前に
`"Base64.encode"` と `"Base64.decode"` を追加する。

**`Base64.encode`**:
- `args.len() != 1` チェック
- `vm_string` で文字列取得
- `base64::engine::general_purpose::STANDARD.encode(s.as_bytes())`
- `Ok(VMValue::Str(...))` を返す（Result ラップなし — `String.base64_encode` と同じ）

**`Base64.decode`**:
- `args.len() != 1` チェック
- `vm_string` で文字列取得
- `base64::engine::general_purpose::STANDARD.decode(s.as_bytes())` を試みる
- 成功: `Ok(ok_vm(VMValue::List(FavList::new(bytes as Vec<VMValue::Int>))))`
- 失敗: `Ok(err_vm(VMValue::Str(e.to_string())))`

### Step 2: `fav/Cargo.toml` — バージョン更新

`version = "100.1.0"` → `version = "100.2.0"`

### Step 3: `CHANGELOG.md` — エントリ追加

v100.2.0 エントリを最上部に追加。

### Step 4: `fav/src/driver.rs` — テスト追加

`mod v100200_tests` を追加。テスト 2 件:

1. `base64_encode_and_decode_dispatch_exists`
   - `vm.rs` に `"Base64.encode"` と `"Base64.decode"` の両方が含まれることを確認
   - `include_str!("backend/vm.rs").contains("\"Base64.encode\"") && ...contains("\"Base64.decode\"")`

2. `cargo_toml_version_is_100_2_0`
   - `include_str!("../Cargo.toml").contains("100.2.0")`

### Step 5: ビルド & テスト確認

```bash
cd fav && cargo build 2>&1 | tail -3
cd fav && cargo test -j 1 -- --test-threads=1 2>&1 | tail -5
```

### Step 6: CI チェック

```bash
cargo clippy --locked -- -D warnings
./target/debug/fav fmt --check self/compiler.fav
./target/debug/fav fmt --check self/checker.fav
```
