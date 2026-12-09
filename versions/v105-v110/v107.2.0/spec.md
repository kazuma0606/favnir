# v107.2.0 Spec — サーキットブレーカー（`CircuitBreaker`）

Date: 2026-09-13
Status: 計画中

---

## Background

v107.1.0 で `RetryPolicy` スタブ Rune を実装した。
v107.2.0 では SAP API が連続失敗した場合に自動遮断するサーキットブレーカーを Rune レベルで提供する。
Open（遮断）→ Half-Open（試験）→ Closed（正常）の 3 状態遷移を管理し、
遮断中は即座に `Result.err("circuit open")` を返し SAP への無用なリクエストを防ぐ。

> **注**: v107.2.0 はスタブ実装。`circuit_breaker CircuitBreaker { ... }` ブロック構文（`ast.rs` / `parser.rs` 拡張）と
> vm.rs の状態管理は後続バージョンで本実装予定。
> 本バージョンでは `runes/sap-odata/circuit_breaker.fav` に 2 つの public stub 関数を実装する。

**テスト数**: 4,436（v107.1.0 実績）+ 2 = **4,438**

---

## Goals

1. `runes/sap-odata/circuit_breaker.fav` を新規作成する
   - `public fn circuit_breaker_create(failure_threshold: Int, recovery_timeout_sec: Int) -> String`
   - `public fn circuit_breaker_call(breaker: String, stage_name: String) -> Result<String, String>`
2. `fav/src/driver.rs` に `mod v107200_tests`（2 tests）を追加する
3. `CHANGELOG.md` に v107.2.0 エントリを追加する
4. 両ロードマップの v107.2.0 テスト数を `4436+2=4,438` に更新する

---

## Syntax / API（スタブ実装）

```favnir
-- runes/sap-odata/circuit_breaker.fav

-- CircuitBreaker を文字列として構築する（スタブ）
-- NOTE: v107.2.0 はスタブ実装。後続バージョンで `circuit_breaker CircuitBreaker { ... }` ブロック構文
--       （ast.rs / parser.rs 拡張）と vm.rs の Open/Half-Open/Closed 状態管理に昇格予定。
public fn circuit_breaker_create(failure_threshold: Int, recovery_timeout_sec: Int) -> String {
    "CircuitBreaker(threshold=" ++ Int.to_string(failure_threshold) ++ ", timeout=" ++ Int.to_string(recovery_timeout_sec) ++ "s)"
}

-- CircuitBreaker 経由でステージを呼び出す（スタブ）
-- NOTE: v107.2.0 はスタブ実装。後続バージョンで遮断中に即座に
--       Result.err("circuit open") を返す実装に昇格予定。
public fn circuit_breaker_call(breaker: String, stage_name: String) -> Result<String, String> {
    Result.ok("called " ++ stage_name ++ " via " ++ breaker)
}
```

ロードマップの最終形（後続バージョンで実装予定）:

```favnir
stage FetchGuarded {
  circuit_breaker CircuitBreaker {
    failure_threshold:    5
    recovery_timeout_sec: 30
    half_open_max_calls:  2
  }
  bind result <- ctx.sap.get("/A_BusinessPartner?$top=10")
  Result.ok(result)
}
```

---

## Tests（mod v107200_tests）

```rust
#[cfg(test)]
mod v107200_tests {
    #[test]
    fn circuit_breaker_fav_has_circuit_breaker_create() {
        let src = include_str!("../../runes/sap-odata/circuit_breaker.fav");
        assert!(src.contains("circuit_breaker_create"), "circuit_breaker.fav must contain circuit_breaker_create");
    }

    #[test]
    fn circuit_breaker_fav_has_circuit_breaker_call() {
        let src = include_str!("../../runes/sap-odata/circuit_breaker.fav");
        assert!(src.contains("circuit_breaker_call"), "circuit_breaker.fav must contain circuit_breaker_call");
    }
}
```

---

## Error Codes

なし

---

## Success Criteria

- `runes/sap-odata/circuit_breaker.fav` に `circuit_breaker_create` / `circuit_breaker_call` が存在する
- `CHANGELOG.md` に `[v107.2.0]` エントリが存在する
- `cargo test v107200` が 2/2 PASS
- `cargo test -- --test-threads=1` で 4,438 passed, 0 failures
- `versions/current.md` が v107.2.0 を指していること
- `versions/roadmap/roadmap-v107.1-v108.0.md` の v107.2.0 行が「完了」であること
- `versions/roadmap/roadmap-v105.1-v110.0.md` の v107.2.0 行が「完了」であること
- `cargo clippy --locked -- -D warnings` が pass する
- `./target/debug/fav fmt --check self/compiler.fav` が pass する
- `./target/debug/fav fmt --check self/checker.fav` が pass する

---

## Files to Modify

| ファイル | 変更内容 |
|---|---|
| `runes/sap-odata/circuit_breaker.fav` | 新規作成（`circuit_breaker_create` / `circuit_breaker_call`） |
| `fav/src/driver.rs` | `mod v107200_tests` 追加（2 tests） |
| `CHANGELOG.md` | v107.2.0 エントリ追加 |
| `versions/current.md` | 最終更新・最新安定版・進行中バージョンを v107.2.0 に更新 |
| `versions/roadmap/roadmap-v107.1-v108.0.md` | v107.2.0 行を「完了」に更新、テスト数を `4436+2=4,438` に修正 |
| `versions/roadmap/roadmap-v105.1-v110.0.md` | v107.2.0 行を「完了」に更新、テスト数を `4436+2=4,438` に修正 |

> **注**: `fav/src/ast.rs` / `fav/src/frontend/parser.rs` はスタブ実装のため変更しない。
> ロードマップ記載の修正ファイルは後続バージョンでの本実装時に対応する。
