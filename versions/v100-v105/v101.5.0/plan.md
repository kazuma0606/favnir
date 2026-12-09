# Plan: v101.5.0 — `fav sap ping` コマンド

## 実装順序

### Step 1: `fav/src/driver.rs` — `cmd_sap_ping` 関数追加

既存の `cmd_doctor_run` などの近傍に追加する。

```rust
// ── v101.5.0: fav sap ping ──────────────────────────────────────────────────

pub fn cmd_sap_ping(cfg: &crate::toml::SapTomlConfig) -> String {
    let base_url = match cfg.base_url.as_deref() {
        Some(u) => u.to_string(),
        None => return "error: SAP base_url is not configured".to_string(),
    };
    let client   = cfg.client.as_deref().unwrap_or("100");
    let username = cfg.username.as_deref().unwrap_or("");
    let password = cfg.password.as_deref().unwrap_or("");
    let auth     = cfg.auth.as_deref().unwrap_or("basic");

    let auth_label = if auth == "bearer" { "Bearer" } else { "Basic" };
    let test_url   = format!("{}/A_BusinessPartner?$top=1", base_url);

    let creds      = format!("{}:{}", username, password);
    use base64::Engine as _;
    let encoded    = base64::engine::general_purpose::STANDARD.encode(creds.as_bytes());
    let auth_header = format!("Basic {}", encoded);

    let mut output = format!(
        "Checking SAP connection...\n  URL:    {}\n  Client: {}\n  Auth:   {}\n",
        base_url, client, auth_label
    );

    let start = std::time::Instant::now();
    let result = ureq::get(&test_url)
        .set("Authorization", &auth_header)
        .set("sap-client", client)
        .set("Accept", "application/json")
        .timeout(std::time::Duration::from_millis(10_000))
        .call();
    let elapsed = start.elapsed().as_millis();

    match result {
        Ok(resp) => {
            let status = resp.status();
            output.push_str(&format!("\n  GET /A_BusinessPartner?$top=1 ... {} ({elapsed}ms)\n\nSAP connection: OK\n", status));
        }
        Err(ureq::Error::Status(status, _)) => {
            output.push_str(&format!("\n  GET /A_BusinessPartner?$top=1 ... {} ({elapsed}ms)\n\nSAP connection: FAILED — HTTP {}\n", status, status));
        }
        Err(e) => {
            output.push_str(&format!("\n  GET /A_BusinessPartner?$top=1 ... error ({elapsed}ms)\n\nSAP connection: FAILED — {}\n", e));
        }
    }
    output
}
```

### Step 2: `fav/src/main.rs` — `Some("sap")` サブコマンド追加

`use` 宣言に `cmd_sap_ping` を追加し、`Some("doctor")` ブロックの近傍に以下を追加する:

```rust
// ── v101.5.0: fav sap ping ───────────────────────────────────────────────────
Some("sap") => {
    let sub = args.get(2).map(|s| s.as_str());
    match sub {
        Some("ping") => {
            let cwd = std::env::current_dir().unwrap_or_default();
            let toml = crate::toml::FavToml::find_root(&cwd)
                .and_then(|root| crate::toml::FavToml::load(&root));
            let sap_cfg = toml.as_ref().and_then(|t| t.sap.as_ref());
            match sap_cfg {
                Some(cfg) => print!("{}", cmd_sap_ping(cfg)),
                None => {
                    eprintln!("error: [sap] section not found in fav.toml");
                    process::exit(1);
                }
            }
        }
        _ => {
            eprintln!("usage: fav sap ping");
            process::exit(1);
        }
    }
}
```

### Step 3: `CHANGELOG.md` — v101.5.0 エントリ追加

最上部に追加する。

### Step 4: `fav/Cargo.toml` — バージョン更新

`version = "101.4.0"` → `version = "101.5.0"` に変更する。

### Step 5: `fav/src/driver.rs` — テストモジュール追加

`mod v101400_tests { ... }` の直後に `mod v101500_tests` を追加する。
driver.rs 内の全 `101.4.0` 文字列を `101.5.0` に一括置換する。

- テスト 1: `cmd_sap_ping_exists_in_driver`
  - `include_str!("driver.rs").contains("pub fn cmd_sap_ping")`
- テスト 2: `main_rs_has_sap_subcommand`
  - `include_str!("main.rs").contains("\"sap\"")`

### Step 6: `versions/current.md` — v101.5.0 に更新

- 「最終更新」行を `2026-09-06 (v101.5.0)` に更新する
- 「最新安定版」を `v101.5.0` に更新する

### Step 7: `cargo build` + `cargo test` — 全テスト通過確認

`cargo build` が成功することを確認する。
`cargo test -j 8 -- --test-threads=1` で 4,313 tests, 0 failures を確認する。

### Step 8: CI チェック

- `cargo clippy --locked -- -D warnings` が pass することを確認する
- `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する
