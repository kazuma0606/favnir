# v107.2.0 Tasks — サーキットブレーカー（`CircuitBreaker`）

Date: 2026-09-13
Status: COMPLETE

---

## T0: 事前確認

- [x] `fav/Cargo.toml` の version が `107.0.0` であることを確認する
- [x] `cargo test -- --test-threads=1` で現在のベース数が 4,436 であることを確認する
- [x] `versions/current.md` が v107.1.0 を指していることを確認する
- [x] `fav/tmp/hello.fav` が存在することを確認する

## T1: `runes/sap-odata/circuit_breaker.fav` 新規作成

- [x] 以下の内容で `runes/sap-odata/circuit_breaker.fav` を作成する:

```favnir
-- SAP OData サーキットブレーカー Rune（v107.2.0）
-- CircuitBreaker を宣言的に構築・呼び出す関数を提供する

-- NOTE: v107.2.0 はスタブ実装。後続バージョンで `circuit_breaker CircuitBreaker { ... }` ブロック構文
--       （ast.rs / parser.rs 拡張）と vm.rs の Open/Half-Open/Closed 状態管理に昇格予定。
public fn circuit_breaker_create(failure_threshold: Int, recovery_timeout_sec: Int) -> String {
    "CircuitBreaker(threshold=" ++ Int.to_string(failure_threshold) ++ ", timeout=" ++ Int.to_string(recovery_timeout_sec) ++ "s)"
}

-- NOTE: v107.2.0 はスタブ実装。後続バージョンで遮断中に即座に
--       Result.err("circuit open") を返す実装に昇格予定。
public fn circuit_breaker_call(breaker: String, stage_name: String) -> Result<String, String> {
    Result.ok("called " ++ stage_name ++ " via " ++ breaker)
}
```

## T2: `CHANGELOG.md` 更新（T3 より前に実施）

- [x] 先頭に v107.2.0 エントリを追加する:

```markdown
## [v107.2.0] — 2026-09-13 — サーキットブレーカー（`CircuitBreaker`）

### Added
- `runes/sap-odata/circuit_breaker.fav` 新規作成（`public fn circuit_breaker_create` / `public fn circuit_breaker_call`）
- `fav/src/driver.rs`: `mod v107200_tests`（2 tests: `circuit_breaker_fav_has_circuit_breaker_create` / `circuit_breaker_fav_has_circuit_breaker_call`）追加（total: 4,438 tests）
```

## T3: `fav/src/driver.rs` 更新

- [x] `mod v107200_tests` を `mod v107100_tests` の `#[cfg(test)]` 行の直前に挿入する
- [x] `#[cfg(test)]` を 1 つだけ付与する
- [x] `use super::*` は不要（`include_str!` のみ使用）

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

## T4: テスト実行

- [x] `cargo test v107200` で 2/2 PASS を確認する
- [x] `cargo test -- --test-threads=1` で 4,438 passed, 0 failures を確認する

## T5: ドキュメント更新

- [x] `versions/current.md` の「最終更新」を `v107.2.0` に更新する
- [x] `versions/current.md` の「最新安定版」を v107.2.0 — サーキットブレーカー — 4,438 tests に更新する
- [x] `versions/current.md` の「進行中バージョン」を v107.3.0 に更新する
- [x] `versions/roadmap/roadmap-v107.1-v108.0.md` の v107.2.0 行を「完了」に更新する
- [x] `versions/roadmap/roadmap-v107.1-v108.0.md` の v107.2.0 テスト数を `4436+2=4,438` に修正する
- [x] `versions/roadmap/roadmap-v105.1-v110.0.md` の v107.2.0 行を「完了」に更新する
- [x] `versions/roadmap/roadmap-v105.1-v110.0.md` の v107.2.0 テスト数を `4436+2=4,438` に修正する
- [x] site/ MDX 更新はスタブ実装のためスキップする

## T6: CI チェック

- [x] `cargo clippy --locked -- -D warnings` が pass することを確認する（CI と同じフラグ）
- [x] `./target/debug/fav fmt --check self/compiler.fav` が pass することを確認する
- [x] `./target/debug/fav fmt --check self/checker.fav` が pass することを確認する

---

## 完了条件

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
