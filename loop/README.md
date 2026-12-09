# DELE loop

FAVNIR を改善対象にした自律ループ基盤（DELE: Durable Evolutionary Loop Engineering）のコード。
設計と経緯は [docs/dele/](../docs/dele/README.md) を参照。

## 前提

- [uv](https://docs.astral.sh/uv/) 0.10.4 以上
- Python 3.14（`.python-version`）。uv は Python 本体を自動で取得しない設定（`python-downloads = "never"`）なので、先に入れておく

## 使い方

`loop/` で実行する。

```bash
uv sync                     # .venv/ を作り、uv.lock どおりに依存を入れる
uv run dele --help
uv run dele config show     # 有効な設定と、それぞれの値の出どころ
```

リポジトリのルートから実行するときは `--directory` を付ける。

```bash
uv run --directory loop dele config show
```

## 状態の置き場

ループの実行時の状態（後のバージョンで置く SQLite、作業ツリー、成果物の一時置き場）はリポジトリの外に置く。上から順に強い。

| 指定方法 | 例 |
|---|---|
| `--state-dir PATH` | `uv run dele --state-dir D:/dele-state config show` |
| 環境変数 `DELE_STATE_DIR` | |
| `--config PATH` の TOML | `[paths]` の `state_dir = "D:/dele-state"` |
| 既定値 | Windows は `%LOCALAPPDATA%\dele`、その他は `$XDG_STATE_HOME/dele` か `~/.local/state/dele` |

指定されたものは、上書きされるものも含めてすべて検証する。次はエラーになる。

- 状態の置き場とリポジトリが重なる（どちらかがもう一方の中にある）
- 環境変数の形（`%LOCALAPPDATA%`、`$HOME`）。展開はしないので、展開した値を書く
- Windows の UNC（`\\server\share`）やデバイスの形（`\\?\Volume{...}`）、ドライブ相対（`C:foo`）、ルート相対（`\foo`）
- 末尾が空白か「.」の名前、制御文字

設定ファイルは BOM なしの UTF-8 で保存する（上限 1 MiB）。

## 開発

```bash
uv run basedpyright                                # 型チェック（strict。警告も失敗）
uv run pytest                                      # テスト
uv run python -X warn_default_encoding -m pytest   # エンコーディングの省略も検出する
```

本体は標準ライブラリだけで書く（実行時の依存は 0 件）。ファイルや子プロセスの入出力では `encoding="utf-8"` を必ず指定する。

## Windows の注意

`dele` は UTF-8 で出力する。PowerShell は外部コマンドの出力を `[Console]::OutputEncoding`（日本語版では cp932）で読むので、
パイプやリダイレクトで受けると文字化けする。受ける前に次を実行する。

```powershell
[Console]::OutputEncoding = [Text.Encoding]::UTF8
```
