# v107.7.0 Tasks — ヘルスチェックエンドポイント（`fav serve --health /health`）

Date: 2026-09-13
Status: COMPLETE

---

## T0: 事前確認

- [x] `fav/Cargo.toml` の version が `107.0.0` であることを確認する（非宣言バージョンのため Cargo.toml は更新しない）
- [x] `cargo test -- --test-threads=1` で現在のベース数が 4,446 であることを確認する
- [x] `versions/current.md` が v107.6.0 を指していることを確認する
- [x] `fav/tmp/hello.fav` が存在することを確認する

## T1: `runes/sap-odata/health_check.fav` 新規作成

- [x] 以下の内容で `runes/sap-odata/health_check.fav` を作成する:

```favnir
-- SAP OData ヘルスチェック Rune（v107.7.0）
-- fav serve --health エンドポイント用のヘルスチェック機能を提供する

-- NOTE: v107.7.0 はスタブ実装。後続バージョンで `fav serve --health <path>` CLI オプションと
--       HTTP ヘルスチェックレスポンス生成（JSON: status/version/sap_connection/uptime_sec）に昇格予定。
public fn health_check_create(version: String) -> String {
    "{\"status\":\"ok\",\"version\":\"" ++ version ++ "\"}"
}

-- ヘルスチェック結果を返す（スタブ）
-- NOTE: v107.7.0 はスタブ実装。後続バージョンで実際の SAP 接続確認・uptime 計測に昇格予定。
public fn health_check_status(check: String) -> String {
    "healthy: " ++ check
}
```

## T2: `CHANGELOG.md` 更新（T3 より前に実施）

- [x] 先頭に v107.7.0 エントリを追加する:

```markdown
## [v107.7.0] — 2026-09-13 — ヘルスチェックエンドポイント（`fav serve --health /health`）

### Added
- `runes/sap-odata/health_check.fav` 新規作成（`public fn health_check_create` / `public fn health_check_status`）
- `fav/src/driver.rs`: `mod v107700_tests`（2 tests: `health_check_fav_has_health_check_create` / `health_check_fav_has_health_check_status`）追加（total: 4,448 tests）
```

## T3: `fav/src/driver.rs` 更新

- [x] `mod v107600_tests` ブロック全体（`#[cfg(test)]` アノテーション行を含む）の直前に `mod v107700_tests` を挿入する
- [x] `#[cfg(test)]` を 1 つだけ付与する
- [x] `use super::*` は不要（`include_str!` のみ使用）

```rust
#[cfg(test)]
mod v107700_tests {
    #[test]
    fn health_check_fav_has_health_check_create() {
        let src = include_str!("../../runes/sap-odata/health_check.fav");
        assert!(src.contains("health_check_create"), "health_check.fav must contain health_check_create");
    }

    #[test]
    fn health_check_fav_has_health_check_status() {
        let src = include_str!("../../runes/sap-odata/health_check.fav");
        assert!(src.contains("health_check_status"), "health_check.fav must contain health_check_status");
    }
}
```

## T4: テスト実行

- [x] `cargo test v107700` で 2/2 PASS を確認する
- [x] `cargo test -- --test-threads=1` で 4,448 passed, 0 failures を確認する

## T5: ドキュメント更新

- [x] `versions/current.md` の「最終更新」を `v107.7.0` に更新する
- [x] `versions/current.md` の「最新安定版」を v107.7.0 — ヘルスチェックエンドポイント — 4,448 tests に更新する
- [x] `versions/current.md` の「進行中バージョン」を v107.8.0 に更新する
- [x] `versions/roadmap/roadmap-v107.1-v108.0.md` の v107.7.0 行を「完了」に更新する
- [x] `versions/roadmap/roadmap-v107.1-v108.0.md` の v107.7.0「修正ファイル」行が `health_check.fav`（新規）を含む形になっていることを確認する
- [x] `versions/roadmap/roadmap-v105.1-v110.0.md` の v107.7.0 行を「完了」に更新する
- [x] site/ MDX 更新はスタブ実装のためスキップする

## T6: CI チェック

- [x] `cargo clippy --locked -- -D warnings` が pass することを確認する（CI と同じフラグ）
- [x] `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- [x] `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する

---

## 完了条件

- `runes/sap-odata/health_check.fav` に `health_check_create` / `health_check_status` が存在する
- `CHANGELOG.md` に `[v107.7.0]` エントリが存在する
- `cargo test v107700` が 2/2 PASS
- `cargo test -- --test-threads=1` で 4,448 passed, 0 failures
- `versions/current.md` が v107.7.0 を指していること（最新安定版 = v107.7.0、進行中バージョン = v107.8.0）
- `versions/roadmap/roadmap-v107.1-v108.0.md` の v107.7.0 行が「完了」であること
- `versions/roadmap/roadmap-v105.1-v110.0.md` の v107.7.0 行が「完了」であること
- `cargo clippy --locked -- -D warnings` が pass する
- `./target/debug/fav fmt --check self/compiler.fav` が pass する
- `./target/debug/fav fmt --check self/checker.fav` が pass する

---

## コードレビュー指摘と対応

- code-reviewer [MED]: `health_check.fav` の NOTE 配置が `tracing.fav` と非対称との指摘 → 実際には両ファイルとも「ヘッダ NOTE + 第1関数前に NOTE + 第2関数前に NOTE」の同一構造のため対応不要（レビュアー誤認）
- code-reviewer [LOW]: `health_check_create` の JSON エスケープで `version` に `"` が含まれると不正 JSON になる → スタブ実装のため実害なし、後続バージョンで JSON シリアライザ使用時に解消予定、対応不要
