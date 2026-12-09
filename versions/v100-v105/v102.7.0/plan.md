# Plan: v102.7.0 — E2E デモ

---

## 実装ステップ（依存順）

### Step 1: バージョン更新

`fav/Cargo.toml` の `version` を `102.6.0` → `102.7.0` に更新する。

---

### Step 2: CHANGELOG 更新（テストより先）

`CHANGELOG.md` 先頭に `## [v102.7.0]` エントリを追加する。
（`changelog_has_v102_7_0` テストがビルド時に通るよう、テストモジュール追加前に実施する）

内容:
- `infra/e2e-demo/sap-odata/api.fav` 新規作成（BusinessPartnerApi `api` 宣言）
- `infra/e2e-demo/sap-odata/scripts/run-e2e.sh` に API Exposure デモ手順追記
- `fav/src/driver.rs`: `mod v102700_tests`（2 tests）追加

---

### Step 3: `infra/e2e-demo/sap-odata/api.fav` 新規作成

以下の内容で新規作成する:

```favnir
-- SAP BusinessPartner API 宣言（v102.7.0 E2E デモ）
-- fav serve api.fav --port 8080 --token secret で起動する

api BusinessPartnerApi {
    auth: Bearer
    GET /partners               -> Page<BusinessPartner>
    GET /partners/{id: String}  -> BusinessPartner
}
```

---

### Step 4: `infra/e2e-demo/sap-odata/scripts/run-e2e.sh` 追記

既存の `run-e2e.sh` 末尾に API Exposure デモ手順を追記する。
既存スクリプトはモック起動・pipeline 実行手順のみ記述しているため、
`fav serve` / `fav build --target lambda-api` / `fav api-spec` の手順を追加する。

```bash
echo ""
echo "=== SAP API Exposure E2E Demo ==="
echo "以下のコマンドで SAP データを REST API として公開できます:"
echo ""
echo "  # API サーバー起動"
echo "  fav serve infra/e2e-demo/sap-odata/api.fav --port 8080 --token secret"
echo ""
echo "  # リクエスト確認（別ターミナルで実行）"
echo "  curl -H 'Authorization: Bearer secret' http://localhost:8080/partners"
echo ""
echo "  # Lambda ハンドラ生成"
echo "  fav build --target lambda-api infra/e2e-demo/sap-odata/api.fav --out /tmp/lambda-handler/"
echo ""
echo "  # OpenAPI スキーマ出力"
echo "  fav api-spec infra/e2e-demo/sap-odata/api.fav --format openapi"
```

---

### Step 5: `fav/src/driver.rs` — `mod v102700_tests` 追加 + バージョン文字列更新

- `mod v102600_tests` の直前に `mod v102700_tests { ... }` を追加（2 テスト）
- driver.rs 内の `102.6.0` を `102.7.0` に一括更新（`replace_all: true`）
- `grep "102\.6" fav/src/driver.rs` で旧バージョン文字列が残っていないことを確認

---

### Step 6: ロードマップ更新

- `roadmap-v102.1-v103.0.md`: v102.7.0 行を「完了 ✅」に更新
- `roadmap-v100.1-v105.0.md`: 同行を「完了 ✅」に更新

---

### Step 7: `versions/current.md` 更新

- 最終更新: `2026-09-08 (v102.7.0)`
- 最新安定版: `v102.7.0 — E2E デモ — 4,339 tests`
- 進行中バージョン: `v102.8.0`

---

### Step 8: ビルド & テスト

```bash
cargo build
cargo test -- --test-threads=1
# 期待: 4,339 tests, 0 failures
```

---

### Step 9: 最終 CI チェック

```bash
cargo clippy --locked -- -D warnings
./target/debug/fav fmt --check self/compiler.fav
./target/debug/fav fmt --check self/checker.fav
```
