# v108.3.0 Spec — LSP v3: Rename Symbol

Date: 2026-09-15
Status: DRAFT

---

## Background

v108.2.0 で LSP v3 Semantic Tokens のスタブを実装した。v108.3.0 では Rename Symbol のスタブを追加する。
Rename Symbol は VS Code / Neovim で `F2` キーを押すと変数・型・関数名を全参照箇所で一括リネームする
LSP プロトコル機能（`textDocument/rename`）であり、リファクタリング支援の中核をなす。

本バージョンはスタブ実装（関数定義 + テスト）のみとし、LSP プロトコルとの実統合は後続バージョンで行う。

---

## Goals

1. `lsp_rename_symbol` スタブ関数を `fav/src/driver.rs` に追加する。
   - 旧名（`old_name`）・新名（`new_name`）・ソースコード文字列（`source`）を受け取り、
     `old_name` を `new_name` で置換した結果文字列を返す。
2. `mod v108300_tests` を `driver.rs` に追加し、2 テストで動作確認する。

---

## API / 関数シグネチャ

```rust
/// v108.3.0: LSP v3 Rename Symbol — ソース文字列中の旧名を新名で一括置換する（スタブ）
/// NOTE: v108.3.0 はスタブ実装。後続バージョンで LSP textDocument/rename プロトコル統合予定。
pub fn lsp_rename_symbol(old_name: &str, new_name: &str, source: &str) -> String {
    source.replace(old_name, new_name)
}
```

### 動作例

```
-- 入力
old_name: "result"
new_name: "bp_data"
source:
  "bind result <- ctx.sap.get(\"/A_BusinessPartner?$top=10\")\nctx.io.println(result)"

-- 出力
"bind bp_data <- ctx.sap.get(\"/A_BusinessPartner?$top=10\")\nctx.io.println(bp_data)"
```

---

## テスト

```rust
#[cfg(test)]
mod v108300_tests {
    #[test]
    fn lsp_rename_symbol_function_defined() {
        let src = std::fs::read_to_string("src/driver.rs")
            .expect("src/driver.rs should be readable");
        assert!(
            src.contains("pub fn lsp_rename_symbol"),
            "driver.rs should define lsp_rename_symbol function"
        );
    }
    #[test]
    fn lsp_rename_symbol_replaces_name() {
        let source = "bind result <- ctx.sap.get(\"/A_BusinessPartner\")\nctx.io.println(result)";
        let renamed = super::lsp_rename_symbol("result", "bp_data", source);
        assert!(renamed.contains("bp_data"), "renamed source should contain new name");
        assert!(!renamed.contains("result"), "renamed source should not contain old name");
    }
}
```

---

## Success Criteria

- `lsp_rename_symbol` が `fav/src/driver.rs` に存在する
- `cargo test v108300 --bin fav` が 2/2 PASS
- `cargo test -j8 -- --test-threads=1` で 4,462 passed, 0 failures
- `CHANGELOG.md` に `[v108.3.0]` エントリが存在する
- `versions/current.md` が v108.3.0 を指している
- `versions/roadmap/roadmap-v108.1-v109.0.md` の v108.3.0 行が「完了」
- `versions/roadmap/roadmap-v105.1-v110.0.md` の v108.3.0 行が「完了」

---

## Files to Modify

| ファイル | 変更内容 |
|---|---|
| `fav/src/driver.rs` | `lsp_rename_symbol` 関数追加 + `mod v108300_tests` 追加 |
| `CHANGELOG.md` | v108.3.0 エントリ追加 |
| `versions/current.md` | 最新安定版・進行中バージョン・次に切る版・インストールコマンド更新 |
| `versions/roadmap/roadmap-v108.1-v109.0.md` | v108.3.0 行を「完了」に更新 |
| `versions/roadmap/roadmap-v105.1-v110.0.md` | v108.3.0 行を「完了」に更新 |
