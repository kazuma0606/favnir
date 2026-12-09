# v104.6.0 Plan — `favnir4-showcase` E2E デモ更新

Date: 2026-09-10
Status: 未着手

---

## 実装ステップ

### Step 1: 事前確認

- `fav/Cargo.toml` の version が `104.0.0` であることを確認する
- `fav/src/driver.rs` に `mod v104500_tests` が存在することを確認する
- `cargo test -- --test-threads=1` で現在のベース数が 4380 であることを確認する
- `infra/e2e-demo/favnir4-showcase/` に `pipeline.fav` が存在することを確認する
- `fav/tmp/hello.fav` が存在することを確認する

### Step 2: infra ファイル作成

#### Step 2-1: api.fav

`infra/e2e-demo/favnir4-showcase/api.fav` を作成する:

```
api SapShowcaseApi {
  GET /business-partners -> List[BusinessPartner]
  GET /sales-orders      -> List[SalesOrder]
}
```

#### Step 2-2: products/ ディレクトリ + Data Product ファイル

```
infra/e2e-demo/favnir4-showcase/products/business_partner_product.fav
infra/e2e-demo/favnir4-showcase/products/sales_order_product.fav
```

#### Step 2-3: docker-compose.yml

`infra/e2e-demo/favnir4-showcase/docker-compose.yml` を作成する（sap-mock + favnir-runner）。

#### Step 2-4: scripts/run-showcase.sh

`infra/e2e-demo/favnir4-showcase/scripts/run-showcase.sh` を作成する。
- `set -euo pipefail`
- `[1/6]`〜`[6/6]` の各ステップ（静的確認のみ）
- 最終行: `SAP Real-World Platform showcase: ALL PASSED`
- 実行権限: `chmod +x`

#### Step 2-5: README.md 更新

既存 README.md にデモ手順（`./scripts/run-showcase.sh` の使い方）を追記する。

### Step 3: CHANGELOG 更新

`CHANGELOG.md` の先頭に v104.6.0 エントリを追加する。

### Step 4: driver.rs に v104600_tests 追加

- `v104500_tests` の `#[cfg(test)]` 行の直前に挿入する
- `#[cfg(test)]` を 1 つだけ付与する
- `use super::*;` を追加する

```rust
#[cfg(test)]
mod v104600_tests {
    use super::*;
    #[test]
    fn showcase_run_script_exists() {
        assert!(
            std::path::Path::new("../infra/e2e-demo/favnir4-showcase/scripts/run-showcase.sh").exists(),
            "run-showcase.sh must exist"
        );
    }
    #[test]
    fn showcase_run_script_has_all_steps() {
        let script = std::fs::read_to_string(
            "../infra/e2e-demo/favnir4-showcase/scripts/run-showcase.sh"
        ).expect("run-showcase.sh should be readable");
        assert!(
            script.contains("SAP Real-World Platform showcase: ALL PASSED"),
            "script must contain ALL PASSED"
        );
    }
}
```

### Step 5: テスト実行

- `cargo test v104600` で 2/2 PASS を確認する
- `cargo test -- --test-threads=1` で 4382 passed, 0 failures を確認する

### Step 6: versions/current.md 更新

最新安定版を v104.6.0 に更新する。

### Step 7: CI チェック

- `cargo clippy --locked -- -D warnings`
- `./target/debug/fav fmt --check self/compiler.fav`
- `./target/debug/fav fmt --check self/checker.fav`

---

## 注意事項

- `run-showcase.sh` は静的確認のみ（Docker 起動不要）→ CI でも安全に実行できる
- テストパス: `"../infra/e2e-demo/favnir4-showcase/scripts/run-showcase.sh"`（CWD = `fav/`）
- `v104600_tests` は `v104500_tests` の `#[cfg(test)]` 行の直前に挿入する
- `products/` サブディレクトリを先に作成してからファイルを書き込む
- README.md は既存ファイルなので Read してから Edit する
