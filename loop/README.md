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

## 評価器（`dele eval`）

候補の作業ツリーを、必須ゲート G1〜G8（[ADR-003](../docs/dele/adr/003-evaluator-trust-boundary.md)）で評価する。
詳細は [v0.2.0 の spec](../docs/dele/versions/v0.2.0/spec.md) と、直したところは [v0.2.1 の spec](../docs/dele/versions/v0.2.1/spec.md)。

```bash
# Git Bash から（favnir のテストが起動する openssl が PATH にある）
W="$(cygpath -w "$LOCALAPPDATA/dele-work")"
# 候補は、このリポジトリの linked worktree に限る（評価器のチェックアウトそのものは評価できない）
# core.autocrlf=false で作る（CRLF で取り出すと G6 の fav fmt --check が落ちる）
git -c core.autocrlf=false worktree add --detach "$W\wt" <コミット>
# カレントはリポジトリのルートなど、候補・--target-dir・--out の外にする
uv run --locked --project loop dele eval --candidate "$W\wt" --target-dir "$W\target" --out "$W\out-1"
```

- 結果は `<out>/result.json`、各ステップのログは `<out>/logs/`。`--out` は存在しないか空のディレクトリにする
- `--target-dir` はビルド生成物の置き場（候補の外。使い回すと 2 回目から速い）。候補の中に `target/` は作らない
- cargo の端末の設定（`CARGO_TERM_COLOR`、`CARGO_TERM_QUIET`、`CARGO_TERM_VERBOSE`、`CARGO_TERM_PROGRESS_WHEN`）は評価器が固定する（G3 が cargo の出力を読むため。利用者の環境や候補の `.cargo/config.toml` の `[term]` は効かない）
- `--gate G3` のように選べる（繰り返し可）。G5・G6 を選ぶと G1 も評価する
- 指標の計測: `--clean-builds N`（使い捨ての target で N 回）、`--rebuilds N`（`fav/src/lint.rs` を触って N 回）
- 終了コード: 0 = `pass`、1 = `fail`、2 = 引数・設定の誤り、3 = `error`（評価器が判断できない。評価器の想定外の例外もこれで、そのときは result.json を書かない）、130 = 中断。
  result.json は一時ファイルから置き換えるので、完全なものがあるか、無いかのどちらか。書き終えた後に要約を表示できなくても、終了コードは判定どおり
- `--target-dir` を使い回しても、G1 はビルドの前に前の評価の `fav.exe` を消す。G1 が合格したのに `fav.exe` が無ければ（`[[bin]]` の名前を変えた候補など）、G5・G6 は `fail`
- 指標を測れないとき（評価器の例外を含む）は、その指標が `null` になり、理由が `metrics.errors` に入る。判定には影響しない
- 基準（既知の失敗、許すエラーの件数、G8 の既知の変更、基準のテスト名の一覧）は [src/dele/evaluator/baseline.toml](src/dele/evaluator/baseline.toml)

注意:

- **起動はコンソールスクリプト `dele` から**（`uv run --project loop dele ...` か `loop/.venv` の `dele`）。
  `python -m dele` はカレントディレクトリから `dele` を読み込むので、カレントが候補の中だと候補のコードが評価器として動く。
  同じ理由で `PYTHONPATH` を設定しない
- 候補のコード（`build.rs`、テスト）は、評価中にあなたと同じ権限で動く。信用できない候補は評価しない（OS の分離は未実装）
- 評価の環境が違うと、候補の問題でなくても `fail` になる。PowerShell の `PATH` に Git の `mingw64\bin` が無いと `openssl` が見つからず G3 のテストが落ち、
  worktree が CRLF だと G6 の `fav fmt --check` が落ちる（2026-12-10 の完了確認の 1 回目）。
  favnir のテストが並列実行で競合してときどき落ちる問題は、favnir v110.0.1 で直した（基準コミット）。
  ただし固定の名前の一時ファイルを使うテストが残るので、評価の間は同じマシンで別の `cargo test` を走らせない
- 子プロセスには、資格情報らしい環境変数（`AWS_*`、`*_TOKEN`、`*_KEY` など）、`GIT_*`、`DATABASE_URL` などを渡さない
- **G4（ブートストラップ）は既知の失敗として実行しない**。基準の時点で Stage 2 がメモリを使い果たす（2026-12-10 の確認では 1 件で 40 GB を超えた）。
  手で実行するときは、メモリの監視を付ける（[watch_g4.ps1](../docs/dele/measurements/scripts/watch_g4.ps1)）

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
