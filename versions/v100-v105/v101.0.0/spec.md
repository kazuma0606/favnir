# Spec: v101.0.0 — SAP E2E Foundation 1.0 宣言 ★クリーンアップ

## Background

v100.1.0〜v100.9.0 の SAP E2E Foundation スプリントを総括し、
SAP OData 接続の基盤（Http.get_with_headers・Base64.encode・Docker mock サーバー・parser・write 系 API）が
実際に動作することを宣言する。

クリーンアップ（`cargo clean`）を実施し、ビルド生成物を整理した上で全テスト再確認を行う。

## 宣言文

> 「Favnir の SAP 統合が、初めて実際に動いた。
>
>  `Http.get_with_headers` が SAP OData に接続し、
>  `Base64.encode` が認証ヘッダーを生成し、
>  Docker の mock サーバーが JSON を返し、
>  `fav run pipeline.fav` がエラーなく終わる。
>
>  設計から動作へ——これが、SAP E2E Foundation 1.0 である。」

## Goals

1. `fav/Cargo.toml` のバージョンを `101.0.0` に更新する
2. `CHANGELOG.md` に v101.0.0 エントリを追加する
3. `MILESTONE.md` に v101.0.0 エントリ（宣言文）を追加する
4. `fav/src/driver.rs` に `mod v101000_tests`（4 件）を追加する
5. `versions/current.md` を v101.0.0 に更新する
6. `cargo clean` を実施し、ビルド生成物を整理する
7. `fav/tmp/hello.fav` を復元する
8. `cargo build` を実施して `./target/debug/fav` を再生成する
9. `cargo test` で 4,303 tests, 0 failures を再確認する（cargo clean 後）

## テストモジュール仕様（v101000_tests — 4 件）

```
mod v101000_tests {
    // use super::* は不要（外部シンボル未使用）

    #[test]
    fn cargo_toml_version_is_101_0_0() {
        // include_str!("../Cargo.toml").contains("version = \"101.0.0\"")
    }

    #[test]
    fn changelog_has_v101_0_0() {
        // include_str!("../CHANGELOG.md").contains("v101.0.0")
    }

    #[test]
    fn milestone_has_sap_e2e_foundation() {
        // include_str!("../../MILESTONE.md").contains("SAP E2E Foundation")
    }

    #[test]
    fn sap_mock_docker_compose_uses_json_server() {
        // include_str!("../../infra/e2e-demo/sap-odata/docker-compose.yml")
        //   .contains("json-server")
        // ※ include_str! パス基準は fav/src/ → ../../ = リポジトリルート
    }
}
```

## Success Criteria

- `cargo test -j 8 -- --test-threads=1` で 4,303 tests, 0 failures（cargo clean 後）
- `MILESTONE.md` に `SAP E2E Foundation` の記載がある
- `CHANGELOG.md` に `v101.0.0` の記載がある
- `cargo clean` 実施後に `cargo build` が成功する
- `fav/tmp/hello.fav` が存在する
- `cargo clippy --locked -- -D warnings` が pass する
- `./target/debug/fav fmt --check self/compiler.fav` が pass する
- `./target/debug/fav fmt --check self/checker.fav` が pass する

## Files to Modify

- `fav/Cargo.toml` — バージョン更新（100.9.0 → 101.0.0）
- `fav/src/driver.rs` — `mod v101000_tests` 追加（4 件）
- `CHANGELOG.md` — v101.0.0 エントリ追加
- `MILESTONE.md` — v101.0.0 エントリ追加（宣言文）
- `versions/current.md` — v101.0.0 に更新

## Notes

- `cargo clean` 後に `fav/tmp/hello.fav` が削除される場合があるので要確認・復元
- 正しい `hello.fav` の内容:
  ```favnir
  fn add(a: Int, b: Int) -> Int { a + b }
  fn main() -> Bool { add(1, 2) == 3 }
  ```
- `roadmap-v100.1-v105.0.md` の Sprint 1 状態を「完了」に更新する
