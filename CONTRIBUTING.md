# Contributing to Favnir

Favnir へのコントリビューションを歓迎します。

---

## 前提条件

| ツール | バージョン | 用途 |
|--------|-----------|------|
| Rust | stable (推奨: 最新) | コンパイラ・VM・CLI |
| Node.js | 22+ | リファレンスサイト |
| wasm-pack | 最新 | WASM バックエンド（任意） |

---

## ビルド手順

```bash
git clone https://github.com/kazuma0606/favnir
cd favnir/fav
cargo build --release
export PATH="$PATH:$(pwd)/target/release"
```

サイトのビルド:

```bash
cd site
npm ci
npm run build
```

---

## 環境診断

PR を開く前に `fav doctor` で環境が正常かを確認してください:

```bash
./target/debug/fav doctor
# [OK]   fav version: 74.4.0
# [OK]   Rust toolchain: stable
# [OK]   fav.toml: valid
# [OK]   .fav-cache: intact
```

---

## テスト手順

```bash
# Rust テスト（全 3678 件）
cd fav
cargo test -j 8 -- --test-threads=8

# 特定テストのみ
cargo test bootstrap           # Bootstrap 検証（bytecode_A == bytecode_B）
cargo test checker_fav         # checker.fav セルフチェック

# Self-hosted コンポーネントの型チェック
./target/debug/fav check self/compiler.fav
./target/debug/fav check self/checker.fav
./target/debug/fav check self/cli.fav

# Lint・フォーマット確認
./target/debug/fav lint self/compiler.fav
./target/debug/fav fmt --check self/compiler.fav
```

## ベンチマーク・パフォーマンス確認

パフォーマンスに影響する変更（VM・コンパイラ最適化等）を行った場合は、
`fav bench` でリグレッションがないことを確認してください:

```bash
cd fav
# ベンチマーク実行（全 bench_ テスト）
cargo test bench_ -- --nocapture

# ベースラインとの比較（benchmarks/baseline.json が基準値）
./target/debug/fav bench --compare ../benchmarks/baseline.json --fail-on-regression
```

---

## ブランチ命名規則

```
feat/<内容>     新機能
fix/<内容>      バグ修正
docs/<内容>     ドキュメントのみの変更
refactor/<内容> 動作を変えないリファクタリング
```

例: `feat/string-split`, `fix/vm-jump-offset`, `docs/duckdb-rune`

---

## コミットメッセージ形式

```
<type>: <概要>（50 文字以内）

<詳細（任意）>
```

`type` は `feat` / `fix` / `docs` / `refactor` / `test` / `chore` のいずれか。

---

## PR ガイドライン

1. `master` から作業ブランチを切る
2. `cargo test` が全件通ることを確認してから PR を開く
3. `cargo clippy -- -D warnings` でlint エラーがないことを確認する
4. PR の説明に「何を・なぜ変えたか」を記載する
5. 新機能には統合テストを追加する（`fav/src/backend/vm_stdlib_tests.rs` 等）

PR を開く前に **[INVARIANTS.md](./INVARIANTS.md) のチェックリスト**を必ず確認してください。
特に Bootstrap 検証（`cargo test bootstrap_full_self_hosting`）は必須です。

---

## Rune 追加ガイド

Favnir の Rune は **VM primitive（Rust）+ Favnir 層** の二層構造です。

### 1. VM primitive を追加（`fav/src/backend/vm.rs`）

```rust
// call_builtin の match アームに追加
("MyRune", "some_raw") => {
    // ...
    push_value(result);
}
```

### 2. 型シグネチャを追加（`fav/src/middle/checker.rs`）

```rust
("MyRune", "some_raw") => Some(FnSig {
    params: vec![Type::Str],
    ret: Type::Result(Box::new(Type::Str), Box::new(Type::Unknown)),
    effect: Some(Effect::Network),
}),
```

### 3. Favnir 層を実装（`runes/my-rune/my-rune.fav`）

```favnir
// VM primitive を薄くラップし、意味のある操作を提供する
public fn some_operation(arg: String) -> Result<String, MyError> !Network {
    MyRune.some_raw(arg)
}
```

### 4. テストを追加（`runes/my-rune/my-rune.test.fav`）

```favnir
test "some_operation returns expected value" {
    // ...
}
```

### 5. ドキュメントを追加（`site/content/docs/runes/my-rune.mdx`）

---

## セルフホスト一貫性

新機能を Rust 側に追加したら `fav/self/compiler.fav` への反映を忘れずに。
Bootstrap テストを常に通してください:

```bash
cargo test bootstrap
```

---

## コミュニティ Rune 開発ガイド

コミュニティ Rune の審査は以下の 5 条件（connect / read / write / error / test）で行います。

### 5 条件（connect / read / write / error / test）

| 条件 | 内容 |
|---|---|
| connect | `RUNE_NAME_URL` 等の環境変数でサービスに接続できる |
| read | データを取得する関数が 1 つ以上ある |
| write | データを書き込む関数が 1 つ以上ある |
| error | エラーを `Result.err` で返す（クラッシュしない）|
| test | `cargo test` で 3 件以上 PASS する |

### rune.toml の形式

各コミュニティ Rune は `rune.toml`（`[rune]` セクション）と `.fav` ファイルで構成します。

```toml
[rune]
name = "my-rune"
version = "0.1.0"
description = "My community Rune"
author = "Your Name"
license = "MIT"
```

### 投稿方法

1. `runes/<rune-name>/` ディレクトリを作成
2. `rune.toml` と `<rune-name>.fav` を追加（5 条件を満たすこと）
3. PR を開く — レビュー後 `runes/` にマージされます

### Favnir Rune コンテスト

優秀な Rune には公式 README への掲載・グッズ等の特典あり（次回開催日は公式アナウンスをご確認ください）。
詳細は [/community](/community) ページを参照。

---

## ライセンス

コントリビューションは MIT ライセンスに同意したものとみなします。

---

## Execution Effects の追加手順（v3 対応）

新しいエフェクト（`!MyEffect`）を追加する場合は以下の手順に従ってください:

1. `fav/src/ast.rs` に `Effect::MyEffect` バリアントを追加
2. `fav/src/middle/checker.rs` の `ns_to_effect` / `builtin_ret_ty` を更新
3. `fav/src/backend/cranelift_aot.rs` のマッチアームを更新
4. `fav/pipelines/health-check.fav` を使ってヘルスチェックを実行

---

## PipelineInvariant（invariant）の追加手順

`contract` ブロックに新しい不変条件（invariant）を追加する場合:

1. `infra/e2e-demo/` の `contract.fav` に `invariant:` 節を追記する
2. `fav verify <contract.fav>` で静的検証を確認する

---

## fav verify の使い方

```bash
fav verify <pipeline.fav>
```

`fav verify` はパイプラインの不変条件（`contract` ブロック）を静的検証します。
CI での使用を推奨します。

---

## Favnir 4.0 機能の追加手順

### QualityRule を追加する

1. `fav/src/test_framework.rs` に `QualityRule` 構造体を追加する
2. `fav/src/driver.rs` に `#[cfg(test)]` テストモジュールを追加して動作確認する
3. `site/content/docs/v4/data-quality.mdx` にドキュメントを追加する

### IoContract を追加する

1. `fav/src/test_framework.rs` に `IoContract` 構造体を追加する
2. `fav/src/driver.rs` に `#[cfg(test)]` テストモジュールを追加して動作確認する
3. `infra/e2e-demo/favnir4-showcase/pipeline.fav` にショーケース用コードを追加する
4. `site/content/docs/v4/pipeline-contracts.mdx` にドキュメントを追加する

---

## SAP テスト環境のセットアップ

SAP OData Rune に関連する変更をテストするには、SAP S/4HANA のテスト環境（またはデモシステム）が必要です。

### SAP Gateway デモシステム

SAP は公開デモシステムを提供しています:

- **ES5 デモシステム**: https://sapes5.sapdevcenter.com/
  - 登録: https://developers.sap.com/trials-downloads.html から SAP Developer Center アカウントを取得
  - `base_url`: `https://sapes5.sapdevcenter.com/sap/opu/odata/sap/`

### `fav.toml` の設定

```toml
[sap]
base_url  = "https://sapes5.sapdevcenter.com/sap/opu/odata/sap/"
client_id = "100"
username  = "${SAP_USER}"
password  = "${SAP_PASS}"
```

### 環境変数の設定

```bash
export SAP_USER="your-es5-user"
export SAP_PASS="your-es5-password"
```

### 接続確認

```bash
cd fav
./target/debug/fav infer --from sap --entity A_BusinessPartner
```

エンティティの型定義が出力されれば接続成功です。

### SAP 接続なしのユニットテスト

SAP 接続が不要なテスト（型定義・ベンチマーク等）は通常の `cargo test` で実行できます:

```bash
cargo test sap
./target/debug/fav bench --sap
```

---

## SAP Rune — 新エンティティの追加手順

sap-odata Rune に新しい SAP OData エンティティを追加する場合の手順:

### 手順 1: 型定義ファイルの作成

`runes/sap-odata/<entity>.fav` を新規作成する:

```favnir
-- <EntityName> 型定義
use sap_odata.types

public type <EntityName> = {
    key_field: String
}

public type <EntityName>Filter = {
    top: Option<Int>
}

public fn <entity_name>s(cfg: SapConfig, filter: <EntityName>Filter) -> Result<List<<EntityName>>, String> {
    Result.err("not implemented")
}
```

### 手順 2: 関数実装（スタブから実装へ）

型定義ファイル内のスタブ（`Result.err("not implemented")`）を実際の OData 呼び出しに置き換える:

```favnir
public fn <entity_name>s(cfg: SapConfig, filter: <EntityName>Filter) -> Result<List<<EntityName>>, String> {
    -- OData エンドポイント呼び出し実装
    Result.err("not implemented")
}
```

### 手順 3: `sap_odata.fav` への re-export 追加

`runes/sap-odata/sap_odata.fav` に追加する:

```favnir
use sap_odata.<entity>

public type <EntityName>       = <entity>.<EntityName>
public type <EntityName>Filter = <entity>.<EntityName>Filter
public fn <entity_name>s(cfg: SapConfig, filter: <EntityName>Filter) -> Result<List<<EntityName>>, String> {
    <entity>.<entity_name>s(cfg, filter)
}
```

### 手順 4: `fav/src/driver.rs` テスト追加

`mod v<version>_tests` に 2 件のテストを追加する:
- `<entity_name>_type_defined_in_rune`: 型定義の存在確認
- `<entity_name>_function_exists`: 関数の存在確認

### 手順 5: Registry デプロイ

```bash
/deploy-registry
```

詳細は `site/content/docs/runes/sap-odata.mdx` を参照。

---

## SAP 統合への貢献

SAP S/4HANA 連携機能への貢献には、mock 環境を使ったローカルテストを推奨します。

### mock 環境のセットアップ

SAP S/4HANA mock サーバーを Docker で起動します:

```bash
cd infra/e2e-demo/sap-odata
docker-compose up sap-mock
```

`http://localhost:3000/odata/v4/BusinessPartner` にアクセスして mock データが返ることを確認してください。

### 関連 Rune ファイル

| ファイル | 役割 |
|----------|------|
| `runes/sap-odata/sap_odata.fav` | メイン SAP OData クライアント |
| `runes/sap-odata/csrf.fav` | CSRF トークン取得 |
| `runes/sap-odata/btp_auth.fav` | OAuth2 Bearer 認証（SAP BTP 用） |
| `runes/sap-odata/pagination.fav` | ページネーション |
| `runes/sap-odata/parser.fav` | OData レスポンスパーサー |

### テスト実行

```bash
# SAP 関連テストのみ実行
cd fav
cargo test sap -- --test-threads=1

# 全テスト実行
cargo test -- --test-threads=1
```

### SAP 関連バグの報告

バグを報告する際は `.github/ISSUE_TEMPLATE/sap-bug-report.md` テンプレートを使用し、
`fav doctor --sap` の出力を必ず添付してください。
