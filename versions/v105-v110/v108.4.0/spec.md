# v108.4.0 Spec — `fav doctor` v2

Date: 2026-09-15
Status: DRAFT

---

## Background

v104.3.0 で `fav doctor --sap` オプションを実装した。v108.4.0 では SAP 統合固有の 15 項目チェックを
`fav doctor` のデフォルト動作に統合するスタブを追加する。

本バージョンはスタブ実装（チェック項目リストを返す関数 + テスト）のみとし、
CLI コマンドへの本統合は後続バージョンで行う。

---

## Goals

1. `doctor_v2_check_items` スタブ関数を `fav/src/driver.rs` に追加する。
   - SAP 統合固有の 15 項目チェック名を `Vec<&'static str>` で返す。
2. `mod v108400_tests` を `driver.rs` に追加し、2 テストで動作確認する。

---

## API / 関数シグネチャ

```rust
/// v108.4.0: `fav doctor` v2 — SAP 統合固有 15 項目チェック一覧を返す（スタブ）
/// NOTE: v108.4.0 はスタブ実装。後続バージョンで fav doctor CLI コマンドと統合予定。
pub fn doctor_v2_check_items() -> Vec<&'static str> {
    vec![
        "Cargo.toml version",
        "fav.toml [sap] section",
        "SAP_BASE_URL env var",
        "Http.get_with_headers in vm.rs",
        "Base64.encode in vm.rs",
        "runes/sap-odata/client.fav",
        "runes/sap-odata/csrf.fav",
        "runes/sap-odata/batch.fav",
        "runes/sap-odata/circuit_breaker.fav",
        "infra/e2e-demo/sap-odata/docker-compose.yml",
        "docker-compose.yml uses json-server",
        "RetryPolicy in ast.rs",
        "examples/sap-basic/main.fav",
        "SAP mock connection check",
        "GitHub Actions e2e.yml",
    ]
}
```

### ロードマップのチェック出力例

```bash
$ fav doctor

Favnir Doctor Check (v2)

  [✓] Cargo.toml version = 108.0.0
  [✓] fav.toml [sap] セクションが存在する
  [✓] SAP_BASE_URL 環境変数が設定されている
  [✓] Http.get_with_headers が vm.rs に実装されている
  [✓] Base64.encode が vm.rs に実装されている
  [✓] runes/sap-odata/client.fav が存在する
  [✓] runes/sap-odata/csrf.fav が存在する
  [✓] runes/sap-odata/batch.fav が存在する（v106.0 新規）
  [✓] runes/sap-odata/circuit_breaker.fav が存在する（v108.0 新規）
  [✓] infra/e2e-demo/sap-odata/docker-compose.yml が存在する
  [✓] docker-compose.yml が json-server を使用している
  [✓] RetryPolicy が ast.rs に定義されている（v108.0 新規）
  [✓] examples/sap-basic/main.fav が存在する
  [!] SAP mock への接続確認: localhost:3000 に接続できません
  [-] GitHub Actions e2e.yml: 未設定（v110.0 で追加予定）

Result: 13/15 checks passed (1 warning, 1 pending)
```

---

## テスト

```rust
#[cfg(test)]
mod v108400_tests {
    #[test]
    fn doctor_v2_function_defined() {
        let src = std::fs::read_to_string("src/driver.rs")
            .expect("src/driver.rs should be readable");
        assert!(
            src.contains("pub fn doctor_v2_check_items"),
            "driver.rs should define doctor_v2_check_items function"
        );
    }
    #[test]
    fn doctor_v2_has_fifteen_checks() {
        let items = super::doctor_v2_check_items();
        assert_eq!(items.len(), 15, "doctor v2 should have exactly 15 check items");
    }
}
```

---

## Success Criteria

- `doctor_v2_check_items` が `fav/src/driver.rs` に存在する
- `cargo test v108400 --bin fav` が 2/2 PASS
- `cargo test -j8 -- --test-threads=1` で 4,464 passed, 0 failures
- `CHANGELOG.md` に `[v108.4.0]` エントリが存在する
- `versions/current.md` が v108.4.0 を指している
- `versions/roadmap/roadmap-v108.1-v109.0.md` の v108.4.0 行が「完了」
- `versions/roadmap/roadmap-v105.1-v110.0.md` の v108.4.0 行が「完了」

---

## Files to Modify

| ファイル | 変更内容 |
|---|---|
| `fav/src/driver.rs` | `doctor_v2_check_items` 関数追加 + `mod v108400_tests` 追加 |
| `CHANGELOG.md` | v108.4.0 エントリ追加 |
| `versions/current.md` | 最新安定版・進行中バージョン・次に切る版・インストールコマンド更新 |
| `versions/roadmap/roadmap-v108.1-v109.0.md` | v108.4.0 行を「完了」に更新 |
| `versions/roadmap/roadmap-v105.1-v110.0.md` | v108.4.0 行を「完了」に更新 |
