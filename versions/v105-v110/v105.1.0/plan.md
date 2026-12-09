# v105.1.0 Plan — driver.rs 技術的負債解消 + `$batch` リクエスト Rune

---

## 実装ステップ

### Step 1: 事前確認

- `fav/Cargo.toml` の version が `105.0.0` であることを確認する
- `fav/src/driver.rs` に `mod v105000_tests` が存在することを確認する
- `cargo test -- --test-threads=1` で 4,392 tests pass（0 failures）を確認する
- `fav/tmp/hello.fav` が存在することを確認する

### Step 2: 技術的負債確認（コードレビュー対応済み）

以下は v105.0.0 コードレビュー対応として**本セッション中に実施済み**。
tasks.md の T0（事前確認）で対応済みかを確認するのみ。

- `driver.rs` の v100100〜v104000 の 15 モジュールに `#[cfg(test)]` が付与されている ✓
- `cargo_toml_version_is_XXX` 全テストのアサーションメッセージが `"105.0.0"` である ✓
- `v100000_tests` の `read_to_string` が `include_str!` に変換されている ✓

### Step 3: `runes/sap-odata/batch.fav` 作成

`runes/sap-odata/batch.fav` を新規作成する。

実装内容:
- `public fn batch_get(path: String) -> String`
  バッチリクエストオブジェクトとして path を格納した文字列を返す。
  実装: `"GET " ++ path` 形式のプレースホルダー（VM のプリミティブなし）

- `public fn execute(sap_client: String, requests: List[String]) -> Result<String, String>`
  SAP $batch エンドポイントに multipart/mixed リクエストを送信する。
  実装: `Http.post_raw` プリミティブを使い、SAP `/$batch` パスへ送信する。
  現段階では静的テスト用の実装（関数定義が存在することを確認する）。

### Step 4: CHANGELOG 更新

`CHANGELOG.md` の先頭（v105.0.0 エントリの直前）に v105.1.0 エントリを追加する。
**（`changelog_has_vXX` テストが driver.rs テスト追加前に通れるようにここで実施）**

```markdown
## [v105.1.0] — 2026-09-11 — driver.rs 技術的負債解消 + `$batch` リクエスト

### Added
- `runes/sap-odata/batch.fav` 新規作成（`public fn batch_get` / `public fn execute`）
- `fav/src/driver.rs`: `mod v105100_tests`（2 tests: `batch_fav_has_execute` / `batch_fav_has_batch_get`）追加

### Fixed
- `fav/src/driver.rs`: v100.1〜v104.0 の 15 モジュールに `#[cfg(test)]` 追加（コードレビュー対応）
- `fav/src/driver.rs`: `cargo_toml_version_is_XXX` 全テストのアサーションメッセージを `"Cargo.toml must be 105.0.0"` に統一
- `fav/src/driver.rs`: `v100000_tests` の `std::fs::read_to_string` を `include_str!` に変換（並列テスト対応）
```

### Step 5: `driver.rs` に `mod v105100_tests` 追加

`mod v105000_tests` の `#[cfg(test)]` 行の直前に以下を挿入する。

```rust
#[cfg(test)]
mod v105100_tests {
    // use super::* は不要（include_str! のみ使用）
    #[test]
    fn batch_fav_has_execute() {
        let src = include_str!("../../runes/sap-odata/batch.fav");
        assert!(
            src.contains("public fn execute"),
            "batch.fav must have public fn execute"
        );
    }

    #[test]
    fn batch_fav_has_batch_get() {
        let src = include_str!("../../runes/sap-odata/batch.fav");
        assert!(
            src.contains("public fn batch_get"),
            "batch.fav must have public fn batch_get"
        );
    }
}
```

### Step 6: テスト実行

```bash
cargo test v105100 -- --test-threads=1   # 2/2 PASS 確認
cargo test -- --test-threads=1           # 4394 passed, 0 failures 確認
cargo test -- --test-threads=8           # 並列テスト対応確認（0 failures）
```

### Step 7: CI チェック

```bash
cargo clippy --locked -- -D warnings
./target/debug/fav fmt --check self/compiler.fav
./target/debug/fav fmt --check self/checker.fav
```

---

## 依存関係図

```
Step 1（事前確認）
  ↓
Step 2（技術的負債確認）
  ↓
Step 3（batch.fav 作成）
  ↓
Step 4（CHANGELOG 更新）  ← changelog_has_vXX テストより先に実施
  ↓
Step 5（driver.rs テスト追加）  ← batch.fav と CHANGELOG が存在する必要がある
  ↓
Step 6（テスト実行）
  ↓
Step 7（CI チェック）
```
