# v108.6.0 Spec — `fav repl` SAP モード

Date: 2026-09-15
Status: DRAFT

---

## Background

v9.10.0 で `fav repl`（インタラクティブ REPL）を実装した。v108.6.0 では `fav repl --sap` で
SAP コンテキストを持つ REPL を起動するスタブを追加する。
`ctx.sap.get()` を REPL から直接呼び出して SAP OData レスポンスを確認できることを目指す。

本バージョンはスタブ実装（バナー生成関数 + テスト）のみとし、
CLI コマンドへの本統合は後続バージョンで行う。

---

## Goals

1. `repl_sap_banner` スタブ関数を `fav/src/driver.rs` に追加する。
   - SAP REPL 起動時のバナー文字列（SAP_BASE_URL・起動メッセージ）を生成して返す。
2. `mod v108600_tests` を `driver.rs` に追加し、2 テストで動作確認する。

---

## API / 関数シグネチャ

```rust
/// v108.6.0: `fav repl` SAP モード — SAP REPL 起動バナーを生成する（スタブ）
/// NOTE: v108.6.0 はスタブ実装。後続バージョンで fav repl --sap CLI コマンドと統合予定。
pub fn repl_sap_banner(base_url: &str) -> String {
    format!(
        "Favnir REPL (SAP mode) v108.0.0\nSAP_BASE_URL: {}\nType :help for commands, :quit to exit.",
        base_url
    )
}
// NOTE: バナー内の "v108.0.0" は Cargo.toml 宣言バージョンに合わせたハードコード値。
// 次の宣言バージョン（v109.0.0 等）へ移行する際はバナー文字列も更新すること。
```

### ロードマップの REPL 起動例

```bash
$ fav repl --sap

Favnir REPL (SAP mode) v108.0.0
SAP_BASE_URL: http://localhost:3000
Type :help for commands, :quit to exit.

>> ctx.sap.get("/A_BusinessPartner?$top=3")
Ok([{"BusinessPartnerID": "1000001", ...}, ...])

>> :type ctx.sap
SapClient { base_url: String, auth: SapAuth }

>> bind partners <- ctx.sap.get("/A_BusinessPartner?$top=3")
Ok(partners: String)

>> :quit
```

---

## テスト

```rust
#[cfg(test)]
mod v108600_tests {
    #[test]
    fn repl_sap_function_defined() {
        let src = std::fs::read_to_string("src/driver.rs")
            .expect("src/driver.rs should be readable");
        assert!(
            src.contains("pub fn repl_sap_banner"),
            "driver.rs should define repl_sap_banner function"
        );
    }
    #[test]
    fn repl_sap_banner_contains_sap_mode() {
        let banner = super::repl_sap_banner("http://localhost:3000");
        assert!(banner.contains("SAP mode"), "banner should contain SAP mode label");
        assert!(banner.contains("http://localhost:3000"), "banner should contain base_url");
    }
}
```

---

## Success Criteria

- `repl_sap_banner` が `fav/src/driver.rs` に存在する
- `cargo test v108600 --bin fav` が 2/2 PASS
- `cargo test -j8 -- --test-threads=1` で 4,468 passed, 0 failures
- `CHANGELOG.md` に `[v108.6.0]` エントリが存在する
- `versions/current.md` が v108.6.0 を指している
- `versions/roadmap/roadmap-v108.1-v109.0.md` の v108.6.0 行が「完了」
- `versions/roadmap/roadmap-v105.1-v110.0.md` の v108.6.0 行が「完了」

---

## Files to Modify

| ファイル | 変更内容 |
|---|---|
| `fav/src/driver.rs` | `repl_sap_banner` 関数追加 + `mod v108600_tests` 追加 |
| `CHANGELOG.md` | v108.6.0 エントリ追加 |
| `versions/current.md` | 最新安定版・進行中バージョン・次に切る版・インストールコマンド更新 |
| `versions/roadmap/roadmap-v108.1-v109.0.md` | v108.6.0 行を「完了」に更新 |
| `versions/roadmap/roadmap-v105.1-v110.0.md` | v108.6.0 行を「完了」に更新 |
