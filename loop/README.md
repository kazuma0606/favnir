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

[ADR-006](../docs/dele/adr/006-single-task-control.md) と [ADR-007](../docs/dele/adr/007-run-limits.md) に従い、1 実行で favnir v110.1.0 の依存の削除を 1 タスク扱う。
未コミットの変更がないチェックアウトの `loop/` から起動する。既定の `--worker fake` では偽の Worker を使い、事前検査を通過した候補を実際にビルド・評価する。偽の Worker と単独の `dele eval` は信頼できる入力だけに用いる。
Git は `show-ref --exists` に対応した版が必要。動作条件は[評価器の注意点](#評価の前に確認すること)を参照。

```bash
uv sync --locked
uv run --locked dele --state-dir ../../dele-state state init
uv run --locked dele --state-dir ../../dele-state run --scenario correct --json
uv run --locked dele --state-dir ../../dele-state state verify
```

- 基準 `9f319ac` と実行時の DELE の完全なコミット ID を固定する。ロードマップは基準から読む。割り込まれても照合を終えるまで同じチェックアウトを保つ。
- `--scenario` は試行順に最大 3 回指定できる。既定値は `correct`。指定が尽きると最後の応答を使う。たとえば `--scenario bad_patch --scenario correct` は最初に壊れたパッチを返し、次に正解のパッチを返す。選択肢は `run --help` にある。
- 評価ごとに専用の空の target を使い、再ビルドは 3 回測る。クリーンビルドの追加計測は行わない。同じリポジトリのループ同士は評価を直列にする。単独の `dele eval` や別の `cargo test` を重ねない。
- 合格した候補だけを `refs/dele/candidates/<run_id>` に保存する。`git show <ref>` で確認できる。評価済みの変更に加わるのは制御側がチェックした v110.1.0 の `tasks.md` だけ。作業中のブランチとロードマップは変更しない。

### 実験用の Ollama（Linux）

v0.9.0 は実モデルでの検証待ち。[検証記録](../docs/dele/measurements/2026-12-29-ollama-validation.md)に試行前停止と代替試験の結果をまとめた。

[ADR-008](../docs/dele/adr/008-isolated-ollama-worker.md) の対象は v110.1.0 の 1 タスク。`run --worker ollama` を明示する。`--scenario` は併用できない。`--worker-timeout` は 1 回の Worker に与える秒数で、正の有限値を指定する。既定は Ollama が 600 秒、偽の Worker が 1 秒。`resume` でこれらの設定は変更できない。

1. Linux の同一環境で、既存の専用 Ollama（`127.0.0.1:11435`）と `qwen3-coder:30b` を用意しておく。NVIDIA GPU 1 台、空き 12 GiB 以上、計算処理の競合なし、専用サーバーにロード済みモデルなしが必要。CPU 単独の実行は認めない。DELE はサービスの起動・停止、ダウンロード、別の接続先への切り替えを行わない。
2. bubblewrap、利用者名前空間、分離内の `io_uring` とループバック、Rust の WASM ターゲット、Clippy、OpenSSL、wasm-pack、wasm-opt、基準に合う wasm-bindgen、オフラインの Cargo キャッシュが必要。既存の Rust と Cargo のツール、GPU を調べる `nvidia-smi` を PATH から使えるようにする。分離に失敗した場合は停止する。
3. 同じ評価器で、変更していない基準の分離評価を先に行う。計測用と実験用の置き場は分ける。どちらもリポジトリの外を指定し、試行中は別の評価・ビルドを重ねない。

#### 実行前に不足条件を調べる（任意）

変更のない評価器で、既存の親ディレクトリの下にある未作成の計測先を指定する。

```bash
uv run --locked python ../docs/dele/measurements/scripts/check_ollama_baseline.py --diagnose --state-dir ../../dele-baseline
```

- JSON の `checks` に `disk`、`gpu`、`settings`、`toolchain`、`namespace`、`tools`、`offline`、`ollama` を記録する。`ok` は確認済み、`blocked` は不足や異常、`skipped` は前提がそろわず未実施。空き容量は `disk.free_bytes` の `state` と `git` で読める。全項目確認時のみ `ready=true` で終了コード 0。それ以外は 3。
- 検査を始められない場合や中断した場合は `checks.setup.resource` を見る。`location` は保存先、`checkout` は評価器や基準、`busy` は実行中の排他を確認する。`process` では子孫の終了を確認するまで、計測先の親に残った `.dele-diagnose-*` を保全する。
- 同じ Git の評価と排他し、使い捨ての領域で検査する。指定した計測先や DB は作らない。ローカルの全条件を確認できた場合だけ、専用 Ollama に版、モデル一覧、ロード状態を問い合わせる。推論、モデルのロード・解放、候補の作成、ビルド、評価はしない。

#### 基準を計測する

診断と同じ計測先を指定できる。基準計測と本実行では、その都度、同じ Git での排他と上位の設定を調べる。オフライン依存を確認した後も、空き容量が開始時の条件を満たす場合だけ専用 Ollama に問い合わせる。

```bash
uv run --locked python ../docs/dele/measurements/scripts/check_ollama_baseline.py --state-dir ../../dele-baseline
```

計測用にはまだ存在しないディレクトリを指定する。空き容量や環境に問題があれば停止する。推論は行わず、専用サーバーのモデル情報と空きを照会する。計測が終わると `e/<step_id>/baseline.json` に結果と成果物の対応表、同じ階層の `out/` に原本が残る。計測用のストアにはイベントを追加しないため、基準の成果物は `baseline.json` と `out/` で確認する。判定が `pass` で G4 の未検証、分離の実施、645 パッケージを確認できた場合に、次のコマンドで実験に進む。

```bash
uv run --locked dele --state-dir ../../dele-ollama state init
uv run --locked dele --state-dir ../../dele-ollama run --worker ollama --json
uv run --locked dele --state-dir ../../dele-ollama state events --json
uv run --locked dele --state-dir ../../dele-ollama state verify
```

指示は基準のロードマップの該当節、`fav/Cargo.toml` と [Cargo.lock の抜粋](../docs/dele/measurements/2026-12-29-ollama-preflight.md)から構成する。文脈長 32,768、出力枠 8,192、温度 0、seed 1。再試行時は直前の不合格の分類を追記する。応答全文をパッチとして検査し、`tonic`・`prost`・`petgraph` の直接依存を外して lock を整理した 2 ファイルだけを作業ツリーへ反映する。

候補のビルド、Clippy、テスト、生成したプログラム、再ビルド、WASM はネットワークを分けた bubblewrap 内で実行する。WASM のツールは `--mode no-install` を使う。制御側で終了の証拠、ログ、G8 の差分、実行時の環境とゲートの順序を照合する。`attempts=0` は試行に入る前の停止。`stop_reason` と `detail`、`run.stopped` の `resources.json` を確認する。`needs_human` では新たな実行を始めず人の判断を待つ。

### 停止条件

| 確認するもの | 続行の条件と停止時の動作 |
|---|---|
| 空き容量 | 各試行の前は 30 GB 以上、処理中は 15 GB 以上。状態の置き場と Git の共通ディレクトリを個別に測る。1 GB は 10 億バイト。外部コマンドを待つ間は 0.25 秒ごとに確認する |
| メモリ | 子孫の合計 12 GiB。Windows は Job Object でコミット量を制限する。Linux は RSS 合計を約 100 ms ごとに測る。共有ページを重複して数え、瞬間的な超過を防げない |
| 時間 | 1 実行で 6 時間。`--eval-timeout SECONDS` は評価コマンドごとの上限。既定 3,600 秒で、有限の正数を指定する。Worker の時間制限は別。候補の保存開始後は Git 参照の照合を優先する |
| 不合格 | 新しい作業ツリーで作り直す。同じ実行で 3 回目の不合格に達すると `task.escalated` を記録し `needs_human` で停止。規定は 2 回、試行は最大 3 回 |
| 停滞・中断 | 同じタスクで一度評価した木は再評価せず `limit` で停止。環境故障、資源不足、停滞、中断は不合格に数えず、自動再試行しない |

不合格に数えるのは変更なし、パッチ不備、Worker 単独の時間切れ、事前検査の却下、ゲートや目標の未達、候補に原因があると確定した判定不能。候補の HEAD やファイルを読めないだけでは原因を決めずに止める。
**G4 は未検証**。G3 の監視 5 件の再発は報告で強調し、失敗を免除しない。新たな不安定性は基準でも確認する。

`run --json` と `resume <run_id> --json` は次の項目を返す。

| 項目 | 意味 |
|---|---|
| `run_id`、`state`、`attempts`、`failed` | 実行 ID、状態、試行数、不合格数 |
| `stop_reason`、`detail` | 実行の停止理由と説明。完了時の理由は `null` |
| `attempt_id`、`outcome`、`reason`、`report` | 最後の試行の ID・結果・理由と報告のパス。最初の試行前に止まるとすべて `null` |
| `commit`、`ref` | 保存した候補のコミットと参照。未保存なら `null` |

終了コードは合格が 0、不合格で判断待ちが 1、引数や設定の誤りが 2、環境の故障・資源不足・中断した試行などが 3、Ctrl+C と試験用の `crash` が 130。
報告は拡張子のない Markdown の成果物。リンクから過去の試行と根拠を読める。公開前にはパスや個人情報を確認する。

Ollama の終了済みの記録は、実行時と同じチェックアウトで次のように照合する。試行前停止、途中の応答と再試行、事前検査の変更先と要約、評価の分離、候補の保存と後片付けを確認する。JSON に指示や返答の本文は含めない。`temporary` は評価用の一時領域を使わなかった場合は `none`、掃除済みなら `removed`、異常時に削除を見送った場合は `retained`。照合できた場合の終了コードは 0。試行の合否は `attempts`、実行の停止理由は `stop_reason` で確認する。再開・推論・評価は起動しない。

```bash
uv run --locked python ../docs/dele/measurements/scripts/verify_ollama_run.py --state-dir ../../dele-ollama "$run_id"
```

偽の Worker の正解パッチを 1 試行だけ評価した記録は、実行時と同じチェックアウトで `uv run --locked python ../docs/dele/measurements/scripts/verify_single_task.py --state-dir ../../dele-state <run_id>` を使って照合できる。ビルドは繰り返さない。
既定では合格と採用を要求する。[実評価の記録](../docs/dele/measurements/2026-12-21-single-task.md)のように、不合格と保存されなかったことを調べる場合は、失敗したゲートごとに `--expect-failure G3` などを付ける。

### 途中で止まった場合

1. `dele --state-dir ../../dele-state state show` で実行 ID と開いた step を確認する。書き手の動作中や監視の終了前にも `state events --json` で記録を読める。
2. 監視役は子孫を回収してから状態の置き場の `.dele-active` を消す。残っている間は `run` と `resume` が止まる。終了処理が終わっても残る場合は、書き手・監視役と子孫がすべて終了したことを確認する。名前や PID だけを頼りに停止しない。確認できなければそのまま保全する。
3. 終了を確定できたときだけ、ほかの書き手を起動しない状態で残った目印を置き場の外に退避する。DB、作業ツリー、Git の参照は書き換えない。同じ版・コミット・置き場を使って次の順に照合する。

```bash
uv run --locked dele --state-dir ../../dele-state state verify
uv run --locked dele --state-dir ../../dele-state resume <run_id> --json
uv run --locked dele --state-dir ../../dele-state state verify
```

再開は保存の成否を照合し、掃除と報告、結果の確定を続ける。Worker、評価、コミットのやり直しは行わない。閉じた実行には記録済みの結果を返す。`needs_human` を解除する操作は未実装。
参照先が意図と異なる、作業ツリーの所有を確認できないといった場合は停止する。[照合の手順](../docs/dele/adr/006-single-task-control.md) に従って現物を確認する。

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

### 評価の前に確認すること

- **起動はコンソールスクリプト `dele` から**。カレントディレクトリと `PYTHONPATH` を経由して候補側からコードを読み込まないようにする。信用できない候補は評価しない。`build.rs` とテストは同じ利用者の権限で動く。プロセスの監視だけでは OS の分離はできない。
- 評価器は外部ツールを絶対パスから選ぶ。候補、出力先、評価器や仮想環境を PATH から外し、Windows の `.bat` や `.cmd` は起動しない。子に渡すのは OS・言語設定、ホーム・一時領域、必要な Rust やビルド設定などの[許可した名前](src/dele/evaluator/environ.py)に限る。Git の外部設定を無効化する。任意の runner、wrapper や資格情報の変数は転送しない。Linux では Windows 用の設定を避けるため子の `CXXFLAGS` を空にする。
- 候補の上位にある Cargo、Rust、Clippy、Favnir の設定と Cargo ホームの設定を点検する。評価先とキャッシュへの書き込みも試す。G3 の Favnir のキャッシュは `HOME`、未設定なら `USERPROFILE` の下の `.fav/cache` にある。
- G3 には `openssl` と、Linux では `io_uring` を初期化できる実行環境が必要。PowerShell から使う場合は Git の `mingw64\bin` などを PATH に含める。Windows ではビルド前に残った `deps/fav-*.exe` のロックも確かめる。G6 の `fav fmt --check` のため、作業ツリーを LF で作成する。
- G7 は `wasm-pack`、`wasm-opt` と基準の `crates/favnir-wasm/Cargo.lock` と同じ版の `wasm-bindgen`（0.2.121）が必要。必要なキャッシュとツールはあらかじめ用意する。
- GPU を検出したときは `nvidia-smi` で空きと計算中のプロセスを調べ、使用中・空きなし・不明なら停止する。Windows は照会できなければ停止する。単独の `dele eval` は Ollama に接続しない。`run --worker ollama` では推論先を確認し、応答後と評価前にモデルの解放を確かめる。
- **G4（自己コンパイル）は未検証**。基準では Stage 2 でメモリを使い果たす。v1.0.0 の宣言前に見直す。R4 と G3 の `bootstrap_*` の保護を継続する。

ビルド前に実行条件を満たせなければ環境の問題として停止する。単独の `dele eval` では `run` 全体の時間・ディスク予算や一時領域の掃除を行わない。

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
| `.dele-active` | 外部プロセスの監視が終わるまで残す目印。読み取りを妨げない |
| `state.db` | SQLite のイベント列と状態の写し。WAL の補助ファイルを伴うことがある |
| `artifacts/sha256/<先頭 2 文字>/<SHA-256>` | イベントが参照する成果物。1 件 1 GiB まで |
| `artifacts/tmp/` | 書きかけの成果物 |
| `w/<step_id>/` | 試行ごとに作る一時的な linked worktree |
| `e/<step_id>/` | 評価ごとの `out`・`tmp`・`target`。子孫の終了と判定の根拠を確認してから、所有する `tmp` と `target` だけを削除する。評価の判定不能・中断時は保全する |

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
- Ollama の `worker` では `step.started` の `payload.intent` に `worker`、`model_id`、`timeout_seconds`、`request`（指示の SHA-256）を記録する。`step.finished` の `payload.summary` には取得できた `response`、`patch`、`input_tokens`、`output_tokens`、`model_digest`、`server_version`、`gpu_free_mib`、`size_vram`（バイト）、`released`、`gpu_free_after_mib` を含める。途中の応答は `partial=true`。本文が完結しても解放を確認できなければパッチの適用を止める
- `evaluate` の `payload.intent.isolation` は分離の指定。実施の確認には `step.finished` の `payload.summary.isolation` と `result.json` の `environment.isolation.commands` を使う
- `run.started` の `resources.json` は上限、`attempt.started` の同名の成果物は試行開始時の観測を含む。開始前の容量不足などでは `run.stopped` に観測を付ける
- `evaluate` と `cleanup` の `step.started` の `payload.intent.resources` に観測を残す。`cleanup` の `step.finished` の `payload.summary.temporary` は `none`（評価なし）、`removed`（削除済み）、`retained`（保全）。復旧時など値がない場合がある
- 制御ループから起動した評価器が環境や資源の問題で止まったとき、今回の照合用の値を含む `resource-stop.json` があれば検証し、成果物に残す。中断時に確定していたゲートの結果が含まれることもある
- 実行中のゲートは `eval` の出力先の `progress.json` に表示する。候補も変更できるので合否の根拠に使わない

[画面ごとの項目と読み取り手順](../docs/dele/measurements/2026-12-27-observation.md)・[合格と不合格のイベント見本](../docs/dele/measurements/data/2026-12-27-state-events.json)・[再試行と試行前の停止の見本](../docs/dele/measurements/2026-12-28-run-limits.md)・[中断から再開する見本](../docs/dele/measurements/2026-12-28-fault-injection.md)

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

## 偽の Worker の障害注入テスト

`loop/` で [9 シナリオ](../docs/dele/versions/v0.8.0/spec.md)をまとめて実行できる。ケースごとに一時リポジトリと状態ストアを作る。基準 `9f319ac` のパッチ対象 5 ファイルの Git blob をローカルから取得するため、それらを含む Git チェックアウトが必要。推論サービスや外部のビルドツールは使わない。

```bash
uv run --locked pytest -q -rs tests/test_fault_injection.py
uv run --locked pytest -q -rs tests/test_fault_injection.py -k crash
```

試験では空き容量を 30 GB として扱い、ビルド系のコマンドを模擬する。`crash` は試験で起動した書き手を強制終了し、監視役が子孫を回収した後に別プロセスで再開する。通常の `dele run --scenario crash` は中断を通知して終了する。結果の読み方は[障害注入と再開の記録](../docs/dele/measurements/2026-12-28-fault-injection.md)を参照。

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
