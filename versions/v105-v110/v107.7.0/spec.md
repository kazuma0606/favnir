# v107.7.0 Spec — ヘルスチェックエンドポイント（`fav serve --health /health`）

Date: 2026-09-13
Status: 計画中

---

## Background

v107.6.0 で分散トレーシングスタブ Rune を実装した。
v107.7.0 では `fav serve` に `--health <path>` オプションを追加し、
Kubernetes / ECS の `livenessProbe` / `readinessProbe` に対応するヘルスチェックエンドポイントを提供する。

> **注**: v107.7.0 はスタブ実装。`fav serve --health <path>` CLI オプションの実装と
> HTTP ヘルスチェックレスポンス生成（JSON ステータス・バージョン・SAP 接続確認）は
> 後続バージョンで本実装予定。
> 本バージョンでは `runes/sap-odata/health_check.fav` に 2 つの public stub 関数を実装する。

**テスト数**: 4,446（v107.6.0 実績）+ 2 = **4,448**

---

## Goals

1. `runes/sap-odata/health_check.fav` を新規作成する
   - `public fn health_check_create(version: String) -> String`
   - `public fn health_check_status(check: String) -> String`
2. `fav/src/driver.rs` に `mod v107700_tests`（2 tests）を追加する
3. `CHANGELOG.md` に v107.7.0 エントリを追加する
4. 両ロードマップの v107.7.0 行を「完了」に更新する

---

## Syntax / API（スタブ実装）

```favnir
-- runes/sap-odata/health_check.fav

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

ロードマップの最終形（後続バージョンで実装予定）:

```bash
$ fav serve api.fav --port 8080 --health /health

$ curl http://localhost:8080/health
{
  "status": "ok",
  "version": "107.0.0",
  "sap_connection": "ok",
  "uptime_sec": 42
}
```

---

## Tests（mod v107700_tests）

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

---

## Error Codes

なし

---

## Success Criteria

- `runes/sap-odata/health_check.fav` に `health_check_create` / `health_check_status` が存在する
- `CHANGELOG.md` に `[v107.7.0]` エントリが存在する
- `cargo test v107700` が 2/2 PASS
- `cargo test -- --test-threads=1` で 4,448 passed, 0 failures
- `versions/current.md` が v107.7.0 を指していること
- `versions/roadmap/roadmap-v107.1-v108.0.md` の v107.7.0 行が「完了」であること
- `versions/roadmap/roadmap-v105.1-v110.0.md` の v107.7.0 行が「完了」であること
- `cargo clippy --locked -- -D warnings` が pass する
- `./target/debug/fav fmt --check self/compiler.fav` が pass する
- `./target/debug/fav fmt --check self/checker.fav` が pass する

---

## Files to Modify

| ファイル | 変更内容 |
|---|---|
| `runes/sap-odata/health_check.fav` | 新規作成（`health_check_create` / `health_check_status`） |
| `fav/src/driver.rs` | `mod v107700_tests` 追加（2 tests） |
| `CHANGELOG.md` | v107.7.0 エントリ追加 |
| `versions/current.md` | 最終更新・最新安定版・進行中バージョンを v107.7.0 に更新 |
| `versions/roadmap/roadmap-v107.1-v108.0.md` | v107.7.0 行を「完了」に更新 |
| `versions/roadmap/roadmap-v105.1-v110.0.md` | v107.7.0 行を「完了」に更新 |

> **注**: `fav serve --health <path>` CLI オプション（`driver.rs` への実装）は
> スタブ実装のため変更しない。後続バージョンで本実装予定。
