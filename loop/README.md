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

## 制御ループ（`dele run`・`dele resume`）

[ADR-006](../docs/dele/adr/006-single-task-control.md) の一試行を実行する。現在の題材は favnir v110.1.0 の依存の削除。実行するのは偽の Worker と本物の評価器。
`loop/` から、未コミットの変更がないチェックアウトで使う。`git show-ref --exists` に対応した Git と、下の評価器のツールが必要。
Linux では `fav/.cargo/config.toml` の Windows 用の指定を `export CXXFLAGS=` で無効にしておく。
基準のテストには `io_uring` を利用できるカーネルと実行権限が必要。起動時に `EPERM` となる環境では G3 が不合格になる。
ホーム配下の Favnir と wasm-pack のキャッシュに書き込めることも確かめる。オフラインでは、`crates/favnir-wasm/Cargo.lock` と同じ版の `wasm-bindgen` CLI を PATH に用意する。

```bash
uv sync --locked
uv run --locked dele --state-dir ../../dele-state state init
uv run --locked dele --state-dir ../../dele-state run --scenario correct --json
uv run --locked dele --state-dir ../../dele-state state verify
```

- `run` は基準 `9f319ac` と実行時の DELE の完全なコミット ID を固定する。対象のロードマップは基準から読む。
  シナリオの既定値は `correct`。ほかの選択肢は `run --help` にある。事前検査の却下後は評価しない。
- `run --eval-timeout SECONDS` で `eval --timeout` と同じ上限を指定できる。ビルドやテストなど、評価コマンドごとに既定 3,600 秒。
  0 より大きい有限値を受け付け、評価前に試行に記録する。Worker の時間制限は変えない。`resume` は再評価しないため指定できない。
- 評価ごとに空の target と一時領域を使い、再ビルドは 3 回測る。別途のクリーンビルド計測は行わない。
  同じリポジトリのループ同士は評価を直列にする。単独の `dele eval` やほかの `cargo test` を重ねない。
  実行前に十分な空きを確保する。評価の出力と target は `e/<step_id>/` に残る。容量の自動管理は今後の課題。
- **G4 は未検証**。監視 5 件の再発は報告で強調する。免除はなく、同じ試行で評価し直さない。新たな不安定性は基準でも確認する。
- `--json` は `run_id`、`state`、`attempt_id`、`outcome`、`reason`、`report`、`commit`、`ref` を返す。
  `report` は Markdown 本文を格納した成果物のパス。拡張子はない。リンクは同じストアの成果物を指す。出力やログの公開前にパスや個人情報を確認する。
- 合格した候補は `refs/dele/candidates/<run_id>` のみに保存する。`git show <ref>` で確認できる。
  評価済みの変更に加わるのは制御側がチェックした v110.1.0 の `tasks.md` だけ。作業中のブランチとロードマップは変更しない。
- 終了コードは合格が 0、不合格が 1、設定や前提の誤りが 2、環境の故障・中断した試行などが 3、Ctrl+C と試験用の `crash` が 130。

正解パッチの試行については、`uv run --locked python ../docs/dele/measurements/scripts/verify_single_task.py --state-dir ../../dele-state <run_id>` で、実行時と同じチェックアウトから根拠を検証できる。ビルドは繰り返さない。
既定では合格と採用を要求する。[実評価の記録](../docs/dele/measurements/2026-12-21-single-task.md)のように、不合格と保存されなかったことを調べる場合は、失敗したゲートごとに `--expect-failure G3` などを付ける。

### 途中で止まった場合

`dele --state-dir ../../dele-state state show` で実行 ID と開いた step を確認する。
**以前の実行の子孫プロセスが残っていないことを確認した後**、同じ版・同じ評価器のコミット・同じ置き場を使う。

```bash
uv run --locked dele --state-dir ../../dele-state resume <run_id> --json
uv run --locked dele --state-dir ../../dele-state state verify
```

再開は保存の成否を照合し、掃除と報告、状態の確定を続ける。再度の Worker 呼び出し、評価、コミットは行わない。閉じた実行には前回の結果を返す。
参照先が意図と異なる、作業ツリーの所有を確認できないといった場合は停止する。DB や参照を上書きせず、[照合の手順](../docs/dele/adr/006-single-task-control.md) に従って現物を確認する。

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
  result.json は一時ファイルを同期してから置き換えるので、完全なものがあるか、無いかのどちらか。書き終えた後に要約を表示できなくても、終了コードは判定どおり
- `--target-dir` を使い回しても、G1 はビルドの前に前の評価の `fav.exe` を消す。G1 が合格したのに `fav.exe` が無ければ（`[[bin]]` の名前を変えた候補など）、G5・G6 は `fail`
- 指標を測れないとき（評価器の例外を含む）は、その指標が `null` になり、理由が `metrics.errors` に入る。判定には影響しない
- 基準（既知の失敗、許すエラーの件数、G8 の既知の変更、基準の一覧）は [src/dele/evaluator/baseline.toml](src/dele/evaluator/baseline.toml)。
  基準の一覧は 3 つ（テスト名 `test_names`、無視されたテスト名 `ignored_test_names`、`.fav` のテスト名 `fav_test_names`。どれも評価器のチェックアウトのルートからの相対パス）。
  既知の失敗は `[known_failures.G4]` に `reason` と `review_at`（見直す dele の版）を書く。評価器の版が `review_at` に達すると、基準を読む時点で誤り（終了コード 2）になるので、人が見直す
- G3 は、テストを実行する前に `--list` と `--list --ignored` の一覧で確かめる（基準のテストの欠け、新しく無視されたテスト、実行の対象になる `bootstrap_*` の増加）。
  当たればテストを実行しない（`bootstrap_*` はメモリを使い果たし得るので `error`。事前検査の R4 をすり抜けた変更の守り）。G6 は `.fav` のテスト名をファイルごとに基準と比べる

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
「通過 / 却下」を決める。通過のうち、マージの時に人が見るべき変更には印（`note`）を付けて記録する（印は判定に影響しない）。候補のコードは実行しない。
詳細は [v0.3.0 の spec](../docs/dele/versions/v0.3.0/spec.md) と、規則を自動の通過と却下に分けた [v0.3.1 の spec](../docs/dele/versions/v0.3.1/spec.md)。

```bash
# 候補は dele eval と同じく、このリポジトリの linked worktree。--base は候補を作ったコミット
uv run --locked --project loop dele precheck --candidate "$W\wt" --base <コミット>
uv run --locked --project loop dele precheck --candidate "$W\wt" --base <コミット> --json
```

- 比べるのは作業ツリーのファイルそのもの（git の index、`git status`、`.gitignore` は使わない）。大きさが同じファイルは blob の ID を計算して比べる
- 却下（P1〜P7、T1、T2）: 評価器（`loop/`）・`docs/dele/`・構想書・`.github/`・AI とエディタの設定・`INVARIANTS.md`・`rust-toolchain` の変更、通常のファイルでないもの、ルート以外の `.git`、Windows で予約された名前、
  Rust のテストの削除、テストの合否を変える属性（`ignore`、`cfg`、`should_panic`）の追加
- 却下（R1〜R8）: cargo の設定ファイルの `build.jobs` だけでない変更・範囲の外の `build.jobs`（R1）、基準のどの `Cargo.lock` にも crates.io のパッケージとして無い名前の依存を
  crates.io から使い始める（R2）、リポジトリの外のコードや取得元（`git`・`registry`・`[patch]`・`[replace]`・外を指すパス。R3）、実行の対象になる `bootstrap_*` の増加（R4）、
  `.gitattributes`・`.gitmodules`（R5）、候補の側で読み取れないもの（64 ビットの外の整数、深すぎる入れ子、合計 64 MiB を超える `Cargo.toml` と `Cargo.lock` を含む）と cargo の書く形でない `Cargo.lock`（R6）、テストや G2 を無力にし得る、または使う `Cargo.lock` を変え得る Cargo の変更（`Cargo.toml` の追加・削除、`[workspace]` の表の追加・削除、`package.workspace`、`.rs` でないターゲットの `path`、`[lints]`、ターゲットの `test`・`harness`・`required-features`・`edition`、
  `auto*`、`default-members`、`package`・`workspace.package` の `rust-version`・`edition`、`[profile]` の `debug-assertions`・`overflow-checks`。R7）、検査のツールの設定ファイル（`clippy.toml`・`.clippy.toml`・`fav.toml`・`.favfmt`。R8）
- 通過（印。N1〜N5）: `build.jobs` だけの変更で範囲の中（N1。上限は論理 CPU の数と基準の値の大きい方）、`[features]`・`optional`（N2）、
  依存の互換の区分・基準の `Cargo.lock` にある crates.io の依存を使い始める・リポジトリの中の取得元・候補の `Cargo.lock` の新しいパッケージ名・`Cargo.lock` の削除（N3）、
  ビルドスクリプト（N4）、Cargo のターゲットの表（`doctest` を含む）・`[workspace]` のメンバー（N5）
- 終了コード: 0 = `pass`（通過。印があっても）、1 = `reject`（却下）、2 = 使い方・設定・引数の誤り、
  3 = 判定できない（git の失敗、作業ツリーを読めない、基準の木の条件、基準の `Cargo.toml`・`Cargo.lock`・cargo の設定ファイルを読めない、想定外の例外）、130 = 中断。
  v0.3.0 の 4（人の判断ゲートへ）は v0.3.1 で無くした
- 結果の JSON はスキーマ `dele.precheck/2`（`findings[].decision` が `reject` か `note`。判定に使った論理 CPU の数 `cpu_count`）
- 結果は標準出力にだけ書く（ファイルは書かない）。パスは候補のルートからの相対パスだけ。`baseline.toml` は読まない
- 通過は合格ではない（完了を判断するのは評価器だけ）。`dele eval` 単独では事前検査を呼ばない。`dele run` が事前検査と評価を続けて実行する
- 所要時間は、変更の無い favnir の worktree で 1 秒前後。作ったばかりの worktree を初めて読むときは 15.9〜24 秒かかった（2026-12-16〜17。しばらく読まなかった worktree の初回も 17.33 秒かかった。2 回目からは 1 秒前後）
- v0.3.0 で広げた規則のうち却下の拡張（P2、P4、P6、P7、T2）は 2026-12-17 に承認。ほかは 2026-12-17 のユーザーの判断（候補ごとに人へ回さない）で v0.3.1 の規則に置き換えた

## 状態の置き場

実行の記録と成果物はリポジトリの外に置く。次の順に設定が優先される。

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

### 状態ストア（`dele state`）

`loop/` から、リポジトリの隣に専用のディレクトリを作る例。初回は親が存在し、置き場が未作成か空であることを確かめる。
`--state-dir` は `state` の前に指定する。

```bash
uv run dele --state-dir ../../dele-state state init
uv run dele --state-dir ../../dele-state state show
uv run dele --state-dir ../../dele-state state show --json
uv run dele --state-dir ../../dele-state state verify
```

- `init` は置き場を作る。中断したら同じ場所でやり直せる。初期化済みなら内容を保つ。ドライブのルート、ホーム・`LOCALAPPDATA`・`XDG_STATE_HOME`・`TEMP`・`TMP` そのものやそれらの祖先、途中にリンクやジャンクションを含むパスは使えない。目印に記録したパスが違うと開けないので、置き場を移動して使い回さない
- `show` はイベントを順に再生し、実行とタスクの状態、試行回数、開いたままの step、印の件数を表示する。`--json` の形式は `dele.state.show/1`。出力に置き場のパスが含まれる
- `verify` は SQLite の整合性、目印、イベントの再生、状態の写し、参照先の大きさと SHA-256 を照合する。参照されない成果物と書きかけは数だけ表示し、削除しない

置き場の形式は `dele.state/1`。書き手は 1 つで、読み取りは書き手と並行して行える。

| 項目 | 用途 |
|---|---|
| `.dele-state` | 形式、置き場の ID、作成日時、パスを記した目印 |
| `lock` | 書き手の排他に使う空ファイル |
| `state.db` | SQLite のイベント列と状態の写し。WAL の補助ファイルを伴うことがある |
| `artifacts/sha256/<先頭 2 文字>/<SHA-256>` | イベントが参照する成果物。1 件 1 GiB まで |
| `artifacts/tmp/` | 書きかけの成果物 |
| `w/<step_id>/` | 試行ごとに作る一時的な linked worktree |
| `e/<step_id>/` | 評価ごとの `out`・`tmp`・`target` |

終了コードは成功が 0、`verify` で見つかった食い違いが 1、引数・設定・置き場の誤りが 2、ロックの競合や読み書きの失敗などが 3、Ctrl+C が 130。
実行やタスクの登録は `dele run` が行う。詳細は [ADR-005](../docs/dele/adr/005-state-store.md) と [v0.4.0 の仕様](../docs/dele/versions/v0.4.0/spec.md) を参照。

### 画面から履歴を読む

```bash
uv run --locked dele --state-dir ../../dele-state state events --json
uv run --locked dele --state-dir ../../dele-state state events --json --after 16
uv run --locked dele --state-dir ../../dele-state state artifact "$sha256"
```

- `events`（`dele.state.events/1`）は指定した `seq` より後に確定したイベントを昇順で返す。初回は全件。次からは画面で処理した末尾を `--after` に渡す。`show` と同じく書き手のロックは取らない
- `artifact` は `artifacts[].sha256` を受け取り、確定した参照・サイズ・SHA-256 を確かめて元のバイト列を標準出力へ書く。Worker の指示は `step.started`、返答とパッチは `step.finished` に付く
- 実行中のゲートは `eval` の出力先の `progress.json` に表示する。候補も変更できるので合否の根拠に使わない

[画面ごとの項目と読み取り手順](../docs/dele/measurements/2026-12-27-observation.md)・[合格と不合格のイベント見本](../docs/dele/measurements/data/2026-12-27-state-events.json)

## Worker と候補の準備（Python）

`dele.worker` の `Worker` を実装すると推論先を差し替えられる。渡すのは `WorkerRequest` と制限時間だけで、応答の本文は UTF-8 の unified diff として扱う。
実装済みの `FakeWorker` は固定パッチと異常時の動作を返す。モデルの起動やネットワークは不要。
文脈に使ったファイルは `WorkerRequest.files` にリポジトリ相対名のタプルで渡す。時間切れで部分応答があれば、受信済みの `WorkerResponse` を `response` として `raise WorkerTimeout(partial=response)` で知らせる。制御側は受信済みの本文を記録し、適用を中止する。

```python
from dele.worker import FakeWorker, Message, WorkerRequest

request = WorkerRequest(
    role="実装", model_id="fake", messages=(Message("user", "未使用の依存を外す"),),
    num_ctx=32768, max_tokens=4096, temperature=0, seed=1,
)
reply = FakeWorker("correct").generate(request, timeout_seconds=10)
```

上の例は応答をメモリ上で確認するだけ。状態ストアに記録して候補を用意する場合は、開始済みで step がまだない試行を使う。

```python
from dele.worker import PreparedCandidate, prepare_candidate

with prepare_candidate(writer, attempt_id, FakeWorker("correct"), request, timeout_seconds=10) as result:
    if isinstance(result, PreparedCandidate):
        print(result.candidate.root, result.tree, result.patch.sha256)
    else:
        print(result.reason)
```

- `writer` は開いている `StateWriter`、`attempt_id` はそのストアの試行の ID。作業ツリーはブロック内だけで使う。基準コミットとパッチから得た tree を記録し、後で評価が書いたファイルを取り込まない。
- 入力、応答、元のパッチを成果物に残す。入力には資格情報を入れない。時間切れ、空の差分、適用できない差分は不合格の理由を返す。環境の故障は例外で知らせる。
- 試行の取得と終了は呼び出し側が行う。中断時や作業ツリーを照合できないときは自動削除しない。`dele resume` は登録と識別情報の両方を照合する。
- [9 シナリオと制限](../docs/dele/versions/v0.5.0/spec.md)・[実物での計測スクリプト](../docs/dele/measurements/scripts/worker_controls.py)。正解パッチの基準は favnir v110.0.1（`9f319ac`）。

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
