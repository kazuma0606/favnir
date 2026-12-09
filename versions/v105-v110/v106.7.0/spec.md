# v106.7.0 Spec — `derive` マクロ（宣言的トレイト導出・スタブ）

Date: 2026-09-13
Status: 計画中

---

## Background

v106.5.0 で `par_timeout.fav`（タイムアウト付き並列ステージ）を追加した。
v106.7.0 では Language Power 2.0 スプリントの第 7 弾として、型定義への `derive` マクロ宣言を提供する `derive.fav` Rune を追加する。

> **注**: v106.6.0（型エイリアス強化）は本スプリントでスキップし、v106.7.0 を直接実装する。
> そのためベーステスト数は v106.5.0 完了時点の 4,424 となる。

将来的には `ast.rs`/`parser.rs` に `derive` キーワード構文を追加し、`checker.rs` でトレイト自動導出を実装するが、v106.7.0 は Rune 関数レベルのスタブ実装とし、後続バージョンで言語・VM レベルに昇格させる。

---

## Goals

1. `runes/sap-odata/derive.fav` を新規作成する
2. `public fn derive_generate` — 型名とトレイトリストを受け取りスタブ導出コードを返す
3. `public fn derive_traits` — 型名に紐づくトレイト一覧を返すスタブ
4. `fav/src/driver.rs` に `mod v106700_tests`（2 tests）を追加する
5. `CHANGELOG.md` に v106.7.0 エントリを追加する

---

## API 例

```favnir
-- derive.fav（v106.7.0 スタブ実装）

-- NOTE: v106.7.0 はスタブ実装。後続バージョンで `derive` キーワード構文（ast.rs/parser.rs 拡張）と
--       checker.rs のトレイト自動導出に昇格予定。
public fn derive_generate(ty_name: String, traits: String) -> String {
    "derive(" ++ traits ++ ") for " ++ ty_name
}

-- NOTE: v106.7.0 はスタブ実装。後続バージョンで型定義に付与された derive 属性を
--       checker.rs が解析してトレイト実装を自動生成する実装に昇格予定。
public fn derive_traits(ty_name: String) -> String {
    ty_name ++ ": [Eq, Hash, Serialize, Deserialize]"
}
```

将来の `derive` 構文（後続バージョン実装予定）:

```favnir
derive Eq, Hash, Serialize, Deserialize
type BusinessPartner {
  BusinessPartnerID:   String
  BusinessPartnerName: String
  Country:             String
}
```

`derive Serialize` により `Json.encode(bp)` が型安全に使える。
`derive Eq` により `List.dedup` や `Map.from_list` が使える。

---

## Error Codes

なし（v106.7.0 はスタブ実装のためエラーコード不要）

---

## Success Criteria

- `runes/sap-odata/derive.fav` に `public fn derive_generate` が存在する
- `runes/sap-odata/derive.fav` に `public fn derive_traits` が存在する
- `cargo test v106700` が 2/2 PASS
- `cargo test -- --test-threads=1` で 4,426 passed, 0 failures
- `CHANGELOG.md` に v106.7.0 エントリが存在する
- `versions/current.md` が v106.7.0 を指していること
- `roadmap-v106.1-v107.0.md` の v106.7.0 行が「完了」であること
- `roadmap-v105.1-v110.0.md` の v106.7.0 行が「完了」であること
- `cargo clippy --locked -- -D warnings` が pass する
- `./target/debug/fav fmt --check self/compiler.fav` が pass する
- `./target/debug/fav fmt --check self/checker.fav` が pass する

---

## Files to Modify

| ファイル | 変更内容 |
|---|---|
| `runes/sap-odata/derive.fav` | 新規作成（`derive_generate` / `derive_traits`） |
| `fav/src/driver.rs` | `mod v106700_tests` 追加（2 tests） |
| `CHANGELOG.md` | v106.7.0 エントリ追加 |
| `versions/current.md` | 最終更新・最新安定版・進行中バージョンを v106.7.0 に更新 |
| `versions/roadmap/roadmap-v106.1-v107.0.md` | v106.7.0 行を「完了」に更新 |
| `versions/roadmap/roadmap-v105.1-v110.0.md` | v106.7.0 行を「完了」に更新 |

> **注**: `fav/src/ast.rs` / `fav/src/frontend/parser.rs` への `derive` キーワード構文追加、および `fav/src/middle/checker.rs` へのトレイト自動導出実装は後続バージョンに先送り。v106.7.0 は Rune スタブとして先行提供する。
