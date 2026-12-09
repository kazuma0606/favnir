# v106.8.0 Spec — コンパイル時定数（`const` 定義・スタブ）

Date: 2026-09-13
Status: 計画中

---

## Background

v106.7.0 で `derive.fav`（宣言的トレイト導出スタブ）を追加した。
v106.8.0 では Language Power 2.0 スプリントの第 8 弾として、コンパイル時定数定義を提供する `const_def.fav` Rune を追加する。

> **注**: v106.6.0（型エイリアス強化）は引き続きスキップ中。ベーステスト数は v106.7.0 完了時点の 4,426。

将来的には `ast.rs`/`parser.rs` に `const` キーワード構文を追加し、`checker.rs` でコンパイル時定数の型チェックを実装するが、v106.8.0 は Rune 関数レベルのスタブ実装とし、後続バージョンで言語・VM レベルに昇格させる。

---

## Goals

1. `runes/sap-odata/const_def.fav` を新規作成する
2. `public fn const_define` — 定数名と値を受け取りスタブ定義文字列を返す
3. `public fn const_resolve` — 定数名を受け取りスタブ解決文字列を返す
4. `fav/src/driver.rs` に `mod v106800_tests`（2 tests）を追加する
5. `CHANGELOG.md` に v106.8.0 エントリを追加する

---

## API 例

```favnir
-- const_def.fav（v106.8.0 スタブ実装）

-- NOTE: v106.8.0 はスタブ実装。後続バージョンで `const` キーワード構文（ast.rs/parser.rs 拡張）と
--       checker.rs のコンパイル時定数型チェックに昇格予定。
public fn const_define(name: String, value: String) -> String {
    "const " ++ name ++ " = " ++ value
}

-- NOTE: v106.8.0 はスタブ実装。後続バージョンでコンパイル時定数テーブルから値を参照する
--       実装に昇格予定。
public fn const_resolve(name: String) -> String {
    "resolve(" ++ name ++ ")"
}
```

将来の `const` 構文（後続バージョン実装予定）:

```favnir
const SAP_BP_ENDPOINT   = "/A_BusinessPartner"
const SAP_ORDER_ENDPOINT = "/A_SalesOrder"
const DEFAULT_TOP        = 100

stage FetchBP {
  bind result <- ctx.sap.get(SAP_BP_ENDPOINT ++ "?$top=" ++ Int.to_string(DEFAULT_TOP))
  Result.ok(result)
}
```

---

## Error Codes

なし（v106.8.0 はスタブ実装のためエラーコード不要）

---

## Success Criteria

- `runes/sap-odata/const_def.fav` に `public fn const_define` が存在する
- `runes/sap-odata/const_def.fav` に `public fn const_resolve` が存在する
- `cargo test v106800` が 2/2 PASS
- `cargo test -- --test-threads=1` で 4,428 passed, 0 failures
- `CHANGELOG.md` に v106.8.0 エントリが存在する
- `versions/current.md` が v106.8.0 を指していること
- `roadmap-v106.1-v107.0.md` の v106.8.0 行が「完了」であること
- `roadmap-v105.1-v110.0.md` の v106.8.0 行が「完了」であること
- `cargo clippy --locked -- -D warnings` が pass する
- `./target/debug/fav fmt --check self/compiler.fav` が pass する
- `./target/debug/fav fmt --check self/checker.fav` が pass する

---

## Files to Modify

| ファイル | 変更内容 |
|---|---|
| `runes/sap-odata/const_def.fav` | 新規作成（`const_define` / `const_resolve`） |
| `fav/src/driver.rs` | `mod v106800_tests` 追加（2 tests） |
| `CHANGELOG.md` | v106.8.0 エントリ追加 |
| `versions/current.md` | 最終更新・最新安定版・進行中バージョンを v106.8.0 に更新 |
| `versions/roadmap/roadmap-v106.1-v107.0.md` | v106.8.0 行を「完了」に更新 |
| `versions/roadmap/roadmap-v105.1-v110.0.md` | v106.8.0 行を「完了」に更新 |

> **注**: `fav/src/ast.rs` / `fav/src/frontend/parser.rs` への `const` キーワード構文追加、および `fav/src/middle/checker.rs` へのコンパイル時定数型チェック実装は後続バージョンに先送り。v106.8.0 は Rune スタブとして先行提供する。
