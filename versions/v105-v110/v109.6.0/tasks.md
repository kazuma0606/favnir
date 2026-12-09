# v109.6.0 Tasks — ページネーション E2E

Date: 2026-09-16
Status: COMPLETE

---

## T0: 事前確認

- [x] `fav/Cargo.toml` の version が `109.0.0` であることを確認する（非宣言バージョンのため Cargo.toml は更新しない）
- [x] `cargo test --bin fav -- --test-threads=1` で現在のベース数が 4,488 であることを確認する
- [x] `versions/current.md` の「最新安定版」が v109.5.0 を指していることを確認する
- [x] `fav/tmp/hello.fav` が存在することを確認する
- [x] `runes/sap-odata/pagination.fav` が存在することを確認する
- [x] `infra/e2e-demo/sap-odata/docker-compose.yml` のポートが `4004` であることを確認する（MOCK_URL と一致）
- [x] `fav/src/driver.rs` に `mod v109500_tests` が存在することを確認する（v109.5.0 完了の前提）
- [x] `infra/e2e-demo/sap-odata/mock/db.json` の `BusinessPartnerCollection` が 10 件であることを確認する

## T1: `CHANGELOG.md` 更新（T3 より前に実施）

- [x] 先頭に v109.6.0 エントリを追加する（total: 4,490 tests）
  ```markdown
  ## [v109.6.0] — 2026-09-16 — ページネーション E2E スクリプト整備

  ### Added
  - `infra/e2e-demo/sap-odata/scripts/run-e2e-pagination.sh` を新規作成（pagination.fav 存在確認 + mock サーバー 3 ページ取得確認）
  - `infra/e2e-demo/sap-odata/mock/db.json` の `BusinessPartnerCollection` を 10 件から 30 件に拡充
  - `e2e_pagination_script_path() -> &'static str` を `fav/src/driver.rs` に追加（ページネーション E2E スクリプトパス返却スタブ）
  - `mod v109600_tests` を `driver.rs` に追加（2 tests: e2e_pagination_script_exists / e2e_pagination_script_path_correct）

  Total: 4,490 tests
  ```

## T2: `mock/db.json` 拡充

- [x] `infra/e2e-demo/sap-odata/mock/db.json` の `BusinessPartnerCollection` に 1000011〜1000030 の 20 件を追加する
  - 合計 30 件になることを確認する
  - 追加データは各国のリアルな企業名・リージョン情報を使用する
    - 1000011: Mexican Industries SA（MX/CMX/Mexico City）
    - 1000012: Canadian Resources Inc（CA/ON/Toronto）
    - 1000013: London Capital Ltd（GB/ENG/London）
    - 1000014: Seoul Electronics Co（KR/11/Seoul）
    - 1000015: Amsterdam Logistics BV（NL/NH/Amsterdam）
    - 1000016: Zurich Financial AG（CH/ZH/Zurich）
    - 1000017: Dubai Trade LLC（AE/DU/Dubai）
    - 1000018: Mumbai Exports Pvt Ltd（IN/MH/Mumbai）
    - 1000019: Shanghai Commerce Co（CN/31/Shanghai）
    - 1000020: Milan Fashion SRL（IT/MI/Milan）
    - 1000021: Warsaw Industrial SP（PL/14/Warsaw）
    - 1000022: Johannesburg Mining Ltd（ZA/GT/Johannesburg）
    - 1000023: Buenos Aires Foods SA（AR/C/Buenos Aires）
    - 1000024: Jakarta Trading PT（ID/JK/Jakarta）
    - 1000025: Riyadh Petroleum Co（SA/01/Riyadh）
    - 1000026: Oslo Energy AS（NO/03/Oslo）
    - 1000027: Helsinki Tech OY（FI/01/Helsinki）
    - 1000028: Vienna Consulting GmbH（AT/9/Vienna）
    - 1000029: Taipei Semiconductor Corp（TW/TPE/Taipei）
    - 1000030: Istanbul Textiles AS（TR/34/Istanbul）

## T3: `run-e2e-pagination.sh` 新規作成

- [x] `infra/e2e-demo/sap-odata/scripts/run-e2e-pagination.sh` を新規作成し、`chmod +x` で実行権限を付与する
  - `set -euo pipefail`
  - `./target/debug/fav` 存在チェック（`[ ! -x "./target/debug/fav" ]`）
  - `cleanup()` 関数: `docker compose down`（FAV_PID 管理は不要）
  - `trap cleanup EXIT`
  - `runes/sap-odata/pagination.fav` 存在確認（`[ ! -f "$PAGINATION_RUNE" ]`）
  - sap-mock 起動（`docker compose -f "$COMPOSE" up -d sap-mock`）
  - mock 起動待ち（最大 30 秒 / `curl -sf "$MOCK_URL"`）
  - ページ 1 取得 (`${MOCK_URL}?_limit=10&_page=1`) → `grep -q "BusinessPartner"` で検証
  - ページ 2 取得 (`${MOCK_URL}?_limit=10&_page=2`) → `grep -q "BusinessPartner"` で検証
  - ページ 3 取得 (`${MOCK_URL}?_limit=10&_page=3`) → `grep -q "BusinessPartner"` で検証
  - 成功メッセージ `"Pagination E2E PASSED: 3 pages retrieved successfully."` を出力

## T4: `fav/src/driver.rs` 更新

- [x] `e2e_pagination_script_path` 関数を `e2e_csrf_script_path` の直後に追加する
  ```rust
  /// v109.6.0: ページネーション E2E — ページネーション E2E スクリプトパスを返す（スタブ）
  pub fn e2e_pagination_script_path() -> &'static str {
      "infra/e2e-demo/sap-odata/scripts/run-e2e-pagination.sh"
  }
  ```
- [x] `mod v109600_tests` ブロック全体（`#[cfg(test)]` アノテーション行を含む）を `mod v109500_tests` の直前に挿入する
  - `e2e_pagination_script_exists`: `Path::new("../infra/e2e-demo/sap-odata/scripts/run-e2e-pagination.sh").exists()` を検証する
  - `e2e_pagination_script_path_correct`: `assert_eq!(path, "infra/e2e-demo/sap-odata/scripts/run-e2e-pagination.sh")` を使う
- [x] `#[cfg(test)]` を 1 つだけ付与する
- [x] `use super::*` は不要（`super::e2e_pagination_script_path` を直接呼び出す）
- [x] 挿入後、`mod v109600_tests` が `mod v109500_tests` の直前に位置していることを確認する

## T5: テスト実行

- [x] `cargo test v109600 --bin fav` で 2/2 PASS を確認する
- [x] `cargo test --bin fav -- --test-threads=1` で 4,490 passed, 0 failures を確認する

## T6: ドキュメント更新

- [x] `versions/current.md` の「最終更新」を `v109.6.0` に更新する
- [x] `versions/current.md` の「最新安定版」を v109.6.0 — ページネーション E2E スクリプト整備 — 4,490 tests に更新する
- [x] `versions/current.md` の「進行中バージョン」を v109.7.0 に更新する
- [x] `versions/current.md` の「次に切る版」を v109.7.0 に更新する
- [x] `versions/current.md` のインストールコマンドは `"109.0.0"` のまま維持する（非宣言バージョンのため更新不要）
- [x] `versions/roadmap/roadmap-v109.1-v110.0.md` の v109.6.0 行を「完了」に更新する
- [x] `versions/roadmap/roadmap-v105.1-v110.0.md` の v109.6.0 行を「完了」に更新する

## T7: CI チェック

- [x] `cargo clippy --locked -- -D warnings` が pass することを確認する（CI と同じフラグ）
- [x] `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- [x] `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する

---

## 完了条件

- `infra/e2e-demo/sap-odata/scripts/run-e2e-pagination.sh` が存在し、実行権限がある
- `infra/e2e-demo/sap-odata/mock/db.json` の `BusinessPartnerCollection` が 30 件
- `e2e_pagination_script_path()` が `fav/src/driver.rs` に存在する
- `CHANGELOG.md` に `[v109.6.0]` エントリが存在する
- `cargo test v109600 --bin fav` が 2/2 PASS
- `cargo test --bin fav -- --test-threads=1` で 4,490 passed, 0 failures
- `versions/current.md` が v109.6.0 を指していること
- `versions/roadmap/roadmap-v109.1-v110.0.md` の v109.6.0 行が「完了」
- `versions/roadmap/roadmap-v105.1-v110.0.md` の v109.6.0 行が「完了」
- `cargo clippy --locked -- -D warnings` が pass する
- `./target/debug/fav fmt --check self/compiler.fav` が pass する
- `./target/debug/fav fmt --check self/checker.fav` が pass する
