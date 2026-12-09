# v107.5.0 Spec — SAP レート制限（`RateLimiter` — トークンバケット方式）

Date: 2026-09-13
Status: 計画中

---

## Background

v107.4.0 で接続プーリングスタブ Rune を実装した。
v107.5.0 ではトークンバケット方式の `RateLimiter` を Rune レベルで提供する。
SAP の API レート制限（1分あたりのリクエスト数制限）に合わせた流量制御を行い、
制限超過時は自動的に待機して許可後に実行を再開する。

> **注**: v107.5.0 はスタブ実装。`rate_limiter.create` / `rate_limiter.call` の
> トークンバケットアルゴリズム（vm.rs）および `requests_per_minute` 引数での実際の待機制御は
> 後続バージョンで本実装予定。
> 本バージョンでは `runes/sap-odata/rate_limiter.fav` に 2 つの public stub 関数を実装する。

**テスト数**: 4,442（v107.4.0 実績）+ 2 = **4,444**

---

## Goals

1. `runes/sap-odata/rate_limiter.fav` を新規作成する
   - `public fn rate_limiter_create(requests_per_minute: Int) -> String`
   - `public fn rate_limiter_call(limiter: String, stage_name: String) -> String`
2. `fav/src/driver.rs` に `mod v107500_tests`（2 tests）を追加する
3. `CHANGELOG.md` に v107.5.0 エントリを追加する
4. 両ロードマップの v107.5.0 行を「完了」に更新する

---

## Syntax / API（スタブ実装）

```favnir
-- runes/sap-odata/rate_limiter.fav

-- NOTE: v107.5.0 はスタブ実装。後続バージョンでトークンバケットアルゴリズム（vm.rs）と
--       `requests_per_minute` による実際の待機制御に昇格予定。
public fn rate_limiter_create(requests_per_minute: Int) -> String {
    "RateLimiter(rpm=" ++ Int.to_string(requests_per_minute) ++ ")"
}

-- NOTE: v107.5.0 はスタブ実装。後続バージョンで実際のレート制限適用・待機処理に昇格予定。
public fn rate_limiter_call(limiter: String, stage_name: String) -> String {
    "called " ++ stage_name ++ " via " ++ limiter
}
```

ロードマップの最終形（後続バージョンで実装予定）:

```favnir
import rune "sap-odata/rate_limiter"

stage FetchRateLimited {
  bind limiter <- rate_limiter.create(requests_per_minute: 100)
  bind result  <- rate_limiter.call(limiter, fn {
    ctx.sap.get("/A_BusinessPartner?$top=10")
  })
  Result.ok(result)
}
```

---

## Tests（mod v107500_tests）

```rust
#[cfg(test)]
mod v107500_tests {
    #[test]
    fn rate_limiter_fav_has_rate_limiter_create() {
        let src = include_str!("../../runes/sap-odata/rate_limiter.fav");
        assert!(src.contains("rate_limiter_create"), "rate_limiter.fav must contain rate_limiter_create");
    }

    #[test]
    fn rate_limiter_fav_has_rate_limiter_call() {
        let src = include_str!("../../runes/sap-odata/rate_limiter.fav");
        assert!(src.contains("rate_limiter_call"), "rate_limiter.fav must contain rate_limiter_call");
    }
}
```

---

## Error Codes

なし

---

## Success Criteria

- `runes/sap-odata/rate_limiter.fav` に `rate_limiter_create` / `rate_limiter_call` が存在する
- `CHANGELOG.md` に `[v107.5.0]` エントリが存在する
- `cargo test v107500` が 2/2 PASS
- `cargo test -- --test-threads=1` で 4,444 passed, 0 failures
- `versions/current.md` が v107.5.0 を指していること
- `versions/roadmap/roadmap-v107.1-v108.0.md` の v107.5.0 行が「完了」であること
- `versions/roadmap/roadmap-v105.1-v110.0.md` の v107.5.0 行が「完了」であること
- `cargo clippy --locked -- -D warnings` が pass する
- `./target/debug/fav fmt --check self/compiler.fav` が pass する
- `./target/debug/fav fmt --check self/checker.fav` が pass する

---

## Files to Modify

| ファイル | 変更内容 |
|---|---|
| `runes/sap-odata/rate_limiter.fav` | 新規作成（`rate_limiter_create` / `rate_limiter_call`） |
| `fav/src/driver.rs` | `mod v107500_tests` 追加（2 tests） |
| `CHANGELOG.md` | v107.5.0 エントリ追加 |
| `versions/current.md` | 最終更新・最新安定版・進行中バージョンを v107.5.0 に更新 |
| `versions/roadmap/roadmap-v107.1-v108.0.md` | v107.5.0 行を「完了」に更新 |
| `versions/roadmap/roadmap-v105.1-v110.0.md` | v107.5.0 行を「完了」に更新 |

> **注**: `fav/src/ast.rs` / `fav/src/frontend/parser.rs` はスタブ実装のため変更しない。
> トークンバケットアルゴリズムの vm.rs 実装は後続バージョンで本実装予定。
