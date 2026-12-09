# Plan: v102.4.0 — OpenAPI スキーマ自動出力

## 実装ステップ（依存順）

### Step 1: `fav/Cargo.toml` — バージョン更新

`version = "102.3.0"` → `"102.4.0"` に変更する。新規 Cargo 依存なし（JSON は文字列テンプレートで生成）。

### Step 2: `CHANGELOG.md` — エントリ追加（テスト追加より先）

`changelog_has_v102_4_0` テストが driver.rs に追加される前に CHANGELOG を更新する。
最上部に `## [v102.4.0]` エントリを追加する。

### Step 3: `fav/src/main.rs` — `api-spec` サブコマンド追加

既存のサブコマンド分岐（`match args.first().map(String::as_str)` 等）に `"api-spec"` を追加する。
実装前に `main.rs` の先頭付近のサブコマンド分岐を読んで正確な追加箇所を確認する。

```rust
Some("api-spec") => {
    let file = args.iter().skip(2).find(|a| !a.starts_with('-')).cloned().unwrap_or_default();
    let format = args.iter().position(|a| a == "--format")
        .and_then(|i| args.get(i + 1))
        .map(String::as_str)
        .unwrap_or("openapi");
    let out = args.iter().position(|a| a == "--out")
        .and_then(|i| args.get(i + 1))
        .map(String::as_str);
    driver::cmd_api_spec(&file, format, out);
}
```

ヘルプテキストにも `api-spec` を追加する。

### Step 4: `fav/src/driver.rs` — `cmd_api_spec` / `generate_openapi_json` 実装

```rust
fn generate_openapi_json(decls: &[&crate::ast::ApiDecl]) -> String {
    // 全 api 宣言の全ルートを OpenAPI paths オブジェクトに変換する
    // パスパラメータ {param: Type} を {param} と parameters[] に変換する
    // JSON 文字列をテンプレートで構築して返す
}

pub fn cmd_api_spec(file: &str, format: &str, out: Option<&str>) {
    // 1. format チェック（"openapi" 以外は error exit）
    // 2. ファイル読み込み → パース → ApiDecl 収集
    // 3. api 宣言がなければエラー終了
    // 4. generate_openapi_json でスキーマ生成
    // 5. out が Some → ファイル書き出し + "Generated: <file>" 表示
    //    out が None → stdout に出力
}
```

#### `generate_openapi_json` の構造

- `info.title` = 最初の ApiDecl の name
- `paths` オブジェクト: 全宣言の全ルートを `path → method → operation` に展開
  - パスパラメータの変換: `{id: String}` → `{id}`（path 部分）+ `parameters` 配列
  - operationId: `method_path_segments` 形式（例: `get_partners_id`）
- インデント: 2 スペース、改行あり（人間が読める形式）

### Step 5: `fav/src/driver.rs` — `mod v102400_tests` 追加 + バージョン文字列更新

`mod v102300_tests` の直前に `mod v102400_tests` を追加する（または直後でも可）。

```rust
#[cfg(test)]
mod v102400_tests {
    #[test]
    fn cargo_toml_version_is_102_4_0() {
        let src = include_str!("../Cargo.toml");
        assert!(src.contains("version = \"102.4.0\""));
    }

    #[test]
    fn changelog_has_v102_4_0() {
        let src = include_str!("../../CHANGELOG.md");
        assert!(src.contains("102.4.0"));
    }
}
```

バージョン文字列一括更新:
- `version = "102.3.0"` を検索し `version = "102.4.0"` に replace_all: true
- `102.3.0` を replace_all: true（`content.contains(...)` 等の残存パターンを一括更新）

### Step 6: `versions/current.md` — v102.4.0 に更新

- 「最終更新」を `2026-09-08 (v102.4.0)` に更新
- 「最新安定版」を `v102.4.0 — OpenAPI スキーマ自動出力 — 4,333 tests` に更新
- 「進行中バージョン」を `v102.5.0` に更新

### Step 7: ロードマップ更新

`roadmap-v102.1-v103.0.md` / `roadmap-v100.1-v105.0.md` の v102.4.0 行を「完了 ✅」に更新。
テスト数: `4331+2=4333`（実績ベース）。

### Step 8: ビルド & テスト

```bash
cargo build
cargo test -- --test-threads=1
# 期待: 4,333 tests, 0 failures
```

### Step 9: CI チェック

```bash
cargo clippy --locked -- -D warnings
./target/debug/fav fmt --check self/compiler.fav
./target/debug/fav fmt --check self/checker.fav
```
