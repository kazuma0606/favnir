# Spec: v102.2.0 — `fav serve`

## Background

v102.1.0 で `api` キーワードを言語に追加した。v102.2.0 では `api` 宣言を解析してローカル REST サーバーを起動する
`fav serve` コマンドを実装する。開発者が Favnir で書いた API 宣言をそのまま動作確認できる環境を提供する。
ハンドラ本体（handler 接続形）の実行は将来バージョンに委ねるため、本バージョンでは各ルートがスタブレスポンス
（`{"status":"ok","route":"<method> <path>"}` 形式の JSON）を返す。

## Goals

1. `fav/src/main.rs` に `serve` サブコマンドを追加する（`fav serve <file> [--port <n>]`）
2. `fav/src/driver.rs` に `cmd_serve` 関数を実装する
   - 指定ファイルをパースして `ApiDecl` を収集する
   - 起動メッセージとルート一覧を表示する
   - `tiny_http` でリクエストを受け付け、各ルートにマッチしてスタブ JSON を返す
3. `fav/src/driver.rs` に `mod v102200_tests`（+2 tests）を追加する
4. `CHANGELOG.md`・`versions/current.md`・ロードマップを更新する

## CLI 仕様

```bash
# 基本形
$ fav serve api.fav --port 8080

# ポート省略時はデフォルト 8080
$ fav serve api.fav
```

### 起動メッセージ

```
Starting Favnir API server...
  File: api.fav
  Port: 8080

  Routes:
    GET  http://localhost:8080/partners
    GET  http://localhost:8080/partners/{id}
    POST http://localhost:8080/partners

Server running. Press Ctrl+C to stop.
```

### スタブレスポンス

```bash
$ curl http://localhost:8080/partners
{"status":"ok","route":"GET /partners"}

$ curl -X POST http://localhost:8080/partners
{"status":"ok","route":"POST /partners"}
```

ルートがマッチしない場合は HTTP 404:
```json
{"status":"not_found","path":"/unknown"}
```

## ルートマッチング仕様

- パスパラメータ `{id: String}` 等は任意のセグメントにマッチする（ワイルドカード）
- メソッドは大文字小文字不問で比較する
- クエリパラメータは無視（ルートマッチングに使わない）
- `with` リクエストボディも本バージョンでは無視

## New Tests（v102200_tests, +2）

```rust
mod v102200_tests {
    #[test]
    fn cargo_toml_version_is_102_2_0() {
        let src = include_str!("../Cargo.toml");
        assert!(src.contains("version = \"102.2.0\""));
    }

    #[test]
    fn changelog_has_v102_2_0() {
        let src = include_str!("../../CHANGELOG.md");
        assert!(src.contains("102.2.0"));
    }
}
```

## Success Criteria

- `cargo test -- --test-threads=1` で **4,329 tests, 0 failures**
- `cargo clippy --locked -- -D warnings` pass
- `./target/debug/fav fmt --check self/compiler.fav` pass
- `./target/debug/fav fmt --check self/checker.fav` pass
- `fav serve` コマンドが存在し、起動後にルート一覧を表示する
- `tiny_http` は既に `Cargo.toml` 依存済み（追加不要）

## Error Codes

新規エラーコードなし。`api` ブロックのないファイルを `fav serve` に渡した場合はエラーメッセージで終了:

```
Error: no `api` declaration found in <file>
```

## Files to Modify

| ファイル | 変更内容 |
|---|---|
| `fav/Cargo.toml` | `version = "102.1.0"` → `"102.2.0"` |
| `fav/src/main.rs` | `serve` サブコマンド追加（`--port` オプション含む） |
| `fav/src/driver.rs` | `cmd_serve` 関数実装 + `mod v102200_tests` 追加 |
| `CHANGELOG.md` | v102.2.0 エントリを最上部に追加 |
| `versions/current.md` | 最終更新日 + 最新安定版を更新 |
| `versions/roadmap/roadmap-v102.1-v103.0.md` | v102.2.0 行を「完了 ✅」+ テスト数修正 |
| `versions/roadmap/roadmap-v100.1-v105.0.md` | v102.2.0 行を「完了 ✅」+ テスト数修正 |

## 設計注記

- **`tiny_http` は既に `fav/Cargo.toml` の native-only dependencies に含まれている（追加不要）**。
  ロードマップ（roadmap-v102.1-v103.0.md 109行）の「`tiny_http` 依存追加」は計画段階の記述であり、
  実際には v102.0.0 以前から `tiny_http = "0.12"` が存在するため追加操作は不要。
- **ロードマップのレスポンス例（`{"value":[...],"total":5}`）は将来のハンドラ実行後の想定形式**。
  v102.2.0 はパーサーレベルのスタブ実装であり、実際のデータ取得は行わない。
  スタブレスポンス `{"status":"ok","route":"<METHOD> <PATH>"}` を返すのが本バージョンの仕様。
- `cmd_serve` は `driver.rs` 内に実装（他の `cmd_*` 関数と同じパターン）
- `--port` パースは `main.rs` 内の既存インラインパターン（`args.iter().position(|a| a == "--port")` 系）に準拠する
  （`parse_flag_u16` ヘルパーは存在しない）
- ハンドラ実行（`api Name { GET /path = fn(...) {...} }` のハンドラ接続形）は v102.x 将来バージョンで実装
- サーバーはシングルスレッド・ブロッキングで動作（`tiny_http` のデフォルト）
- `Ctrl+C` でプロセス終了（シグナルハンドラは実装しない）
- `cmd_serve` のルートマッチングロジックはユニットテスト対象外（手動動作確認前提）
