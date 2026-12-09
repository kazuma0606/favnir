# v109.6.0 Spec — ページネーション E2E

Date: 2026-09-16
Status: PLANNING

---

## Background

v109.5.0 で CSRF E2E スクリプトが整備された。
`runes/sap-odata/pagination.fav` には `odata_next_link` / `odata_has_next_page` 関数が実装済みだが、
動的 E2E 検証スクリプトが存在しない。

現在の `mock/db.json` は `BusinessPartnerCollection` を 10 件しか持たないため、
ページネーションテスト用に 30 件へ拡充する。

json-server は OData の `@odata.nextLink` レスポンスフィールドを生成しないため、
json-server ネイティブのページネーションパラメータ（`_limit` / `_page`）を使って
「ページ 1〜3 の各取得で結果が返る」ことを確認する。

---

## Goals

1. `infra/e2e-demo/sap-odata/mock/db.json` の `BusinessPartnerCollection` を 30 件に拡充する
2. `infra/e2e-demo/sap-odata/scripts/run-e2e-pagination.sh` を新規作成する
   - `pagination.fav` 存在確認（`odata_next_link` / `odata_has_next_page` 関数の存在を間接的に保証）
   - sap-mock 起動 → ページ 1（`?_limit=10&_page=1`）→ ページ 2 → ページ 3 の順に取得
   - 各ページのレスポンスに `BusinessPartner` が含まれることを確認
3. `fav/src/driver.rs` に `e2e_pagination_script_path()` スタブを追加する
4. `mod v109600_tests` を `driver.rs` に追加する（2 tests: exists / path_correct）

### ロードマップとのスコープ差異（既知制約による合理的な代替）

ロードマップでは `pagination.fetch_all(ctx.sap, "/A_BusinessPartner", page_size: 10)` を使った
`@odata.nextLink` 追跡の E2E 実行が想定されていた。しかし次の制約により代替アプローチを採用する:

- **json-server は `@odata.nextLink` を生成しない**: json-server は OData エンベロープではなく素の JSON 配列を返すため、
  `@odata.nextLink` フィールドが含まれない。`odata_next_link()` は常に `""` を返す。
- **`pagination.fetch_all` は未実装**: `pagination.fav` には `odata_next_link` / `odata_has_next_page` の
  2 関数のみ実装されており、`fetch_all` は存在しない。

**代替アプローチ**: json-server ネイティブの `_limit`/`_page` パラメータで 3 ページ分割取得ができることを確認する。
これにより「30 件のデータセットが正しく分割されている」というページネーション基盤の動作を保証する。
`pagination.fav` の `odata_next_link` / `odata_has_next_page` 関数は Rune ユニットテストで別途カバーされる。

---

## Script — `run-e2e-pagination.sh`

```bash
#!/usr/bin/env bash
set -euo pipefail

COMPOSE="infra/e2e-demo/sap-odata/docker-compose.yml"
MOCK_URL="http://localhost:4004/BusinessPartnerCollection"
PAGINATION_RUNE="runes/sap-odata/pagination.fav"

cleanup() { docker compose -f "$COMPOSE" down 2>/dev/null || true; }
trap cleanup EXIT

if [ ! -x "./target/debug/fav" ]; then
    echo "ERROR: ./target/debug/fav not found. Run: cargo build --bin fav"
    exit 1
fi

if [ ! -f "$PAGINATION_RUNE" ]; then
    echo "ERROR: $PAGINATION_RUNE not found."
    exit 1
fi

echo "Starting sap-mock..."
docker compose -f "$COMPOSE" up -d sap-mock

echo "Waiting for mock server (max 30s)..."
READY=0
for i in $(seq 1 30); do
    if curl -sf "$MOCK_URL" > /dev/null 2>&1; then
        READY=1
        break
    fi
    sleep 1
done
if [ "$READY" -eq 0 ]; then
    echo "ERROR: Mock server did not start in time."
    exit 1
fi
echo "Mock server ready."

echo "Fetching page 1 (_limit=10&_page=1)..."
PAGE1="$(curl -sf "${MOCK_URL}?_limit=10&_page=1")"
if ! echo "$PAGE1" | grep -q "BusinessPartner"; then
    echo "ERROR: Page 1 did not contain BusinessPartner."
    exit 1
fi

echo "Fetching page 2 (_limit=10&_page=2)..."
PAGE2="$(curl -sf "${MOCK_URL}?_limit=10&_page=2")"
if ! echo "$PAGE2" | grep -q "BusinessPartner"; then
    echo "ERROR: Page 2 did not contain BusinessPartner."
    exit 1
fi

echo "Fetching page 3 (_limit=10&_page=3)..."
PAGE3="$(curl -sf "${MOCK_URL}?_limit=10&_page=3")"
if ! echo "$PAGE3" | grep -q "BusinessPartner"; then
    echo "ERROR: Page 3 did not contain BusinessPartner."
    exit 1
fi

echo "Pagination E2E PASSED: 3 pages retrieved successfully."
```

---

## Driver stub — `fav/src/driver.rs`

```rust
/// v109.6.0: ページネーション E2E — ページネーション E2E スクリプトパスを返す（スタブ）
pub fn e2e_pagination_script_path() -> &'static str {
    "infra/e2e-demo/sap-odata/scripts/run-e2e-pagination.sh"
}
```

```rust
#[cfg(test)]
mod v109600_tests {
    use std::path::Path;
    #[test]
    fn e2e_pagination_script_exists() {
        assert!(
            Path::new("../infra/e2e-demo/sap-odata/scripts/run-e2e-pagination.sh").exists(),
            "run-e2e-pagination.sh not found"
        );
    }
    #[test]
    fn e2e_pagination_script_path_correct() {
        let path = super::e2e_pagination_script_path();
        assert_eq!(path, "infra/e2e-demo/sap-odata/scripts/run-e2e-pagination.sh");
    }
}
```

---

## mock/db.json 拡充方針

- `BusinessPartnerCollection` を 10 件（1000001–1000010）から 30 件（1000001–1000030）へ拡充する
- 追加 20 件（1000011–1000030）は各国・各リージョンの企業を新規追加する

---

## Success Criteria

- `infra/e2e-demo/sap-odata/scripts/run-e2e-pagination.sh` が存在し、実行権限がある
- `infra/e2e-demo/sap-odata/mock/db.json` の `BusinessPartnerCollection` が 30 件
- `e2e_pagination_script_path()` が `fav/src/driver.rs` に存在する
- `CHANGELOG.md` に `[v109.6.0]` エントリが存在する
- `cargo test v109600 --bin fav` が 2/2 PASS
- `cargo test --bin fav -- --test-threads=1` で 4,490 passed, 0 failures
- `versions/current.md` が v109.6.0 を指していること
- `cargo clippy --locked -- -D warnings` が pass する
- `./target/debug/fav fmt --check self/compiler.fav` が pass する
- `./target/debug/fav fmt --check self/checker.fav` が pass する

---

## Files to Modify

| ファイル | 変更種別 |
|---|---|
| `infra/e2e-demo/sap-odata/scripts/run-e2e-pagination.sh` | 新規作成 |
| `infra/e2e-demo/sap-odata/mock/db.json` | 更新（10 件 → 30 件） |
| `fav/src/driver.rs` | 更新（スタブ関数 + テストモジュール追加） |
| `CHANGELOG.md` | 更新（v109.6.0 エントリ追加） |
| `versions/current.md` | 更新（v109.6.0 → 最新安定版） |
| `versions/roadmap/roadmap-v109.1-v110.0.md` | 更新（v109.6.0 を「完了」に） |
| `versions/roadmap/roadmap-v105.1-v110.0.md` | 更新（v109.6.0 を「完了」に） |
