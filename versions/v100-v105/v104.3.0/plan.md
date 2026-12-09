# v104.3.0 Plan — `fav doctor --sap`

Date: 2026-09-10
Status: 未着手

---

## 実装ステップ

### Step 1: 事前確認

- `fav/Cargo.toml` の version が `104.0.0` であることを確認する（v104.x.0 はパッチバージョンのため Cargo.toml のバージョン更新は不要。`104.0.0` のまま維持する）
- `fav/src/driver.rs` に `mod v104200_tests` が存在することを確認する
- `fav/src/driver.rs` の `cmd_doctor_run` / `cmd_doctor_collect` / `DoctorCheck` / `DoctorStatus` を確認する
- `fav/src/main.rs` の `Some("doctor")` アーム（行 1844 付近）の現状を確認する

### Step 2: driver.rs に cmd_doctor_sap_run を追加

`cmd_doctor_run()` の直後（`doctor_check_paper_rune` の前）に以下を追加する:

```rust
pub fn cmd_doctor_sap_run() -> Vec<DoctorCheck> {
    let mut checks = Vec::new();

    // 1. fav.toml [sap] セクション
    let fav_toml = std::fs::read_to_string("fav.toml").unwrap_or_default();
    checks.push(DoctorCheck {
        status: if fav_toml.contains("[sap]") { DoctorStatus::Ok } else { DoctorStatus::Warn },
        label: "fav.toml [sap] セクションが存在する".to_string(),
        detail: if fav_toml.contains("[sap]") { "found".to_string() } else { "not found — add [sap] section to fav.toml".to_string() },
    });

    // 2. SAP_BASE_URL 環境変数
    let base_url = std::env::var("SAP_BASE_URL").unwrap_or_default();
    checks.push(DoctorCheck {
        status: if !base_url.is_empty() { DoctorStatus::Ok } else { DoctorStatus::Warn },
        label: "SAP_BASE_URL 環境変数が設定されている".to_string(),
        detail: if !base_url.is_empty() { base_url.clone() } else { "not set".to_string() },
    });

    // 3. Http.get_with_headers が vm.rs に実装されている
    let vm_src = include_str!("backend/vm.rs");
    checks.push(DoctorCheck {
        status: if vm_src.contains("get_with_headers") { DoctorStatus::Ok } else { DoctorStatus::Fail },
        label: "Http.get_with_headers が vm.rs に実装されている".to_string(),
        detail: if vm_src.contains("get_with_headers") { "found".to_string() } else { "not found in vm.rs".to_string() },
    });

    // 4. Base64.encode が vm.rs に実装されている
    checks.push(DoctorCheck {
        status: if vm_src.contains("Base64") { DoctorStatus::Ok } else { DoctorStatus::Fail },
        label: "Base64.encode が vm.rs に実装されている".to_string(),
        detail: if vm_src.contains("Base64") { "found".to_string() } else { "not found in vm.rs".to_string() },
    });

    // 5. runes/sap-odata/client.fav が存在する
    let client_exists = std::path::Path::new("../runes/sap-odata/client.fav").exists();
    checks.push(DoctorCheck {
        status: if client_exists { DoctorStatus::Ok } else { DoctorStatus::Warn },
        label: "runes/sap-odata/client.fav が存在する".to_string(),
        detail: if client_exists { "found".to_string() } else { "not found".to_string() },
    });

    // 6. runes/sap-odata/csrf.fav が存在する
    let csrf_exists = std::path::Path::new("../runes/sap-odata/csrf.fav").exists();
    checks.push(DoctorCheck {
        status: if csrf_exists { DoctorStatus::Ok } else { DoctorStatus::Warn },
        label: "runes/sap-odata/csrf.fav が存在する".to_string(),
        detail: if csrf_exists { "found".to_string() } else { "not found".to_string() },
    });

    // 7. infra/e2e-demo/sap-odata/mock/db.json が存在する
    let db_exists = std::path::Path::new("../infra/e2e-demo/sap-odata/mock/db.json").exists();
    checks.push(DoctorCheck {
        status: if db_exists { DoctorStatus::Ok } else { DoctorStatus::Warn },
        label: "infra/e2e-demo/sap-odata/mock/db.json が存在する".to_string(),
        detail: if db_exists { "found".to_string() } else { "not found".to_string() },
    });

    // 8. docker-compose.yml が json-server を使用している
    let compose = std::fs::read_to_string("../infra/e2e-demo/sap-odata/docker-compose.yml").unwrap_or_default();
    checks.push(DoctorCheck {
        status: if compose.contains("json-server") { DoctorStatus::Ok } else { DoctorStatus::Warn },
        label: "docker-compose.yml が json-server を使用している".to_string(),
        detail: if compose.contains("json-server") { "found".to_string() } else { "not found".to_string() },
    });

    // 9. fav sap ping（環境依存 — 常に Warn で SAP_BASE_URL が未設定 or 接続不可）
    checks.push(DoctorCheck {
        status: DoctorStatus::Warn,
        label: "fav sap ping: SAP_BASE_URL に接続できません".to_string(),
        detail: "mock が起動していない可能性 → fav sap-mock --port 4004 を実行してください".to_string(),
    });

    checks
}

pub fn cmd_doctor_sap_collect(checks: &[DoctorCheck]) -> String {
    let mut out = String::from("SAP Doctor Check\n\n");
    let base = cmd_doctor_collect(checks);
    out.push_str(&base);
    out
}
```

### Step 3: main.rs の Some("doctor") アームを更新

行 1844 付近の `Some("doctor")` アームを以下のように変更する:

```rust
Some("doctor") => {
    let sap = args.iter().any(|a| a == "--sap");
    if sap {
        let checks = driver::cmd_doctor_sap_run();
        let report = driver::cmd_doctor_sap_collect(&checks);
        println!("{report}");
    } else {
        let checks = driver::cmd_doctor_run();
        let report = driver::cmd_doctor_collect(&checks);
        println!("{report}");
    }
}
```

### Step 4: CHANGELOG 更新

`CHANGELOG.md` の先頭に v104.3.0 エントリを追加する。

### Step 5: driver.rs に v104300_tests 追加

- `#[cfg(test)]` を 1 つだけ付与する（二重記述しないこと）
- `v104200_tests` の `#[cfg(test)]` 行の直前に `v104300_tests` ブロックを挿入する
- テスト 1: `doctor_sap_run_returns_checks` — `cmd_doctor_sap_run().len() == 9`
- テスト 2: `doctor_sap_collect_has_header` — `cmd_doctor_sap_collect` の出力が `"SAP Doctor Check"` を含む
- `use super::*;` を追加する（`cmd_doctor_sap_run` / `cmd_doctor_sap_collect` を呼ぶため）

### Step 6: テスト実行

- `cargo test v104300` で 2/2 PASS を確認する
- `cargo test -- --test-threads=1` で全テスト通過を確認する

### Step 7: versions/current.md 更新

### Step 8: CI チェック

- `cargo clippy --locked -- -D warnings`
- `./target/debug/fav fmt --check self/compiler.fav`
- `./target/debug/fav fmt --check self/checker.fav`

---

## 注意事項

- `include_str!("backend/vm.rs")` は `fav/src/driver.rs` から見た相対パスで正しい
- ファイル存在確認（runes / infra）は runtime CWD = `fav/` 基準で `../runes/...` / `../infra/...`
- チェック 9（sap ping）は常に `DoctorStatus::Warn` — ネットワーク接続は行わない
- `cmd_doctor_sap_collect` は既存 `cmd_doctor_collect` を内部で呼ぶ（重複実装しない）
