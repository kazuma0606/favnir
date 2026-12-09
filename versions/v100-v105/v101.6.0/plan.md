# Plan: v101.6.0 — `fav sap-mock` コマンド

## 実装順序

### Step 1: `fav/Cargo.toml` — バージョン更新（最初に実施）

`version = "101.5.0"` → `version = "101.6.0"`

driver.rs 内の `contains("version = \"101.5.0\"")` → `contains("version = \"101.6.0\"")` も更新。

---

### Step 2: `fav/src/driver.rs` — `cmd_sap_mock` 関数追加

`mod v101500_tests` の直後に `// ── v101.6.0: fav sap-mock ──` コメントブロックと
`cmd_sap_mock` 関数を追加する。

```rust
// ── v101.6.0: fav sap-mock ──────────────────────────────────────────────────

/// ローカル SAP mock サーバーを起動する（`fav sap-mock`）。
/// db.json のトップレベルキーからエンドポイント一覧を自動生成して表示し、
/// `npx json-server` を子プロセスとして起動して終了まで待機する。
pub fn cmd_sap_mock(port: u16, data_path: &str) -> String {
    // 1. db.json 存在チェック
    if !std::path::Path::new(data_path).exists() {
        return format!("error: db.json not found: {}", data_path);
    }

    // 2. db.json パース → コレクション名列挙
    let raw = match std::fs::read_to_string(data_path) {
        Ok(s) => s,
        Err(e) => return format!("error: cannot read {}: {}", data_path, e),
    };
    let collections: Vec<String> = match serde_json::from_str::<serde_json::Value>(&raw) {
        Ok(v) => v.as_object()
            .map(|m| m.keys().cloned().collect())
            .unwrap_or_default(),
        Err(e) => return format!("error: cannot parse {}: {}", data_path, e),
    };

    // 3. 起動メッセージ
    let mut endpoints = String::new();
    for col in &collections {
        endpoints.push_str(&format!(
            "    GET  http://localhost:{}/{}\n    POST http://localhost:{}/{}\n",
            port, col, port, col
        ));
    }
    println!(
        "Starting SAP mock server...\n  Data: {}\n  Port: {}\n\n  Endpoints:\n{}\nSAP mock server running. Press Ctrl+C to stop.",
        data_path, port, endpoints.trim_end()
    );

    // 4. json-server 起動（npx 優先 → json-server 直接にフォールバック）
    let child_result = std::process::Command::new("npx")
        .args(["json-server", "--port", &port.to_string(), "--watch", data_path])
        .spawn()
        .or_else(|_| {
            std::process::Command::new("json-server")
                .args(["--port", &port.to_string(), "--watch", data_path])
                .spawn()
        });

    let mut child = match child_result {
        Ok(c) => c,
        Err(_) => {
            return "error: json-server is not installed.\nInstall it with: npm install -g json-server"
                .to_string();
        }
    };

    // 5. 子プロセス終了まで待機
    let _ = child.wait();
    String::new()
}
```

---

### Step 3: `fav/src/driver.rs` — `mod v101600_tests` 追加

`cmd_sap_mock` 関数の直後に追加する。

```rust
#[cfg(test)]
mod v101600_tests {
    #[test]
    fn cmd_sap_mock_exists_in_driver() {
        assert!(include_str!("driver.rs").contains("pub fn cmd_sap_mock"));
    }

    #[test]
    fn main_rs_has_sap_mock_subcommand() {
        assert!(include_str!("main.rs").contains("\"sap-mock\""));
    }
}
```

---

### Step 4: `CHANGELOG.md` — v101.6.0 エントリ追加

最上部に追加。

---

### Step 5: `fav/src/main.rs` — `cmd_sap_mock` use 追加 + サブコマンド追加

use 宣言に `cmd_sap_mock` を追加し、`Some("sap")` ブロックの近傍に `Some("sap-mock")` を追加する。

```rust
Some("sap-mock") => {
    let port = args.iter()
        .position(|a| a == "--port")
        .and_then(|i| args.get(i + 1))
        .and_then(|s| s.parse::<u16>().ok())
        .unwrap_or(4004);
    let data_path = "infra/e2e-demo/sap-odata/mock/db.json";
    let result = driver::cmd_sap_mock(port, data_path);
    if !result.is_empty() {
        eprintln!("{}", result);
        process::exit(1);
    }
}
```

---

### Step 6: `versions/current.md` — バージョン更新

---

### Step 7: ビルド & テスト

`cargo build` → `cargo test -j 8 -- --test-threads=1`（4,315 tests 目標）

---

### Step 8: 最終 CI チェック

`cargo clippy --locked -- -D warnings` / `fav fmt --check self/compiler.fav` / `self/checker.fav`
