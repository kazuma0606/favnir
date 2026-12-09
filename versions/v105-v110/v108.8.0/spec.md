# v108.8.0 Spec — ミニスモーク（初の動的検証）

Date: 2026-09-15
Status: DRAFT

---

## Background

v100.1 以来初めて `fav run` を実際に動的実行するバージョン。
Docker Compose で SAP mock を起動し、`fav run pipeline.fav` の終了コードと出力を確認する。
Docker が利用できない環境では、スクリプトの存在確認（静的テスト）にフォールバックする。

v108.8.0 では以下の 2 点を実施する:
1. `infra/e2e-demo/sap-odata/scripts/run-mini-smoke.sh` を新規作成する
2. `driver.rs` に `mini_smoke_script_path` スタブ関数と `mod v108800_tests` を追加する

---

> **NOTE**: Docker が利用できない環境では静的テスト（ファイル存在確認）のみ実施する。
> Docker が利用可能な場合は T4b（動的確認）も実施することを推奨する。

---

## Goals

1. `mini_smoke_script_path() -> &'static str` スタブ関数を `fav/src/driver.rs` に追加する。
   - スモークテストスクリプトのパスを返す（`"infra/e2e-demo/sap-odata/scripts/run-mini-smoke.sh"`）。
2. `mod v108800_tests` を `driver.rs` に追加し、2 テストで動作確認する。
3. `infra/e2e-demo/sap-odata/scripts/run-mini-smoke.sh` を新規作成する（bash スクリプト）。

---

## API / 関数シグネチャ

```rust
/// v108.8.0: ミニスモーク — SAP mini smoke テストスクリプトのパスを返す（スタブ）
/// NOTE: v108.8.0 はスタブ実装。後続バージョンで `fav run` 動的実行と統合予定。
pub fn mini_smoke_script_path() -> &'static str {
    "infra/e2e-demo/sap-odata/scripts/run-mini-smoke.sh"
}
```

---

> **NOTE**: `mini_smoke_script_path()` が返すパスは `"infra/..."` 形式（`../` なし）。
> `mini_smoke_script_exists` テストでは cargo test CWD（`fav/`）から `"../infra/..."` を使用する。

---

## スクリプト

`infra/e2e-demo/sap-odata/scripts/run-mini-smoke.sh` の内容:

```bash
#!/usr/bin/env bash
# v108.8.0: Mini Smoke Test — Docker Compose で SAP mock を起動して fav run を実行する
set -euo pipefail

COMPOSE="infra/e2e-demo/sap-odata/docker-compose.yml"

echo "=== Mini Smoke Test ==="
docker compose -f "$COMPOSE" up -d sap-mock

echo "Waiting for SAP mock..."
for i in $(seq 1 15); do
  if curl -sf http://localhost:3000/A_BusinessPartner > /dev/null 2>&1; then
    echo "SAP mock is ready."
    break
  fi
  sleep 1
done

echo "Running fav run pipeline.fav..."
./target/debug/fav run infra/e2e-demo/sap-odata/pipeline.fav

echo "=== Mini Smoke: PASSED ==="
docker compose -f "$COMPOSE" down
```

---

## テスト

```rust
#[cfg(test)]
mod v108800_tests {
    #[test]
    fn mini_smoke_script_exists() {
        assert!(
            std::path::Path::new("../infra/e2e-demo/sap-odata/scripts/run-mini-smoke.sh").exists(),
            "run-mini-smoke.sh should exist"
        );
    }
    #[test]
    fn mini_smoke_script_path_correct() {
        let path = super::mini_smoke_script_path();
        assert_eq!(
            path,
            "infra/e2e-demo/sap-odata/scripts/run-mini-smoke.sh",
            "mini_smoke_script_path should return exact script path"
        );
    }
}
```

---

## Success Criteria

- `mini_smoke_script_path` が `fav/src/driver.rs` に存在する
- `infra/e2e-demo/sap-odata/scripts/run-mini-smoke.sh` が存在する
- `cargo test v108800 --bin fav` が 2/2 PASS
- `cargo test -j8 -- --test-threads=1` で 4,472 passed, 0 failures
- `CHANGELOG.md` に `[v108.8.0]` エントリが存在する（`changelog_has_v108_8_0` テストは追加しない — スプリントスタブバージョンの慣例）
- `versions/current.md` が v108.8.0 を指している
- `versions/roadmap/roadmap-v108.1-v109.0.md` の v108.8.0 行が「完了」
- `versions/roadmap/roadmap-v105.1-v110.0.md` の v108.8.0 行が「完了」

---

## Files to Modify

| ファイル | 変更内容 |
|---|---|
| `fav/src/driver.rs` | `mini_smoke_script_path` 関数追加 + `mod v108800_tests` 追加 |
| `infra/e2e-demo/sap-odata/scripts/run-mini-smoke.sh` | 新規作成（ミニスモークテストスクリプト）+ `chmod +x` 付与 |
| `CHANGELOG.md` | v108.8.0 エントリ追加 |
| `versions/current.md` | 最新安定版・進行中バージョン・次に切る版・インストールコマンド更新 |
| `versions/roadmap/roadmap-v108.1-v109.0.md` | v108.8.0 行を「完了」に更新 |
| `versions/roadmap/roadmap-v105.1-v110.0.md` | v108.8.0 行を「完了」に更新 |
