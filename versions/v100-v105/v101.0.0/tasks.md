# Tasks: v101.0.0 — SAP E2E Foundation 1.0 宣言 ★クリーンアップ

Status: COMPLETE

---

## T0: 着手前確認

- [x] `fav/Cargo.toml` の version が `100.9.0` であることを確認する
- [x] `fav/src/driver.rs` に `mod v100900_tests` が存在することを確認する
- [x] `MILESTONE.md` に `v101.0.0` エントリがまだないことを確認する
- [x] `CHANGELOG.md` の最新エントリが `v100.9.0` であることを確認する

---

## T1: `CHANGELOG.md` — v101.0.0 エントリ追加

- [x] 最上部に v101.0.0 エントリを追加する
  - [x] 「SAP E2E Foundation 1.0 宣言（v100.1.0〜v100.9.0 スプリント完結）」を記載する
  - [x] 「cargo clean 実施・ビルド生成物整理」を記載する
  - [x] 「全テスト再確認（4,303 tests, 0 failures）」を記載する

---

## T2: `MILESTONE.md` — v101.0.0 エントリ追加

- [x] 既存エントリの前に v101.0.0 エントリを追加する
  - [x] 宣言文を含める（「Favnir の SAP 統合が、初めて実際に動いた。」）
  - [x] `SAP E2E Foundation 1.0` という文字列を含める（テスト確認用）

---

## T3: `fav/Cargo.toml` — バージョン更新

- [x] `version = "100.9.0"` → `version = "101.0.0"` に変更する

---

## T4: `fav/src/driver.rs` — テストモジュール追加

- [x] `mod v100900_tests { ... }` の直前に `mod v101000_tests` を追加する
- [x] `cargo_toml_version_is_101_0_0` テストを追加する
  - [x] `include_str!("../Cargo.toml").contains("version = \"101.0.0\"")` を確認する
- [x] `changelog_has_v101_0_0` テストを追加する
  - [x] `include_str!("../CHANGELOG.md").contains("v101.0.0")` を確認する
- [x] `milestone_has_sap_e2e_foundation` テストを追加する
  - [x] `include_str!("../../MILESTONE.md").contains("SAP E2E Foundation")` を確認する
- [x] `sap_mock_docker_compose_uses_json_server` テストを追加する
  - [x] `include_str!("../../infra/e2e-demo/sap-odata/docker-compose.yml").contains("json-server")` を確認する
  - [x] `include_str!` パス基準は `fav/src/`（`../../` = リポジトリルート）
- [x] driver.rs 内の `contains("version = \"100.9.0\"")` を `contains("version = \"101.0.0\"")` に一括更新する
- [x] driver.rs 内の `contains("100.9.0")` を `contains("101.0.0")` に一括更新する
  - [x] 前バージョンのテスト名（`cargo_toml_version_is_100_9_0` 等）は改変しない（一括置換の対象は `contains(...)` 内の文字列のみ）

---

## T5: `versions/current.md` — v101.0.0 に更新

- [x] 「最終更新」行を `2026-09-06 (v101.0.0)` に更新する
- [x] 「最新安定版」を `v101.0.0` に更新する
- [x] 「進行中バージョン」欄を次スプリント `v101.1.0〜` に更新する
- [x] 「次に切る版」欄を更新する

---

## T6: `cargo clean` — ビルド生成物整理

- [x] `cargo clean` を実施する
- [x] `fav/tmp/hello.fav` の存在を確認する
  - [x] 存在しない場合は以下の内容で復元する:
    ```
    fn add(a: Int, b: Int) -> Int { a + b }
    fn main() -> Bool { add(1, 2) == 3 }
    ```

---

## T7: `cargo build` — バイナリ再生成

- [x] `cargo build` が成功することを確認する
- [x] `./target/debug/fav` が生成されていることを確認する

---

## T8: `cargo test` — 全テスト再確認（cargo clean 後）

- [x] `cargo test -j 8 -- --test-threads=1` で 4,303 tests, 0 failures を確認する

---

## T9: ロードマップ更新

- [x] `versions/roadmap/roadmap-v100.1-v105.0.md` の Sprint 1 状態を「完了」に更新する
- [x] `versions/roadmap/roadmap-v100.1-v101.0.md` の v101.0.0 ステータスを「完了」に更新する（Status: 行がある場合）

---

## T10: 最終 CI チェック（宣言バージョン）

- [x] `cargo clippy --locked -- -D warnings` が pass することを確認する（CI と同じフラグ）
- [x] `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- [x] `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する
