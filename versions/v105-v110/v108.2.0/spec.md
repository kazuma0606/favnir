# v108.2.0 Spec — LSP v3: Semantic Tokens

Date: 2026-09-14
Status: DRAFT

---

## Background

v108.1.0 で LSP v3 Inlay Hints のスタブを実装した。v108.2.0 では Semantic Tokens のスタブを追加する。
Semantic Tokens は VS Code / Neovim でシンタックスハイライトを強化するプロトコルであり、
キーワード・型名・変数・関数名・Rune 名を意味的に区別してカラーリングすることを目的とする。

本バージョンはスタブ実装（関数定義 + テスト）のみとし、LSP プロトコルとの実統合は後続バージョンで行う。

---

## Goals

1. `lsp_semantic_token_kind` スタブ関数を `fav/src/driver.rs` に追加する。
   - トークン文字列（例: `"stage"`, `"bind"`, `"result"`, `"get"`）を受け取り、
     セマンティックトークン種別文字列（例: `"keyword"`, `"variable"`, `"function"`）を返す。
2. `mod v108200_tests` を `driver.rs` に追加し、2 テストで動作確認する。

---

## API / 関数シグネチャ

```rust
/// v108.2.0: LSP v3 Semantic Tokens — トークン文字列からセマンティックトークン種別を返す（スタブ）
/// NOTE: v108.2.0 はスタブ実装。後続バージョンで LSP textDocument/semanticTokens/full プロトコル統合予定。
pub fn lsp_semantic_token_kind(token: &str) -> &'static str {
    match token {
        "stage" | "bind" | "fn" | "pipeline" | "rune" | "par" | "seq" => "keyword",
        _ => "variable",
    }
}
```

### Semantic Token 対応表（スタブ範囲）

| トークン例 | 種別 |
|---|---|
| `stage`, `bind`, `fn`, `pipeline`, `rune`, `par`, `seq` | `keyword` |
| その他 | `variable` |

> NOTE: ロードマップには `"get"` を `function` 種別として示す例があるが、本バージョンはスタブ実装のため
> `function` 種別は省略している。`"get"` は `"variable"` にフォールバックする。
> LSP プロトコル本統合時（後続バージョン）に `function` 種別を追加する。

---

## テスト

```rust
#[cfg(test)]
mod v108200_tests {
    #[test]
    fn lsp_semantic_tokens_function_defined() {
        let src = std::fs::read_to_string("src/driver.rs")
            .expect("src/driver.rs should be readable");
        assert!(
            src.contains("semantic_token"),
            "driver.rs should define semantic_token function"
        );
    }
    #[test]
    fn lsp_semantic_tokens_keyword_kind() {
        assert_eq!(super::lsp_semantic_token_kind("stage"), "keyword");
        assert_eq!(super::lsp_semantic_token_kind("result"), "variable");
    }
}
```

---

## Success Criteria

- `lsp_semantic_token_kind` が `fav/src/driver.rs` に存在する
- `cargo test v108200 --bin fav` が 2/2 PASS
- `cargo test -j8 -- --test-threads=1` で 4,460 passed, 0 failures
- `CHANGELOG.md` に `[v108.2.0]` エントリが存在する
- `versions/current.md` が v108.2.0 を指している
- `versions/roadmap/roadmap-v108.1-v109.0.md` の v108.2.0 行が「完了」
- `versions/roadmap/roadmap-v105.1-v110.0.md` の v108.2.0 行が「完了」

---

## Files to Modify

| ファイル | 変更内容 |
|---|---|
| `fav/src/driver.rs` | `lsp_semantic_token_kind` 関数追加 + `mod v108200_tests` 追加 |
| `CHANGELOG.md` | v108.2.0 エントリ追加 |
| `versions/current.md` | 最新安定版・進行中バージョン更新 |
| `versions/roadmap/roadmap-v108.1-v109.0.md` | v108.2.0 行を「完了」に更新 |
| `versions/roadmap/roadmap-v105.1-v110.0.md` | v108.2.0 行を「完了」に更新 |
