# v106.4.0 Spec — `fold` / `scan` / `window` パイプライン演算子

Date: 2026-09-13
Status: 計画中

---

## Background

v106.3.0 で SAP エンティティバリデーター（`validator.fav`）を追加した。
v106.4.0 では Language Power 2.0 スプリントの第 4 弾として、SAP データ集計に必要なパイプライン演算子（`fold`/`scan`/`window`）を提供する `pipeline.fav` Rune を追加する。

将来的には `vm.rs` に `List.fold` / `List.scan` / `List.window` の opcode を実装するが、
v106.4.0 は Rune 関数レベルのスタブ実装とし、後続バージョンで VM レベルに昇格させる。

---

## Goals

1. `runes/sap-odata/pipeline.fav` を新規作成する
2. `public fn pipeline_fold` — アイテム・初期値を受け取り累積集計を行うスタブ
3. `public fn pipeline_window` — アイテム・ウィンドウサイズを受け取り時系列集計を行うスタブ
4. `fav/src/driver.rs` に `mod v106400_tests`（2 tests）を追加する

---

## API 例

```favnir
-- pipeline.fav（v106.4.0 スタブ実装）

-- NOTE: v106.4.0 はスタブ実装。後続バージョンで vm.rs に List.fold opcode を追加する実装に昇格予定。
public fn pipeline_fold(items: String, initial: String) -> String {
    "fold(" ++ items ++ ", init=" ++ initial ++ ")"
}

-- NOTE: v106.4.0 はスタブ実装。後続バージョンで vm.rs に List.window opcode を追加する実装に昇格予定。
public fn pipeline_window(items: String, size: Int) -> String {
    "window(" ++ items ++ ", size=" ++ Int.to_string(size) ++ ")"
}
```

将来の VM レベル実装（後続バージョン実装予定）:

```favnir
-- fold: 累積集計（総売上額）
stage SumRevenue {
  bind orders <- input
  bind total  <- List.fold(orders, 0.0, fn acc o { acc + o.NetAmount })
  Result.ok(total)
}

-- window: 時系列ウィンドウ集計（7日移動平均）
stage MovingAverage {
  bind orders <- input
  bind avgs   <- List.window(orders, size: 7, fn w { List.avg(w) })
  Result.ok(avgs)
}
```

---

## Error Codes

なし（v106.4.0 はスタブ実装のためエラーコード不要）

---

## Success Criteria

- `runes/sap-odata/pipeline.fav` に `public fn pipeline_fold` が存在する
- `runes/sap-odata/pipeline.fav` に `public fn pipeline_window` が存在する
- `cargo test v106400` が 2/2 PASS
- `cargo test -- --test-threads=1` で 4,422 passed, 0 failures
- `CHANGELOG.md` に v106.4.0 エントリが存在する
- `cargo clippy --locked -- -D warnings` が pass する
- `./target/debug/fav fmt --check self/compiler.fav` が pass する
- `./target/debug/fav fmt --check self/checker.fav` が pass する

---

## Files to Modify

| ファイル | 変更内容 |
|---|---|
| `runes/sap-odata/pipeline.fav` | 新規作成（`pipeline_fold` / `pipeline_window`） |
| `fav/src/driver.rs` | `mod v106400_tests` 追加（2 tests） |
| `CHANGELOG.md` | v106.4.0 エントリ追加 |

> **注**: `fav/src/backend/vm.rs` への `List.fold` / `List.scan` / `List.window` opcode 実装は後続バージョンに先送り。v106.4.0 は Rune スタブとして先行提供する。
