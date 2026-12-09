# v109.6.0 Plan — ページネーション E2E

---

## 実装順序

> tasks.md との対応: Step 1 = T2、Step 2 = T3、Step 3 = T4、Step 4 = T5、Step 5 = T6、Step 6 = T7
> （T0: 事前確認、T1: CHANGELOG 更新 は tasks.md 固有タスクのため plan.md の Step には含まない）

### Step 1: `mock/db.json` 拡充（他ステップの前提）

`infra/e2e-demo/sap-odata/mock/db.json` の `BusinessPartnerCollection` に
1000011〜1000030 の 20 件を追加する。

追加例（各国・各リージョンを網羅）:
- 1000011: Mexico City MX
- 1000012: Toronto CA
- 1000013: London GB
- 1000014: Seoul KR
- 1000015: Amsterdam NL
- 1000016: Zurich CH
- 1000017: Dubai AE
- 1000018: Mumbai IN
- 1000019: Shanghai CN
- 1000020: Milan IT
- 1000021: Warsaw PL
- 1000022: Johannesburg ZA
- 1000023: Buenos Aires AR
- 1000024: Jakarta ID
- 1000025: Riyadh SA
- 1000026: Oslo NO
- 1000027: Helsinki FI
- 1000028: Vienna AT
- 1000029: Taipei TW
- 1000030: Istanbul TR

### Step 2: `run-e2e-pagination.sh` 新規作成

`infra/e2e-demo/sap-odata/scripts/run-e2e-pagination.sh` を作成し `chmod +x` で実行権限を付与する。

スクリプトの流れ:
1. `set -euo pipefail`
2. `./target/debug/fav` 存在チェック
3. `cleanup()` 関数: `docker compose down`（FAV_PID 管理は不要）
4. `trap cleanup EXIT`
5. `runes/sap-odata/pagination.fav` 存在確認
6. sap-mock 起動（`docker compose up -d sap-mock`）
7. mock 起動待ち（最大 30 秒 / `curl -sf "$MOCK_URL"`）
8. ページ 1 取得 (`?_limit=10&_page=1`) → `grep -q "BusinessPartner"` で検証
9. ページ 2 取得 (`?_limit=10&_page=2`) → `grep -q "BusinessPartner"` で検証
10. ページ 3 取得 (`?_limit=10&_page=3`) → `grep -q "BusinessPartner"` で検証
11. 成功メッセージ出力

### Step 3: `fav/src/driver.rs` 更新

1. `e2e_pagination_script_path()` 関数を `e2e_csrf_script_path()` の直後に追加する
2. `mod v109600_tests` ブロック全体を `mod v109500_tests` の直前に挿入する
   - `use super::*` は不要（`super::e2e_pagination_script_path` を直接呼び出す）
   - `#[cfg(test)]` は 1 つだけ付与する

### Step 4: テスト実行

```bash
cargo test v109600 --bin fav          # 2/2 PASS を確認
cargo test --bin fav -- --test-threads=1  # 4,490 passed, 0 failures を確認
```

### Step 5: ドキュメント更新

- `CHANGELOG.md` 先頭に v109.6.0 エントリを追加する
- `versions/current.md` を v109.6.0 に更新する
- `versions/roadmap/roadmap-v109.1-v110.0.md` の v109.6.0 行を「完了」に更新する
- `versions/roadmap/roadmap-v105.1-v110.0.md` の v109.6.0 行を「完了」に更新する

### Step 6: CI チェック

```bash
cargo clippy --locked -- -D warnings
./target/debug/fav fmt --check self/compiler.fav
./target/debug/fav fmt --check self/checker.fav
```
