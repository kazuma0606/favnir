# Plan: v102.2.0 — `fav serve`

## 実装ステップ（依存順）

### Step 1: `fav/Cargo.toml` — バージョン更新

`version = "102.1.0"` → `"102.2.0"` に変更する。
`tiny_http = "0.12"` は既に依存に含まれているため追加不要。

### Step 2: `CHANGELOG.md` — エントリ追加（テスト追加より先）

`changelog_has_v102_2_0` テストが driver.rs に追加される前に CHANGELOG を更新する。
最上部に `## [v102.2.0]` エントリを追加する。

### Step 3: `fav/src/main.rs` — `serve` サブコマンド追加

既存の CLI サブコマンド（`run` / `build` / `check` / `fmt` 等）と同じパターンで `serve` を追加する。

```rust
// main.rs のサブコマンド分岐に追加（既存の --port インラインパターンに準拠）
"serve" => {
    let file = args.get(2).cloned().unwrap_or_default();
    let port = args.iter().position(|a| a == "--port")
        .and_then(|i| args.get(i + 1))
        .and_then(|p| p.parse::<u16>().ok())
        .unwrap_or(8080);
    fav_core::cmd_serve(&file, port);
}
```

`parse_flag_u16` ヘルパーは存在しない。`main.rs` 内の既存コマンド（`lsp` / `notebook serve` 等）の
`--port` パース実装を参考に inline で書く。

### Step 4: `fav/src/driver.rs` — `cmd_serve` 実装

```rust
pub fn cmd_serve(file: &str, port: u16) {
    // 1. ファイル読み込み → パース → ApiDecl 収集
    // 2. api 宣言がなければエラー終了
    // 3. 起動メッセージ表示（File / Port / Routes）
    // 4. tiny_http::Server::http("0.0.0.0:<port>") でサーバー起動
    // 5. ループ: request 受信 → method/path マッチ → JSON レスポンス返却
    //    - マッチあり: {"status":"ok","route":"<METHOD> <PATH>"}
    //    - マッチなし: HTTP 404 + {"status":"not_found","path":"<PATH>"}
}
```

#### ルートマッチング実装

- パス分割: `/partners/{id: String}` → セグメント `["partners", "{id: String}"]`
- リクエストパス: `/partners/BP0001` → セグメント `["partners", "BP0001"]`
- マッチ条件: セグメント数が等しく、各セグメントが一致するか `{...}` ワイルドカード

```rust
fn route_matches(route_path: &str, request_path: &str) -> bool {
    let route_segs: Vec<&str> = route_path.split('/').filter(|s| !s.is_empty()).collect();
    let req_segs: Vec<&str> = request_path
        .split('?').next().unwrap_or(request_path)  // クエリパラメータ除去
        .split('/').filter(|s| !s.is_empty()).collect();
    if route_segs.len() != req_segs.len() { return false; }
    route_segs.iter().zip(req_segs.iter()).all(|(r, q)| {
        r.starts_with('{') || r == q
    })
}
```

### Step 5: `fav/src/driver.rs` — `mod v102200_tests` 追加

`mod v102100_tests` の直後に追加する。

```rust
#[cfg(test)]
mod v102200_tests {
    #[test]
    fn cargo_toml_version_is_102_2_0() {
        let src = include_str!("../Cargo.toml");
        assert!(src.contains("version = \"102.2.0\""));
    }

    #[test]
    fn changelog_has_v102_2_0() {
        let src = include_str!("../../CHANGELOG.md");
        assert!(src.contains("102.2.0"));
    }
}
```

また driver.rs 内の旧バージョン文字列を一括更新する:
- `version = \"102.1.0\"` → `version = \"102.2.0\"`（一括 replace_all）
- `content.contains("102.1.0")` → `content.contains("102.2.0")`（bare パターン）

### Step 6: `versions/current.md` — v102.2.0 に更新

- 「最終更新」行を `2026-09-07 (v102.2.0)` に更新
- 「最新安定版」を `v102.2.0 — \`fav serve\` ローカル REST サーバー — 4,329 tests` に更新
- 「進行中バージョン」を `v102.3.0` に更新

### Step 7: ロードマップ更新

`roadmap-v102.1-v103.0.md` / `roadmap-v100.1-v105.0.md` の v102.2.0 行を「完了 ✅」に更新。
テスト数: `4327+2=4329`（実績ベース）。

### Step 8: ビルド & テスト

```bash
cargo build
cargo test -- --test-threads=1
# 期待: 4,329 tests, 0 failures
```

### Step 9: CI チェック

```bash
cargo clippy --locked -- -D warnings
./target/debug/fav fmt --check self/compiler.fav
./target/debug/fav fmt --check self/checker.fav
```
