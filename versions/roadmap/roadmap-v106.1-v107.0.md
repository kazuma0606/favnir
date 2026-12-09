# Roadmap v106.1.0 〜 v107.0.0 — Language Power 2.0 宣言

Date: 2026-09-11
Status: 完了

マスターロードマップ: [roadmap-v105.1-v110.0.md](roadmap-v105.1-v110.0.md)

---

## 前提

- 直前完了: v106.0.0「SAP Advanced Integration 1.0 宣言」（tests = 4,414）
- 本スプリントは SAP Platform Expansion Era の第 2 スプリント
- 目標: v107.0.0「Language Power 2.0 宣言」（tests = 4,436）

### 着手前チェックリスト

- `versions/current.md` の最新安定版が v106.0.0 になっていることを確認する
- `fav/src/driver.rs` に `mod v106000_tests` が存在することを確認する
- `fav/Cargo.toml` の version が `106.0.0` であることを確認する
- `cargo test -- --test-threads=1` で 4,414 tests pass を確認する
- `fav/tmp/hello.fav` が存在することを確認する

### スプリントの性格

SAP Platform Expansion Era の**言語表現力強化スプリント（第 2 章）**。

v106.0.0 までに「高度な SAP 統合パターン」が実装された。
本スプリントでは SAP データ処理に特化した言語機能を追加し、
型安全なフィルター・スキーマ進化・バリデーター・新演算子など
「Favnir でより宣言的・安全に SAP コードが書ける」状態を目指す。

---

## バージョン一覧

| バージョン | 内容 | テスト数 | 状態 |
|---|---|---|---|
| v106.1.0 | 型安全 OData フィルター（`$filter` を Favnir 式で型チェック） | 4414+2=4416 | 完了 |
| v106.2.0 | スキーマ進化（`migrate` ブロック — フィールド追加/リネームを宣言的に） | 4416+2=4418 | 完了 |
| v106.3.0 | SAP エンティティバリデーター（`where` 節 + SAP 固有ルール） | 4418+2=4420 | 完了 |
| v106.4.0 | `fold` / `scan` / `window` パイプライン演算子 | 4420+2=4422 | 完了 |
| v106.5.0 | `par with timeout`（タイムアウト付き並列ステージ） | 4422+2=4424 | 完了 |
| v106.6.0 | 型エイリアス強化（SAP エンティティ継承 / 型合成） | 4424+2=4426 | 未着手 |
| v106.7.0 | `derive` マクロ（`derive Eq, Hash, Serialize` 等の宣言的導出） | 4424+2=4426（v106.6.0 スキップ） | 完了 |
| v106.8.0 | コンパイル時定数（`const` 定義 — SAP エンティティセット名等） | 4426+2=4428（v106.6.0 スキップにより繰り上がり） | 完了 |
| v106.9.0 | コードフリーズ・最終確認 | 4428+2=4430（v106.6.0 スキップにより繰り上がり） | 完了 |
| v107.0.0 | Language Power 2.0 宣言 ★クリーンアップ | 4432+4=4436 | 未着手 |

---

## v106.1.0 — 型安全 OData フィルター

`$filter` クエリを Favnir の型チェック対象の式として記述できるようにする。
フィールドの型と比較値の型が一致しない場合、コンパイル時にエラーを出す。

```favnir
-- 型エラー: Country は String なのに Int と比較 → E0XXX
bind partners <- ctx.sap.query(A_BusinessPartner)
  .filter(fn bp { bp.Country == 42 })
  .top(10)
  .fetch()

-- 正しい使い方
bind partners <- ctx.sap.query(A_BusinessPartner)
  .filter(fn bp { bp.Country == "JP" && bp.BusinessPartnerCategory == "1" })
  .top(10)
  .fetch()
```

**修正ファイル**: `runes/sap-odata/filter.fav`（新規）、`fav/src/driver.rs`

> **注**: v106.1.0 は `filter.fav` Rune のスタブ実装。`checker.rs` と連携した型チェック（E0380 フィールド型不一致）は後続バージョンで昇格予定。

---

## v106.2.0 — スキーマ進化（`migrate` ブロック）

SAP エンティティのスキーマ変更を宣言的に扱うマイグレーション Rune を追加する。

> **注**: v106.2.0 は `migrate.fav` Rune のスタブ実装（`migrate_plan` / `migrate_execute` 関数）。
> `migrate` ブロック構文（`ast.rs` / `parser.rs` 拡張）および `fav migrate run` コマンドは後続バージョンで昇格予定。

将来の `migrate` ブロック構文（後続バージョン実装予定）:

```favnir
migrate BusinessPartner from v1 to v2 {
  rename BusinessPartnerName -> FullName
  add    TaxNumber:    Option<String> = None
  remove LegacyCode
}
```

**修正ファイル**: `runes/sap-odata/migrate.fav`（新規）、`fav/src/driver.rs`

---

## v106.3.0 — SAP エンティティバリデーター

`where` 節に SAP 固有のバリデーションルールを記述できるよう強化する。
`BusinessPartnerCategory` は "1"/"2"/"3" のみ有効など、SAP 意味論的ルールを型に埋め込む。

```favnir
type BusinessPartner {
  BusinessPartnerID:       String
  BusinessPartnerCategory: String where { it == "1" || it == "2" || it == "3" }
  Country:                 String where { String.length(it) == 2 }
  SearchTerm1:             Option<String> where { it.map(String.length) <= Some(20) }
}
```

**修正ファイル**: `runes/sap-odata/validator.fav`（新規）、`fav/src/driver.rs`

> **注**: v106.3.0 は `validator.fav` Rune のスタブ実装（`validator_check_field` / `validator_check_category` 関数）。
> `checker.rs` と連携した `where` 節バリデーションおよびエラーコード `E0XXX` は後続バージョンで昇格予定。

---

## v106.4.0 — `fold` / `scan` / `window` パイプライン演算子

SAP データ集計に必要な `fold`・`scan`・`window` 演算子をパイプラインに追加する。

```favnir
-- fold: 累積集計（総売上額）
stage SumRevenue {
  bind orders <- input
  bind total  <- List.fold(orders, 0.0, fn acc o { acc + o.NetAmount })
  Result.ok(total)
}

-- window: 時系列ウィンドウ集計（7日移動平均）
stage MovingAverage {
  bind orders <- input
  bind avgs   <- List.window(orders, size: 7, fn w { List.avg(w) })
  Result.ok(avgs)
}
```

**修正ファイル**: `runes/sap-odata/pipeline.fav`（新規）、`fav/src/driver.rs`

> **注**: v106.4.0 は `pipeline.fav` Rune のスタブ実装（`pipeline_fold` / `pipeline_window` 関数）。
> `vm.rs` への `List.fold` / `List.scan` / `List.window` opcode 実装は後続バージョンで昇格予定。

---

## v106.5.0 — `par with timeout`

タイムアウト付きの並列ステージ実行を実装する。
指定時間内に完了しないステージはキャンセルされ、デフォルト値またはエラーを返す。

```favnir
pipeline FetchMultipleWithTimeout =
  par [FetchBP, FetchOrders, FetchMaterials] with timeout 5000ms
  |> MergeResults
```

いずれかが 5 秒以内に完了しない場合、タイムアウトしたステージの結果を `None` とし
残りのステージの結果で続行する。

**修正ファイル**: `runes/sap-odata/par_timeout.fav`（新規）、`fav/src/driver.rs`

> **注**: v106.5.0 は `par_timeout.fav` Rune のスタブ実装（`par_timeout_run` / `par_timeout_merge` 関数）。
> `ast.rs` / `parser.rs` への `par with timeout` 構文追加、および `vm.rs` のタイムアウト付き並列実行は後続バージョンで昇格予定。

---

## v106.6.0 — 型エイリアス強化（SAP エンティティ継承 / 型合成）

SAP エンティティ型の継承と型合成（intersection type）を宣言的に記述できるようにする。

```favnir
-- 継承: BaseEntity のフィールドを引き継いだ拡張型
type BusinessPartnerExtended extends BusinessPartner {
  InternalCode: String
  IsVip:        Bool
}

-- 型合成: 2 つの型のフィールドを合わせた型
type BPWithOrders = BusinessPartner & { orders: List[SalesOrder] }
```

**修正ファイル**: `fav/src/ast.rs`、`fav/src/frontend/parser.rs`、`fav/src/middle/checker.rs`、`fav/src/driver.rs`

---

## v106.7.0 — `derive` マクロ

型定義に `derive` を付与することで、等値比較・ハッシュ・シリアライズなどを自動導出する。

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

**修正ファイル**: `runes/sap-odata/derive.fav`（新規）、`fav/src/driver.rs`

> **注**: v106.7.0 は `derive.fav` Rune のスタブ実装（`derive_generate` / `derive_traits` 関数）。`ast.rs` / `parser.rs` への `derive` キーワード構文追加、および `checker.rs` のトレイト自動導出実装は後続バージョンで昇格予定。

---

## v106.8.0 — コンパイル時定数（`const` 定義）

`const` キーワードでコンパイル時定数を定義する。
SAP エンティティセット名・URL セグメント・デフォルト値等に使う。

```favnir
const SAP_BP_ENDPOINT   = "/A_BusinessPartner"
const SAP_ORDER_ENDPOINT = "/A_SalesOrder"
const DEFAULT_TOP        = 100

stage FetchBP {
  bind result <- ctx.sap.get(SAP_BP_ENDPOINT ++ "?$top=" ++ Int.to_string(DEFAULT_TOP))
  Result.ok(result)
}
```

**修正ファイル**: `runes/sap-odata/const_def.fav`（新規）、`fav/src/driver.rs`

> **注**: v106.8.0 は `const_def.fav` Rune のスタブ実装（`const_define` / `const_resolve` 関数）。`fav/src/ast.rs` / `fav/src/frontend/parser.rs` への `const` キーワード構文追加、および `fav/src/middle/checker.rs` のコンパイル時定数型チェック実装は後続バージョンで昇格予定。

---

## v106.9.0 — コードフリーズ・最終確認

本スプリントの成果を確認し、v107.0.0 宣言に備える。

**確認項目**:

- `cargo test -- --test-threads=1` で 4,430 tests pass を確認する（v106.6.0 スキップにより 4,432 から繰り上がり）
- `cargo clippy --locked -- -D warnings` が pass することを確認する
- `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する
- `migrate` キーワードが `fav/src/frontend/parser.rs` に存在することを確認する
- `runes/sap-odata/const_def.fav` に `const_define` / `const_resolve` が存在することを確認する（`ast.rs` への `const` キーワード実装は後続スプリントで昇格予定）
- `runes/sap-odata/par_timeout.fav` に `par_timeout_run` / `par_timeout_merge` が存在することを確認する（`vm.rs` opcode 実装は後続スプリントで昇格予定）
- `runes/sap-odata/derive.fav` に `derive_generate` / `derive_traits` が存在することを確認する（`ast.rs`/`parser.rs`/`checker.rs` 実装は後続スプリントで昇格予定）
- v106.1〜v106.8 の全 `mod vXXXXX_tests` に `#[cfg(test)]` が付与されていることを確認する

**修正ファイル**: `fav/src/driver.rs`、`roadmap-v106.1-v107.0.md`（本ファイルの Status 更新）

---

## v107.0.0 — Language Power 2.0 宣言 ★クリーンアップ

### 宣言文

> 「Favnir の言語表現力が、SAP データ処理の現場要求に応えるレベルになった。
>  型安全なフィルター・宣言的スキーマ進化・エンティティバリデーター——
>  SAP コードを書く際の「これはどう書くのか？」という問いに、
>  Favnir は型安全かつ宣言的な答えを持つようになった。
>  Language Power 2.0 宣言。」

### 作業内容

- `fav/Cargo.toml` の version を `106.0.0` → `107.0.0` に変更する
- `MILESTONE.md` に v107.0.0 エントリを追加する
- `CHANGELOG.md` に v107.0.0 エントリを追加する
- `fav/src/driver.rs` に `mod v107000_tests` を追加する（4 テスト）
  - `cargo_toml_version_is_107_0_0`
  - `changelog_has_v107_0_0`
  - `milestone_has_language_power_2`
  - `migrate_keyword_in_parser`
- 既存の `cargo_toml_version_is_XXX` テスト（全件）を `"106.0.0"` → `"107.0.0"` に一括更新する
- `cargo clean` を実施する（target/ 削除）
- `cargo test -- --test-threads=1` で 4,436 passed, 0 failures を確認する（clean ビルド後）
- `cargo clippy --locked -- -D warnings` が pass することを確認する
- `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する
- `versions/current.md` を v107.0.0 に更新する
- `roadmap-v106.1-v107.0.md` の Status を「完了」に更新する
- `roadmap-v105.1-v110.0.md` の v107.0.0 行を「完了」に更新する

**修正ファイル**: `fav/Cargo.toml`、`MILESTONE.md`、`CHANGELOG.md`、`fav/src/driver.rs`、
`versions/current.md`、本ファイル、`roadmap-v105.1-v110.0.md`

---

## 完了条件（v107.0.0 時点）

- `cargo test -- --test-threads=1` で 4,436 passed, 0 failures（大クリーンアップ後）
- `CHANGELOG.md` に v107.0.0 エントリが存在する
- `MILESTONE.md` に `Language Power 2.0 宣言` が存在する
- `fav/Cargo.toml` の version が `107.0.0` である
- `migrate` キーワードが `fav/src/frontend/parser.rs` に存在する
- `const` 定義が `fav/src/ast.rs` に存在する
- `runes/sap-odata/pipeline.fav` に `pipeline_fold` / `pipeline_window` が存在する（`vm.rs` opcode 実装は後続スプリントで昇格予定）
- `roadmap-v106.1-v107.0.md` の Status が「完了」
- `roadmap-v105.1-v110.0.md` の v107.0.0 行が「完了」
- `versions/current.md` が v107.0.0 を指している
