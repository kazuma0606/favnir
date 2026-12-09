# v105.8.0 Plan — SAP メトリクス収集

---

## 実装ステップ

### Step 1: 事前確認

この確認は v105.7.0 が完了済みであることを前提とする（`retry.fav` の存在・テスト数 4,406 を検証することで確認する）。

- `fav/Cargo.toml` の version が `105.0.0` であることを確認する
- `fav/src/driver.rs` に `mod v105700_tests` が存在することを確認する
- `cargo test -- --test-threads=1` で 4,406 tests pass（0 failures）を確認する
- `runes/sap-odata/retry.fav` が存在することを確認する（v105.7.0 完了済み）

### Step 2: `runes/sap-odata/metrics.fav` 新規作成

以下の内容で新規作成する。

```favnir
-- SAP OData メトリクス収集 Rune（v105.8.0）
-- API コール数・レイテンシ・エラー率のメトリクス収集を提供する

-- SAP OData パスへの GET リクエストをメトリクス付きで実行する
-- path: OData エンティティパス（例: "/A_BusinessPartner?$top=10"）
-- label: メトリクス収集ラベル（例: "bp_fetch"）
-- NOTE: v105.8.0 はスタブ実装。後続バージョンで ctx.sap を受け取り実際のメトリクスを収集する実装に昇格予定。
public fn metrics_tracked(path: String, label: String) -> Result<String, String> {
    Result.ok("metrics_tracked: " ++ path ++ " (label=" ++ label ++ ")")
}
```

### Step 3: CHANGELOG + `versions/current.md` 更新

`CHANGELOG.md` の先頭（v105.7.0 エントリの直前）に v105.8.0 エントリを追加する。

```markdown
## [v105.8.0] — 2026-09-12 — SAP メトリクス収集

### Added
- `runes/sap-odata/metrics.fav` 新規作成（`public fn metrics_tracked`）
- `fav/src/driver.rs`: `mod v105800_tests`（1 test: `metrics_fav_has_metrics_tracked`）追加（total: 4,408 tests）
```

`versions/current.md` の進行中バージョン欄を v105.8.0 に更新する。

### Step 4: `driver.rs` に `mod v105800_tests` 追加

`mod v105700_tests` の `#[cfg(test)]` 行の直前に以下を挿入する。

```rust
#[cfg(test)]
mod v105800_tests {
    // use super::* は不要（include_str! のみ使用）
    #[test]
    fn metrics_fav_has_metrics_tracked() {
        let src = include_str!("../../runes/sap-odata/metrics.fav");
        assert!(
            src.contains("public fn metrics_tracked"),
            "metrics.fav must have public fn metrics_tracked"
        );
    }
}
```

### Step 5: テスト実行

```bash
cargo test v105800 -- --test-threads=1   # 1/1 PASS 確認
cargo test -- --test-threads=1           # 4408 passed, 0 failures 確認
cargo test -- --test-threads=8           # 並列テスト対応確認
```

### Step 6: CI チェック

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
Step 2（metrics.fav 新規作成）
  ↓
Step 3（CHANGELOG + current.md 更新）
  ↓
Step 4（driver.rs テスト追加）  ← metrics.fav が存在する必要がある
  ↓
Step 5（テスト実行）
  ↓
Step 6（CI チェック）
```
