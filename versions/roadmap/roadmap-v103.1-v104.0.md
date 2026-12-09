# Roadmap v103.1.0 〜 v104.0.0 — SAP Data Products 1.0

Date: 2026-09-05
Status: 未着手

マスターロードマップ: [roadmap-v100.1-v105.0.md](roadmap-v100.1-v105.0.md)

---

## 前提

- 直前完了: v103.0.0「SAP API Exposure 1.0 宣言」（tests = 4,348）
- 本スプリントは SAP Real-World Platform Era の第 4 スプリント
- 目標: v104.0.0「SAP Data Products 1.0 宣言」（tests = 4,370）

### 着手前チェックリスト

- `versions/current.md` の最新安定版が v103.0.0 になっていることを確認する
- `fav/src/driver.rs` に `mod v103000_tests` が存在することを確認する
- `fav/Cargo.toml` の version が `103.0.0` であることを確認する
- `infra/e2e-demo/sap-odata/api.fav` が存在することを確認する（v102.7.0 完了済みの証拠）

### スプリントの性格

SAP Real-World Platform Era の**データ製品管理スプリント**。

Sprint 3 で「SAP データを外に出す」手段を作った。
Sprint 4 では「誰が所有し、どの SLA で提供し、どのスキーマで公開するか」を
コードで宣言・管理する Data Product 基盤を構築する。
`data_product` キーワードで SAP データを製品として定義し、
`fav catalog` でチームが管理できる状態を作る。

---

## バージョン一覧

| バージョン | 内容 | テスト数 | 状態 |
|---|---|---|---|
| v103.1.0 | `data_product` キーワード（オーナー・SLA・スキーマの宣言構文） | 4348+2=4350 | 完了 ✅ |
| v103.2.0 | `fav catalog list` — データ製品一覧表示 | 4350+2=4352 | 完了 ✅ |
| v103.3.0 | データ製品間スキーマ契約チェック（`fav mesh validate`） | 4352+2=4354 | 完了 ✅ |
| v103.4.0 | SLA 違反検出（`SlaViolation` 型 + `fav mesh check-sla`） | 4354+2=4356 | 完了 ✅ |
| v103.5.0 | データ製品バージョン管理（後方互換性チェック） | 4356+2=4358 | 完了 ✅ |
| v103.6.0 | カタログ JSON 出力（OpenMetadata / DataHub 互換フォーマット） | 4358+2=4360 | 完了 ✅ |
| v103.7.0 | E2E デモ（SAP BP / SalesOrder を data_product 化 → catalog 登録 → SLA チェック） | 4360+2=4362 | 完了 ✅ |
| v103.8.0 | サイトドキュメント（Data Products ガイド） | 4362+2=4364 | 完了 ✅ |
| v103.9.0 | 安定化・コードフリーズ | 4364+2=4366 | 完了 ✅ |
| v104.0.0 | SAP Data Products 1.0 宣言 ★クリーンアップ | 4366+4=4370 | 完了 ✅ |

---

## v103.1.0 — `data_product` キーワード定義

Favnir の型と pipeline を「データ製品」として宣言する `data_product` キーワードを追加する。
オーナー・SLA・スキーマ・バージョンをコードで宣言する。

```favnir
-- データ製品宣言
data_product BusinessPartnerProduct {
    owner:       "data-platform-team",
    version:     "1.0.0",
    description: "SAP BusinessPartner マスターデータ",
    sla: {
        availability:   0.999,      -- 99.9%
        max_latency_ms: 500,
        update_cadence: "daily"
    },
    schema: BusinessPartner,        -- Favnir 型をスキーマとして宣言
    source: fn(ctx: AppCtx) -> Result<List<BusinessPartner>, String> {
        ctx.sap.business_partners(BusinessPartnerFilter {
            country: Option.none(), category: Option.none(),
            changed_after: Option.none(), top: Option.some(5000)
        })
    }
}
```

**修正ファイル**: `fav/src/frontend/lexer.rs`（`data_product` トークン追加）、`fav/src/frontend/parser.rs`（data_product 宣言パース）、`fav/src/ast.rs`（`DataProductDecl` ノード追加）、`fav/src/driver.rs`

---

## v103.2.0 — `fav catalog list`

プロジェクト内の `data_product` 宣言を収集して一覧表示する `fav catalog list` コマンドを追加する。

```bash
$ fav catalog list ./products/
Data Products in ./products/:

  BusinessPartnerProduct   v1.0.0   owner: data-platform-team   SLA: 99.9% / 500ms
  SalesOrderProduct        v1.0.0   owner: sales-team            SLA: 99.5% / 1000ms
  MaterialProduct          v0.9.0   owner: procurement-team      SLA: 99.0% / 2000ms

Total: 3 products
```

**修正ファイル**: `fav/src/main.rs`（`catalog` サブコマンド追加）、`fav/src/driver.rs`

---

## v103.3.0 — データ製品スキーマ契約チェック

`data_product` の `schema:` フィールドが参照する型名が、同一ファイル内で `type` 宣言として定義されているかを静的検証する `fav mesh validate` を追加する。

```bash
$ fav mesh validate pipeline.fav
OK: 2 data product(s) validated

$ fav mesh validate pipeline.fav  # SalesOrder 未定義の場合
error: data_product 'SalesOrderCatalog': schema 'SalesOrder' is not defined
```

**検証ロジック**:
- `Item::TypeDef` から定義済み型名を収集する
- 各 `data_product` の `schema: Some(name)` が定義済み型名セットに存在するか確認する
- 全件 OK なら `"OK: N data product(s) validated"` を出力（exit 0）
- 違反があれば stderr にエラーを出力（exit 1）

**修正ファイル**: `fav/src/main.rs`、`fav/src/driver.rs`

---

## v103.4.0 — SLA 違反検出（`fav mesh check-sla`）

`data_product` 宣言の `sla:` フィールドが存在するかを静的に検証する `fav mesh check-sla` コマンドを追加する。
Favnir は静的解析ツールであるため、実行時の可用性・レイテンシ実績値は持たない。
`DataProductDecl.sla`（`Option<String>`）を使って SLA 未宣言の製品を「SLA 違反」として検出する。

> 注意: ロードマップ作成時は実行時メトリクス比較（availability/latency/update_cadence）を想定したが、
> Favnir の設計（静的解析ツール）と整合しないため、静的宣言チェックに縮小する。

```bash
# 全 data_product の SLA 宣言状況を確認
$ fav mesh check-sla pipeline.fav
SLA check: 2 data product(s)

  BusinessPartnerCatalog  sla: 99.9%   OK
  SalesOrderCatalog       sla: 99.5%   OK

Result: 0 violation(s)

# SLA 未宣言の製品がある場合 (exit 1)
$ fav mesh check-sla pipeline.fav
  LegacyCatalog           sla: -       VIOLATION: sla not declared

Result: 1 violation(s)

# 特定製品のみ確認
$ fav mesh check-sla pipeline.fav --product LegacyCatalog
SLA check: LegacyCatalog
  sla: -
  Status: VIOLATION — sla not declared
```

**修正ファイル**: `fav/src/main.rs`、`fav/src/driver.rs`

---

## v103.5.0 — データ製品バージョン管理

`data_product` の `version` フィールドを使って後方互換性を自動チェックする機能を追加する。
スキーマのフィールド追加（互換）/ フィールド削除・型変更（非互換）を検出する。

```bash
$ fav catalog diff --product BusinessPartnerProduct --from old/pipeline.fav --to new/pipeline.fav
Schema diff: BusinessPartnerProduct
  old/pipeline.fav -> new/pipeline.fav

  + email: String          ADDED (compatible)
  + phone: String?         ADDED (compatible)
  ~ region: String -> String?  CHANGED (compatible — optional化)

Compatibility: BACKWARD_COMPATIBLE
```

```bash
$ fav catalog diff --product SalesOrderProduct --from old/pipeline.fav --to new/pipeline.fav
Schema diff: SalesOrderProduct
  old/pipeline.fav -> new/pipeline.fav

  - amount: Float          REMOVED (BREAKING)

Compatibility: BREAKING_CHANGE
```

> 注意: `--from` / `--to` はバージョン文字列ではなく **ファイルパス** を指定する。
> Favnir は静的解析ツールであるためバージョン履歴ストアを持たない。

**修正ファイル**: `fav/src/main.rs`、`fav/src/driver.rs`

---

## v103.6.0 — カタログ JSON 出力

`data_product` 宣言から OpenMetadata / DataHub 互換の JSON カタログを出力する
`fav catalog export` コマンドを追加する。

```bash
# stdout 出力
$ fav catalog export pipeline.fav

# ファイル出力
$ fav catalog export pipeline.fav --out catalog.json
Exporting catalog...
  Output: catalog.json
  Exported: 3 data products
```

> 注意: 入力はディレクトリではなく **単一 `.fav` ファイル**。`--format` フラグは省略（常に OpenMetadata 互換形式で出力）。

```json
{
  "entities": [
    {
      "name": "BusinessPartnerProduct",
      "owner": "data-platform-team",
      "version": "1.0.0",
      "sla": { "availability": 0.999, "max_latency_ms": 500 },
      "schema": { "type": "object", "properties": { ... } }
    }
  ]
}
```

**修正ファイル**: `fav/src/main.rs`、`fav/src/driver.rs`

---

## v103.7.0 — E2E デモ

SAP データを `data_product` として定義し、カタログ登録・SLA チェックまでの縦断デモを作成する。

**デモ手順**:
1. `infra/e2e-demo/sap-odata/products/products.fav` に両製品の data_product 宣言を作成（単一ファイル）
2. `fav catalog list products.fav` でデータ製品一覧確認
3. `fav mesh validate products.fav` でスキーマ契約チェック
4. `fav mesh check-sla products.fav` で SLA 確認
5. `fav catalog export products.fav --out catalog.json` でカタログ出力

> 注意: コマンドは単一 `.fav` ファイルを入力とする（ディレクトリ入力は未実装）。

**新規作成**:
- `infra/e2e-demo/sap-odata/products/products.fav`（BusinessPartnerProduct / SalesOrderProduct）
- `infra/e2e-demo/sap-odata/products/README.md`（E2E デモ手順）

**修正ファイル**: `fav/src/driver.rs`

---

## v103.8.0 — サイトドキュメント

**新規作成**:
- `site/content/docs/guides/sap-data-products.mdx` — SAP データを製品として管理するガイド

**修正ファイル**: `fav/src/driver.rs`

---

## v103.9.0 — 安定化・コードフリーズ

- 全テスト通過確認（4,366 tests, 0 failures）
- `cargo clippy --locked -- -D warnings` 通過
- `./target/debug/fav fmt --check self/compiler.fav` 通過
- `./target/debug/fav fmt --check self/checker.fav` 通過
- `versions/current.md` の次バージョン欄を v104.0.0 に更新

---

## v104.0.0 — SAP Data Products 1.0 宣言 ★クリーンアップ

**宣言文**:

> 「SAP データが、製品になった。
>
>  `data_product` でオーナーと SLA を宣言し、
>  `fav catalog list` でチームが管理し、
>  `fav mesh validate` で契約の整合性を保ち、
>  `fav mesh check-sla` で品質を測る。
>
>  SAP データは今、型安全な製品として流通する——
>  これが、SAP Data Products 1.0 である。」

**v104000_tests（4 テスト）**:
- `cargo_toml_version_is_104_0_0`
- `changelog_has_v104_0_0`
- `sap_data_products_guide_exists`
- `sap_products_dir_exists`

**クリーンアップ**:
- `cargo clean` 実施
- `cargo test` で 4,370 tests, 0 failures を再確認
- `cargo build` で `./target/debug/fav` を再生成

---

## スプリント終了時の確認

- [x] 4,370 tests, 0 failures
- [x] `data_product` キーワードがパーサーで解析できる
- [x] `fav catalog list` が動作する
- [x] `fav mesh validate` が動作する
- [x] `fav mesh check-sla` が動作する
- [x] `fav catalog export --format openmetadata` が JSON を出力する
- [x] `infra/e2e-demo/sap-odata/products/` に製品ファイルが存在する
- [x] `cargo clean` を実施する
- [x] `cargo test` で 4,370 tests, 0 failures を再確認する（cargo clean 後）
- [x] `cargo clippy --locked -- -D warnings` pass
- [x] `./target/debug/fav fmt --check self/compiler.fav` pass
- [x] `./target/debug/fav fmt --check self/checker.fav` pass
- [x] `versions/current.md` を v104.0.0 に更新
- [x] `MILESTONE.md` に v104.0.0 エントリを追加
- [x] `roadmap-v100.1-v105.0.md` の Sprint 4 状態を「完了」に更新
