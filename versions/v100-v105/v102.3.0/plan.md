# Plan: v102.3.0 — Lambda ハンドラ自動生成

## 実装ステップ（依存順）

### Step 1: `fav/Cargo.toml` — バージョン更新

`version = "102.2.0"` → `"102.3.0"` に変更する。新規 Cargo 依存なし（生成対象の Cargo.toml はファイルとして出力するだけで、fav 自体の依存には影響しない）。

### Step 2: `CHANGELOG.md` — エントリ追加（テスト追加より先）

`changelog_has_v102_3_0` テストが driver.rs に追加される前に CHANGELOG を更新する。
最上部に `## [v102.3.0]` エントリを追加する。

### Step 3: `fav/src/main.rs` — `build --target lambda-api` 分岐を追加

`build` サブコマンドの引数パーサー（`while i < args.len()` ループ内の `match args[i].as_str()` ブロック）に
`"--out"` ケースを追加し、`out` 変数に設定する（`-o` と同義）。

```rust
"--out" => {
    if i + 1 < args.len() {
        out = Some(args[i + 1].as_str());
        i += 2;
    } else {
        i += 1;
    }
}
```

次に、ディスパッチ部（`if docker { ... } else if ... { ... } else { cmd_build(...) }` チェーン）の
最後の `else` の直前に `else if` アームを追加する。

```rust
} else if matches!(target, Some("lambda-api")) {
    let f = file.unwrap_or("api.fav");
    let out_dir = out.unwrap_or("lambda-handler");
    driver::cmd_build_lambda_api(f, out_dir);
} else {
    // 既存の cmd_build(...)
```

実装前に `main.rs` の `build` サブコマンドブロックを読んで、引数パーサーとディスパッチの正確な位置を確認する。

### Step 4: `fav/src/driver.rs` — `cmd_build_lambda_api` 実装

```rust
pub fn cmd_build_lambda_api(file: &str, out_dir: &str) {
    // 1. ファイル読み込み → パース → ApiDecl 収集
    // 2. api 宣言がなければエラー終了
    // 3. 出力ディレクトリ構造を作成（out_dir/src/）
    // 4. generate_lambda_main_rs(&api_decls) で src/main.rs を生成
    // 5. generate_lambda_cargo_toml() で Cargo.toml を生成
    // 6. generate_lambda_makefile() で Makefile を生成
    // 7. 生成メッセージを表示
}
```

#### ヘルパー関数

- `generate_lambda_main_rs(decls: &[&ApiDecl]) -> String`
  - `match (method.as_str(), path)` のアームを ApiDecl.routes から生成
  - `{param}` 形式のパスは `p.starts_with("/prefix/")` に変換
- `generate_lambda_cargo_toml() -> String`
  - 固定テンプレートを返す（`lambda_http = "0.10"` / `tokio` / `serde_json`）
- `generate_lambda_makefile() -> String`
  - 固定テンプレートを返す（build / deploy / clean ターゲット）

### Step 5: `fav/src/driver.rs` — `mod v102300_tests` 追加 + バージョン文字列更新

`mod v102200_tests` の直後に追加する。

```rust
#[cfg(test)]
mod v102300_tests {
    #[test]
    fn cargo_toml_version_is_102_3_0() {
        let src = include_str!("../Cargo.toml");
        assert!(src.contains("version = \"102.3.0\""));
    }

    #[test]
    fn changelog_has_v102_3_0() {
        let src = include_str!("../../CHANGELOG.md");
        assert!(src.contains("102.3.0"));
    }
}
```

バージョン文字列一括更新:
- `version = \"102.2.0\"` → `version = \"102.3.0\"`（replace_all: true）
- `content.contains("102.2.0")` → `content.contains("102.3.0")`（bare パターン、replace_all: true）

### Step 6: `versions/current.md` — v102.3.0 に更新

- 「最終更新」を `2026-09-08 (v102.3.0)` に更新
- 「最新安定版」を `v102.3.0 — Lambda ハンドラ自動生成 — 4,331 tests` に更新
- 「進行中バージョン」を `v102.4.0` に更新

### Step 7: ロードマップ更新

`roadmap-v102.1-v103.0.md` / `roadmap-v100.1-v105.0.md` の v102.3.0 行を「完了 ✅」に更新。
テスト数: `4329+2=4331`（実績ベース）。

### Step 8: ビルド & テスト

```bash
cargo build
cargo test -- --test-threads=1
# 期待: 4,331 tests, 0 failures
```

### Step 9: CI チェック

```bash
cargo clippy --locked -- -D warnings
./target/debug/fav fmt --check self/compiler.fav
./target/debug/fav fmt --check self/checker.fav
```
