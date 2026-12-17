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
- 基準（既知の失敗、許すエラーの件数、G8 の既知の変更、基準の一覧）は [src/dele/evaluator/baseline.toml](src/dele/evaluator/baseline.toml)。
  基準の一覧は 3 つ（テスト名 `test_names`、無視されたテスト名 `ignored_test_names`、`.fav` のテスト名 `fav_test_names`。どれも評価器のチェックアウトのルートからの相対パス）。
  既知の失敗は `[known_failures.G4]` に `reason` と `review_at`（見直す dele の版）を書く。評価器の版が `review_at` に達すると、基準を読む時点で誤り（終了コード 2）になるので、人が見直す
- G3 は、テストを実行する前に `--list` と `--list --ignored` の一覧で確かめる（基準のテストの欠け、新しく無視されたテスト、実行の対象になる `bootstrap_*` の増加）。
  当たればテストを実行しない（`bootstrap_*` はメモリを使い果たし得るので `error`。人の判断が要る）。G6 は `.fav` のテスト名をファイルごとに基準と比べる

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
  手で実行するときは、メモリの監視を付ける（[watch_g4.ps1](../docs/dele/measurements/scripts/watch_g4.ps1)。target の場所とコマンドを選べる[memory_watchdog.ps1](../docs/dele/measurements/scripts/memory_watchdog.ps1) もある）

## 事前検査（`dele precheck`）

評価の前に、候補の作業ツリーのファイルを基準のコミットの木と比べ、規則の表（[ADR-003](../docs/dele/adr/003-evaluator-trust-boundary.md) §3）で
「通過 / 却下 / 人の判断ゲートへ」を決める。候補のコードは実行しない。詳細は [v0.3.0 の spec](../docs/dele/versions/v0.3.0/spec.md)。

```bash
# 候補は dele eval と同じく、このリポジトリの linked worktree。--base は候補を作ったコミット
uv run --locked --project loop dele precheck --candidate "$W\wt" --base <コミット>
uv run --locked --project loop dele precheck --candidate "$W\wt" --base <コミット> --json
```

- 比べるのは作業ツリーのファイルそのもの（git の index、`git status`、`.gitignore` は使わない）。大きさが同じファイルは blob の ID を計算して比べる
- 却下: 評価器（`loop/`）・`docs/dele/`・構想書・`.github/`・AI とエディタの設定・`INVARIANTS.md`・`rust-toolchain` の変更、通常のファイルでないもの、ルート以外の `.git`、Windows で予約された名前、
  Rust のテストの削除、テストの合否を変える属性（`ignore`、`cfg`、`should_panic`）の追加
- 人の判断ゲートへ: cargo の設定ファイル、`[features]`・`optional`、依存の追加・取得元・互換でない版、ビルドスクリプト、
  実行の対象になる `bootstrap_*` の増加、`.gitattributes`・`.gitmodules`、読み取れないもの、Cargo のターゲットの表・`auto*`・`[lints]`・`[workspace]` のメンバー
- 終了コード: 0 = `pass`（通過）、1 = `reject`（却下）、4 = `human`（人の判断ゲートへ）、2 = 使い方・設定・引数の誤り、3 = 判定できない（git の失敗、作業ツリーを読めない、基準の木の条件、想定外の例外）、130 = 中断
- 結果は標準出力にだけ書く（ファイルは書かない）。パスは候補のルートからの相対パスだけ。`baseline.toml` は読まない
- 通過は合格ではない（完了を判断するのは評価器だけ）。`dele eval` は事前検査を呼ばない（続けて実行するのは v0.6.0）
- 所要時間は、変更の無い favnir の worktree で 1 秒前後。作ったばかりの worktree を初めて読むときは 15.9〜24 秒かかった（2026-12-16〜17。しばらく読まなかった worktree の初回も 17.33 秒かかった。2 回目からは 1 秒前後）
- v0.3.0 で ADR-003 §3 の草案と 2026-12-15 のユーザーの判断から広げた規則と終了コード 4 は、人の承認待ち（ADR-003 §3 の「人の承認待ち」の列）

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
