# DELE v0.2.0 Tasks — 評価器

Date: 2026-12-10
Status: COMPLETE（2026-12-11。完了条件の読み替えは 2026-12-16 に人が承認）

---

## T0: 事前確認

- [x] ブランチが `exp/dele` で、`.claude/settings.local.json` と `docs/dele/versions/v0.2.0/`（この計画文書）以外に変更が無い
- [x] `git rev-parse HEAD` が `8cafe3ecd2f831375d1a8846f7c7e5742dfe0bbb`（spec の `BASE`。2026-12-11 に favnir v110.0.1 の `9f319ac` を積んだので、`BASE` をそれに変えた）
- [x] `uv --version` が 0.10.4 以上、`uv run python -c "import platform; print(platform.python_version())"` が 3.14
- [x] C: の空きが 30 GB 以上（ADR-004 の `T_start`）
- [x] `wasm-pack --version` が動き、`rustup target list --installed` に `wasm32-unknown-unknown` がある
- [x] `git --version` が 2.31 以上（`--no-renames` と linked worktree の扱いのため。2026-12-10 は 2.52.0）
- [x] `git worktree list` が 1 行だけ（このチェックアウトだけ）

## T1: `errors.py`、`paths.py`、`config.py` の変更（plan Step 1）

- [x] `errors.py` に `ConfigError` を置き、`dele.config.ConfigError` でも使えるようにする
- [x] パスの補助関数を `paths.py` に公開関数として移す（`config.py` の振る舞いは変えない）
- [x] `find_git_dirs()` を実装する（git を起動しない）
- [x] 状態の置き場の重なりの確認に git ディレクトリを加え、`Config.git_dirs` と `config show` の `git_dirs` を足す
- [x] `load_config()` で評価器のチェックアウトが見つからなければ `ConfigError`
- [x] バージョンを 0.2.0 にし、`uv lock` で `uv.lock` を更新する
- [x] v0.1.0 のテストを直し、`test_config.py` と `test_paths.py` にテストを足す
- [x] `uv run basedpyright` の終了コードが 0、`uv run pytest` が全件合格

## T2: `model.py` と `parsing.py`（plan Step 2）

- [x] ゲートの ID・状態・判定・結果の型と、JSON への変換を実装する
- [x] 判定（`verdict`）と `complete` の計算を純粋関数にする
- [x] 出力の読み取り（`test result:` 行、テスト名、特定のテストの `ok`、エラーコード、`fav test`）を実装する
- [x] `test_parsing.py`
- [x] `uv run basedpyright` の終了コードが 0

## T3: `process.py`（plan Step 3）

- [x] `run_step()` を実装する（ログ、所要時間、終了コード、起動できないときの `error`）
- [x] 時間切れと `KeyboardInterrupt` でプロセスツリーごと止める（Windows は `taskkill /F /T`）
- [x] 表示用のパスの置き換え（`<candidate>` など）
- [x] `test_process.py`（孫プロセスまで止まることを含む）
- [x] `uv run basedpyright` の終了コードが 0

## T4: `baseline.toml` と `baseline.py`（plan Step 4）

- [x] `baseline.toml` を spec §5 の内容で作る（G4 は既知の失敗）
- [x] `load_baseline()` を実装する（spec §5 の規則、テスト名の一覧は評価器のチェックアウトの中に限る）
- [x] `test_baseline.py`
- [x] `uv run basedpyright` の終了コードが 0

## T5: `workspace.py`（plan Step 5）

- [x] `locate_evaluator()` と、評価器のコミット・`dirty` の取得
- [x] `validate_candidate()`（4 条件と守る対象との重なり。git を起動しない）
- [x] 候補に対する git を `--git-dir` と `--work-tree` と `GIT_COMMON_DIR` を明示し、`--no-optional-locks` を付けて実行する
- [x] G8 で git のメタデータ（`HEAD`、`index`、`commondir`、`config`、`info/exclude`、フックなど）のハッシュも比べる。読めないファイルは変更として扱う
- [x] G8 のスナップショットと比較（中身の SHA-256、`.git` ファイル、分類）
- [x] `conftest.py` に、隔離した git でリポジトリと linked worktree を作る補助を足す
- [x] `test_workspace.py`
- [x] `uv run basedpyright` の終了コードが 0

## T6: `gates.py`、`metrics.py`、`run.py`、偽のツール（plan Step 6）

- [x] `prepare()`（パスの検証、`--out` と `--target-dir` の作成）
- [x] G1〜G8 を spec §3 のとおりに実装する（G4 の完全一致と `ok` 行、G5 の上限、G8 の前後比較、G5・G6 の前提、既知の失敗は実行しない）
- [x] G3 のテストのバイナリの見出しと要約の行の数の比較、G4 の `--include-ignored` と「1 passed; 0 failed」、G5 の要約の行の件数とコードの無いエラー
- [x] `environ.py`: 子プロセスに渡す環境変数を絞る（消した名前を記録）、ツールを PATH の絶対パスの項目から探す。カレントディレクトリやツールが候補などの中にあればエラー
- [x] 結果の文字列（`paths` 以外）をすべて伏せる（`<home>` と `/` 区切りの形を含む）。`unverified_gates`。指標に `test_binary_bytes`、`target_bytes_start`、`target_fresh`
- [x] 指標を spec §4 のとおりに実装する（クリーンビルドの target は測るたびに消す）
- [x] `evaluate()` と `result.json` の書き出し（spec §7、パスの置き換え）
- [x] 偽の cargo、fav、wasm-pack（シナリオの JSON、呼ばれた引数の記録）
- [x] `test_evaluate.py`
- [x] `uv run basedpyright` の終了コードが 0

## T7: `cli.py` の `eval` と信頼境界（plan Step 7）

- [x] `dele eval` を実装する（spec §2。要約、`--json`、終了コード 0・1・2・3・130）
- [x] `main()` に評価の文脈を引数で渡せるようにする（環境変数などで外に開けない）
- [x] `test_cli.py` に `eval` のテストを足す
- [x] `test_trust_boundary.py`（候補の中の評価器・基準・`dele`・`sitecustomize.py`・標準ライブラリと同じ名前のモジュールを読まない、コンソールスクリプトの経路、`python -m` の対照実験）
- [x] `uv run basedpyright` の終了コードが 0

## T8: 型チェックとテストの実行（plan Step 8）

- [x] `uv run basedpyright` の終了コードが 0（警告も失敗扱い）
- [x] `uv run pytest` が失敗 0 件、skip 0 件
- [x] `uv run python -X warn_default_encoding -m pytest` が失敗 0 件、skip 0 件
- [x] `uv run dele --version` が `dele 0.2.0`、`uv run dele eval --help` が終了コード 0

## T9: 完了確認の評価（plan Step 9）

- [x] 両方の Ollama の `/api/ps` が空。開始時の C: の空きを記録する
- [x] 2 回目の評価（`599f477`。G3 だけが favnir のテストの並列実行の競合で落ちた）の結果と原因を記録する（計測記録 §4、`data/2026-12-11-evaluator-run2.json`）
- [x] 基準コミットを favnir v110.0.1 の `9f319ac` に取り直す（ユーザーの判断。`baseline.toml` の `name` と `commit`、`test_baseline.py`。テスト名の一覧は同じものを使う）
- [x] `9f319ac` の linked worktree を `core.autocrlf=false` で作る（作業ツリーのファイルが LF）。`openssl` が `PATH` にある（Git Bash から起動する）
- [x] `uv run --locked --project loop dele eval --clean-builds 3 --rebuilds 3` が終了コード 0（カレントはリポジトリのルート）
- [x] 1 回目の評価（環境の誤りで不合格）の結果と原因を記録する（計測記録、`data/2026-12-10-evaluator-run1.json`）
- [x] G1、G2、G3、G5、G6、G7 が `pass`、G4 が `known_failure`（`unverified_gates` が `["G4"]`）、G8 が `pass`（変更は既知のものだけ、メタデータの変化なし）、`complete` が `true`
- [x] テスト名の一覧が基準と完全一致（4,643 件）。合格 5,242、失敗 0、無視 95。テストのバイナリ 5 個、要約の行 5 行。E0024 が 13 件で要約の行も 13 件
- [x] 候補の中に `fav/target/` と `crates/favnir-wasm/target/` が無い
- [x] 指標がすべて記録されている
- [x] G4 のゲートの関数を本物の cargo で動かす（`docs/dele/measurements/scripts/g4_gate_check.py`。無視されていない短いテストで `pass`、`#[ignore]` の失敗するテストで `fail`、当たらない名前で `fail`）
- [x] 食い違いがあれば spec の手順で扱い、記録する
- [x] 結果の JSON を、`paths` を伏せて `docs/dele/measurements/data/` に置く
- [x] 作業用の場所は残す（消すのは T11 の最後）

## T10: 文書（plan Step 10）

- [x] `docs/dele/measurements/2026-12-10-evaluator-baseline.md` を書く（G4 の確認のログの要約を含む）
- [x] `docs/dele/measurements/scripts/watch_g4.ps1` と `g4_gate_check.py` を置く（パスは伏せる）
- [x] ベースライン計測（2026-12-09）に G4 の訂正の注記を足す
- [x] ADR-003 を更新する（§2 の信頼境界の規則・環境変数・ツールの場所、G4、G3 の `--no-fail-fast` と見出しの数、G5 の要約の行、G7 の出力先、G8 の無視されたファイル、既知の失敗、保護パスの候補、未決定事項）
- [x] ロードマップ（v0.2.0 を完了、完了条件と「個別に実行できる」に G4 の例外を注記、v0.3.0・v0.5.0・v0.6.0・v0.7.0 に持ち越しの項目）と `docs/dele/README.md` を更新する
- [x] `loop/README.md`（`PYTHONPATH` を設定しない、評価の環境の注意を含む）と `loop/CHANGELOG.md` を更新する
- [x] spec §7 の JSON の例を、評価の結果に合わせる

## T11: 最終確認と tasks.md の更新

- [x] `uv sync --locked` が通る。実行時の依存が 0 件
- [x] `git ls-files -co --exclude-standard -- loop` に `.venv/`、`__pycache__/` が無い
- [x] `git status --porcelain --untracked-files=all -- . ":(exclude)loop" ":(exclude)docs/dele" ":(exclude).claude/settings.local.json"` が終了コード 0 で空
- [x] `git diff --exit-code --stat "$BASE" -- . ":(exclude)loop" ":(exclude)docs/dele" ":(exclude).claude/settings.local.json"` が終了コード 0 で空
- [x] 本ファイルを COMPLETE（完了条件の読み替えは人の承認待ち）にし、T0 を含む全チェックボックスを `[x]` にする
- [x] code-reviewer でレビューし、指摘と対応を下の表に記録する。評価にかかわる変更をしたら、worktree を作り直して評価し直す
- [x] 完了報告に、完了条件の読み替え（spec の表と、承認を求める範囲の 2 つ）と「人への提案」を書き、承認を求める（承認されたら日付を下の記録に書く。退けられたら spec の手順で戻す）
- [x] 作業用の場所を消す（`git worktree remove --force`、`Remove-Item`）。`git worktree list` が 1 行だけ、作業用の場所が無いことを確かめ、空きの数値を記録する

---

## 完了条件（spec と 1 対 1）

| spec の完了条件 | 確かめるタスク |
|---|---|
| 基準コミットの評価が期待どおり（ゲートの状態、判定、テスト名、件数、E0024、target を作らない、指標） | T9 |
| G4 のゲートの関数を本物の cargo で動かす | T9 |
| 完了条件の読み替えと人への提案を完了報告に書く（読み替えは人の承認を要する） | T11 |
| 評価器を候補から読み込まないことのテスト | T7 |
| `uv run basedpyright` の終了コードが 0 | T8 |
| `uv run pytest` と `-X warn_default_encoding` 付きが、失敗 0 件、skip 0 件 | T8 |
| `uv sync --locked`、実行時の依存 0 件 | T11 |
| `loop/` と `docs/dele/` 以外に差分が無い | T11 |
| 結果の JSON と計測記録、G4 の監視のスクリプト | T9、T10 |
| ADR-003、ベースライン計測の訂正、ロードマップ、README、CHANGELOG | T10 |

---

## 記録

（実装時に記入。ユーザー名を含む絶対パスは伏せる）

| 項目 | 値 |
|---|---|
| `BASE` | `8cafe3ecd2f831375d1a8846f7c7e5742dfe0bbb`（T0 で確認）。2026-12-11 に `9f319ac677a9ea53a168f9972d7a78571986d230`（favnir v110.0.1）に変えた |
| T0 の時点の C: の空き | 75.3 GB（2026-12-10） |
| 完了確認の評価の開始時の C: の空き | 69.1 GB（3 回目、2026-12-11。2 回目は 80.2 GB） |
| 完了確認の評価の所要時間 | 20.1 分（3 回目。1 回目 18.5 分、2 回目 17.2 分） |
| 完了確認の評価のディスク使用の最大 | 約 8.8 GB（全ゲートの後の `<target>/fav` 8.55 GB と WASM 用 0.22 GB。クリーンビルドの各回は 6.18 GB で、共有の target が空のうちに測る） |
| 作業用の場所を消した後の C: の空き | 69.2 GB（2026-12-11。`git worktree list` は 1 行、作業用の場所は無い。v110.0.1 の確認の置き場も消した） |
| 完了条件の読み替えの承認 | 2026-12-16。v0.2.1 の完了報告で 4 点（G4 の期待値を `known_failure` にする、G8 は既知の問題を除いて `pass`、評価器の固定を v0.6.0 に送る、判定が `pass` でも G4 は未検証）を挙げて確認を求め、ユーザーが「OK」と答えた |

---

## レビュー記録

### spec-reviewer（2026-12-10、実装の途中で受領。HIGH 1、MED 15、LOW 16）

指摘を受けたときには Step 1〜7 の実装がほぼ終わっていた。指摘のうち v0.2.0 の評価の正しさにかかわるものは実装とテストで直し、
攻撃的な候補への備え（候補を実際に評価するのは v0.6.0 から）のうち重いものは、理由を書いて後のバージョンに送った。

| ID | 指摘 | 対応 |
|---|---|---|
| HIGH-1 | 承認済みのロードマップの完了条件（同じ合否）を、明記も承認もなく読み替えている。G4 の関数が本物の cargo で一度も動かない | spec の完了条件に読み替えの表を置き、承認を完了報告で求める（T11）。ロードマップに G4 の例外を注記する（T10）。G4 の関数を本物の cargo で 3 通り動かす手作業の確認を T9 に足した |
| MED-1 | `--ignored` では `#[ignore]` を外した瞬間に偽の不合格。`--nocapture` で `ok` 行が崩れる | `--include-ignored` に変えた。合格は終了コード 0・`ok` 行・要約の行 1 行で「1 passed; 0 failed」の 3 つ。`--nocapture` は付けないと spec に書いた。0 件・無視だけ・要約なし・`--nocapture` の形・2 件のテストを足した |
| MED-2 | 既知の失敗の記録・人への提案・元に戻す手順が足りない。判定 `pass` が I-1 とずれる | spec に「人への提案」の節と元に戻す手順を書いた。`unverified_gates` と要約の「未検証: G4」を実装した。監視のスクリプトとログの要約を計測記録に残す（T10）。見直しの時期を `baseline.toml` に持たせるのは形の変更になるので送り、理由の文に書くだけにした |
| MED-3 | G3・G6 にも「実行されていないのに合格」がある（`#[ignore]` の追加、`process::exit(0)`、`.fav` のテストの削除） | (b) は G3 で見出しと要約の行の数を比べて実装した（漏れた `fav test` の要約の行は数えない）。(a) 無視されたテストの名前の集合と (c) G6 のテスト名の集合は、基準の側のデータを作る必要があるので v0.3.0 に送った（spec「後のバージョン」） |
| MED-4 | G5 (4) は、チェッカーが途中で止まると改善として合格する | 終了コード 1 では要約の行の件数と診断の数の一致を必須にし、コードの無い `error` の行は不合格にした。テストを足した |
| MED-5 | 「git の実行先は変わらない」は `.git` ファイルについてしか成り立たない。`GIT_*` の引き継ぎ、`git status` の index の書き換え | `GIT_*` を消し（設定ファイルの場所を決める 3 つは残す）、`GIT_COMMON_DIR` を明示、`--no-optional-locks` を付けた。G8 で git のメタデータのハッシュを比べる。`commondir`・`skip-worktree`・`info/exclude` のテストを足した。`GIT_CONFIG_NOSYSTEM` は本番では使わない |
| MED-6 | Windows では名前だけのツールをカレントディレクトリから探す | ツールを PATH の絶対パスの項目から探して絶対パスにし、`taskkill` は `%SystemRoot%` から呼ぶ。カレントディレクトリやツールが候補・`--target-dir`・`--out` の中ならエラー。解決したパスを結果に残す |
| MED-7 | 環境変数をすべて引き継ぐので ADR-003 §2 に反する | 除外の一覧で絞り、消した名前を記録する（spec 決めること 2 の 9）。ADR-003 §2 を更新する（T10） |
| MED-8 | 指標の測り方が ADR-003 §5 と合わない（target の積み重なり、1 回だけ、テスト用バイナリ） | `target_bytes_start` と `target_fresh` を記録。完了確認はクリーンビルドと再ビルドを 3 回ずつ（中央値。ウォームアップの除外は入れず各回の値を残す）。`test_binary_bytes` を足した。favnir のロードマップの基準値の更新は人への提案に入れた |
| MED-9 | ロードマップに書き戻す先送りの項目が足りない（v0.5.0、v0.6.0） | plan Step 10 と T10 に足した |
| MED-10 | Step 9 の順序で、最後の結果に指標が残らない。作業用の場所を早く消しすぎる | 作業用の場所はレビューの対応が終わるまで残し、消すのを T11 の最後に移した。評価し直すときの扱いを plan Step 9 に書いた |
| MED-11 | 基準の一覧は作業ツリーで CRLF | 読み込みは `splitlines()` で LF と CRLF の両方を受け付けていた（同梱の基準が 4,643 件で読めることをテストで確かめている）。spec §5 に明記した。比較は Python の集合で行う |
| MED-12 | Windows だけの処理を strict の型チェックと「skip 0 件」の下でどう書くか | `process.py` だけ `sys.platform` で分ける例外と、Windows 以外の分岐は Windows のテストで実行しないことを spec §8 に書いた。UTF-8 以外の名前はバイト列を読む純粋関数のテストにしている |
| MED-13 | メモリを使い果たす危険は G4 に限らない（`#[ignore]` を外すと G3 が実行する） | spec「後のバージョン」と「人への提案」に書き、人に選んでもらう（v0.3.0 で判断ゲートに回すか、メモリの上限を v0.6.0 より前にするか） |
| MED-14 | 結果が基準と食い違ったときの扱いが無い | spec の完了条件に手順を書いた（人の判断なしに基準やゲートを変えない） |
| MED-15 | Windows でプロセスツリーを確実に止められない。長い `wait` の間 Ctrl+C が届かない | 0.5 秒の間隔で待つようにした（テストを足した）。根が先に終わったときの限界を spec §8 に書き、ジョブオブジェクトは v0.7.0 に送った |
| LOW-1 | パスの長さの計算が `\fav\` と `clean-...` の分を数えていない | spec を約 189 文字と約 214 文字に直した |
| LOW-2 | 所要時間とディスクの見積もりが甘い。target が 2 つになる | spec の「着手前の注意」を直し、決めること 3 に target が 2 つになることを書いた |
| LOW-3 | 「C: の空きが戻ったこと」は確かめようがない | 「作業用の場所が無いこと」と空きの数値の記録に置き換えた |
| LOW-4 | パスを伏せる処理を `reason`、`error`、`details` にも | `paths` 以外の結果の文字列をすべて伏せる。`<home>` と `/` 区切りの形も置き換える。`reason` の中のパスのテストを足した |
| LOW-5 | `dir_size` がジャンクションをたどる | 指摘どおりだった（Python 3.14 の Windows でも `os.walk(followlinks=False)` はジャンクションの中に入ることを手元で確かめた）。リンクとジャンクションを自分で除くようにし、`test_metrics.py` を足した。cargo のハードリンクの二重計上は基準と同じ数え方として残す |
| LOW-6 | クリーンビルド用のディレクトリを消すときの安全策 | `mkdir(exist_ok=False)` で作り、`shutil.rmtree`（Windows では 3.8 からジャンクションの中を消さない）と書き込み禁止の解除・再試行で消す。消せなかったときは理由を記録する（実装済み）。ジャンクションの先を消さないことと、読み取り専用のファイルのテストを `test_metrics.py` に足した |
| LOW-7 | 読めないパス、`.git` がディレクトリに置き換わる、スナップショットの時期 | 読めないファイルに印を付けて変更として扱う。`.git` がディレクトリになれば読めないので変更になる。前のスナップショットを最初に取るようにした。`target/` の有無は完了確認で確かめる |
| LOW-8 | 標準ライブラリと同じ名前のモジュール、`PYTHONPATH` | `json.py`・`argparse.py`・`tomllib.py` を信頼境界のテストに足した。`PYTHONPATH` は README で設定しないよう書く（子プロセスには渡さない） |
| LOW-9 | 子プロセスの列挙に `rustc` と `taskkill` が抜けている。`rust-toolchain.toml` | spec 決めること 2 の 1 に足した。`rust-toolchain.toml` は「後のバージョン」に書いた |
| LOW-10 | 背景の文言 | 直した（「安全な範囲では完了しない」「少なくとも基準の時点では」、`--nocapture` 付きだったこと） |
| LOW-11 | 要約の「G1〜G8 をすべて評価」が誤解を招く | 「未検証: G4（既知の失敗）」を足した |
| LOW-12 | 「基準コミット」の 2 つの意味、引用の出どころ | 完了条件と人への提案では `599f477` を明示した（2026-12-11 に基準コミットを `9f319ac` に取り直したので、いまは `9f319ac`）。評価器の固定は「評価器のチェックアウトの固定」と書き分けた |
| LOW-13 | T0 の `<base>` の行、`git worktree list` の書き方 | 記録の表に `BASE` を書き、T0 を「1 行だけ」にした |
| LOW-14 | `--rebuilds` と G1 を含まない `--gate` | 実装は、測らずに理由を記録する形になっていた。spec §4 に書き、テストを足した |
| LOW-15 | 完了確認の時点で評価器の `dirty` が空にならない | spec に書き、計測記録に評価器の状態を書く |
| LOW-16 | `find_git_dirs` の `.git` が無いとき、相対の戻り参照、`lstat`、`C:/` の形 | `.git` が無ければ空（v0.1.0 のテストが通る）。`.git` はリンクをたどらずに調べる。戻り参照と `commondir` の相対パスは git ディレクトリが基準。比較は正規化した `Path`（Windows では大文字と小文字、`/` と `\\` を区別しない） |
| その他 | `importlib.resources` の `Traversable`、`--import-mode=importlib` での補助の共有、`tests/fakes` の型チェック、G7 のネットワーク | 基準は評価器のチェックアウトのファイルとして読む（`packaged_baseline_path`）。補助は `tests/support.py`（`pythonpath` に `tests`）。`tests/fakes` も strict の対象で 0 件。G7 の注意を spec に書いた |

### spec-reviewer の再レビュー（2026-12-10、完了確認の評価の前。HIGH 0、MED 3、LOW 12）

前回の表の対応が本文と実装に反映されているかを確かめてもらった。指摘はすべて、完了確認の 2 回目の評価の前に直した。

| ID | 指摘 | 対応 |
|---|---|---|
| MED-A | 承認を求めるのが COMPLETE とロードマップの「完了」より後。退けられたときの手順が無い。承認の範囲に、評価器の固定を v0.6.0 に送ることと、ADR-003 §1 と `unverified_gates` のずれが入っていない | spec の完了条件に承認の範囲（2 つを追加）と、退けられたときの手順（状態を戻し、spec を直して T9 から）を書いた。承認までは「COMPLETE（承認待ち）」とし、ロードマップと README も「承認待ち」と書く。T11 は「承認を求める」を項目にし、承認そのものは記録の表に書く |
| MED-B | 評価し直すと `target_fresh` が false になり、§4 の規則で指標を比べられない。評価し直す前に worktree を戻す手順が無い | spec §4 に「指標の基準値は `target_fresh` の実行から取る」と書いた。検証コマンドと plan Step 9 に、worktree を同じパスで作り直してから新しい `--out` で評価する手順を書いた。実際には、1 回目の後に環境を直したので target を消して最初からやり直した（2 回目も `target_fresh`） |
| MED-C | G8 は、`*` だけの `.gitignore`（uv の `.venv` と同じ形）、既定の excludes、`refs/` ですり抜けられる | 1 回目の評価の後の候補に無視されたファイルが 0 件だったので、スナップショットに無視されたファイルを入れた（`--ignored=traditional` で 1 つずつ並べる）。新しい `.gitignore` で隠したファイルと、無視されたファイルの書き換えのテストを足し、変更を戻すと落ちることを確かめた。`refs/` と利用者の git の設定は比べない（人が同時にコミットすると変わる）。spec §6 の限界に書き、v0.6.0 に送った |
| L1 | 見直しの時期の送り先の版が無い | v0.3.0（無視されたテストの集合を基準に足すときに `baseline.toml` の形を変えるので、合わせる）。ロードマップにも書いた |
| L2 | §7 の JSON の例が実装とずれている | 3 回目（`9f319ac`）の評価の結果に合わせて直した（T10） |
| L3 | `build_env_vars` が消した変数も並べる | 子プロセスに渡した環境変数から取るようにした。消した `CARGO_REGISTRY_TOKEN` が並ばないことと、渡した `CARGO_INCREMENTAL` が並ぶことのテストを足した。spec §7 の文言も合わせた |
| L4 | `steps[].error` を伏せていない | ステップの `error` も伏せるようにした |
| L5 | クリーンビルドの計測中の `Ctrl+C` で使い捨ての target が残る | `try`/`finally` で消すようにし、中断のテストを足した。`prepare` の最中の `Ctrl+C` も終了コード 130 にし、CLI のテスト（`prepare` と `evaluate` の両方）を足した |
| L6 | §8 の限界の記述が足りない（正常終了の後に残った子孫、`.venv/Scripts` の `PATH`） | spec §8 に限界として書き、v0.7.0 に送った（ロードマップ） |
| L7 | `PATH` に見つからないツールの扱いが spec に無い | 名前のまま残して OS の探索に任せ、見つからなければそのステップが `error` になることを、決めること 2 の 8 に書いた |
| L8 | CRLF の一覧、読めないファイルの印、所要時間、終了コード 130 のテストが無い | `test_baseline.py`（LF と CRLF の両方）、`test_workspace.py`（読めないファイルは常に変更）、`test_process.py`（`seconds`）、`test_cli.py`（130 で結果を書かない）を足した |
| L9 | plan の本文の名前が実装とずれている | plan の「再レビューを受けた追加」に、本文の案と実装の名前の対応の表を置いた（本文は着手前の案として残す）。依存の図を直した |
| L10 | T10 と plan Step 10 の細目（ADR-003 の改訂の行の「§5」、G7 の出力先、README の `PYTHONPATH`、baseline.md の「現在地」） | ADR-003 の改訂の行を §2 と §5 に、G7 の行を `<target-dir>/wasm-pkg` に直した。plan Step 10 に README の `PYTHONPATH` と g4_gate_check.py を足し、baseline.md の注記の場所を「冒頭と §3」に直した |
| L11 | G4 の確認のスクリプトの保存、`--out` を毎回新しく、`uv run --locked`、ディスク使用の最大の測り方 | `docs/dele/measurements/scripts/g4_gate_check.py` に写した。検証コマンドを `uv run --locked` にし、`--out` をケースごとに分けた。ディスク使用の最大は、クリーンビルドの各回の容量の最大と、全ゲートの後の 2 つの target の容量の和の、大きいほうで見積もる（plan Step 9） |
| L12 | spec §5 に無い実装の規則（40 桁の 16 進数のコミット、テスト名の前後の空白） | spec §5 に足した |

### spec-reviewer（2026-12-11、完了の直前。HIGH 1、MED 5、LOW 14）

| ID | 指摘 | 対応 |
|---|---|---|
| HIGH-1 | T11 の `[x]` のうち、code-reviewer、作業用の場所の削除、完了報告がまだ済んでいない | この順に実際に行ってからコミットする。記録の表に「作業用の場所を消した後の C: の空き」の行を足した |
| MED-1 | 指標の基準値をどの実行から取るかが、spec §4・plan・計測記録・ADR-003 で違う | 「`9f319ac` を空の target から評価した 3 回目（out-3）」にそろえた |
| MED-2 | 結果の JSON のファイル名が plan と spec「変更するファイル」で古い | 実際の 4 つのファイル名（run1、run2、baseline、g4-gate-check）とスクリプト 2 つを書いた |
| MED-3 | 計測記録の「指標を合否に使う v0.4.0」は版が違う。ぶれの知見が持ち越しに無い | v0.6.0 に直し、ロードマップの v0.6.0 と spec「後のバージョン」に足した |
| MED-4 | (a) 評価ごとに一時ディレクトリを分ける案が DELE 側に無い (b) OS の分離がロードマップに無い | (a) spec「後のバージョン」とロードマップ v0.6.0 に足した (b) ロードマップ v0.9.0 の前提に書いた |
| MED-5 | `.claude/settings.local.json` が追跡されていて、ユーザー名を含むパスがある（v0.2.0 の範囲外） | 確かめた: push 済みの `origin/master` にも同じ内容（46 行）が入っている。履歴の扱いと追跡をやめるかは人の判断なので、完了報告で伝える |
| L1 | 計測記録の dirty は「`loop/` と `docs/dele/`」ではなく、すべて `loop/` | 直した |
| L2 | 「違いは driver.rs のテストの直しだけ」は `_at` の追加を含まず、`fav/` の中に限った話 | 計測記録と spec の両方で「`fav/` の中では `driver.rs` だけ（テストの直しと `_at`）」にした |
| L3 | G4 がメモリを使い果たすのは `599f477` で確かめたこと | spec 決めること 1 に「v110.0.1 はブートストラップの経路に触れないので、そのまま当てはまると見なす」を足した |
| L4 | 人への提案 5「v110.x の前に」は、v110.0.1 がすでに入っている | 「v110.1.0 の前に」にした |
| L5 | 人への提案 6 で比べる値の定義が違う | 319 MB は 1 ファイル、`test_binary_bytes` は 4 ファイルの合計（510.1 MB）と書いた |
| L6 | 人への提案の見出し「DELE の範囲の外」に、DELE 側で決めることが混ざる | 見出しを直した |
| L7 | v110.0.1 が master に無い | 人への提案 11 に足した |
| L8 | README の古い記述（G1〜G7 合格、計測記録の表、指標の基準値） | 直した |
| L9 | ADR-003 の改訂の日付、ロードマップの注記の日付 | 2026-12-11 の改訂を書き、注記の参照を直した |
| L10 | tasks のレビュー記録の古い記述（LOW-12、再レビュー L2） | 追記した |
| L11 | spec §2 の要約の出力例が古い値 | 3 回目の値にした |
| L12 | 空きの減り（10.4 GB）とディスク使用の最大（8.8 GB）の差 | 計測記録に書いた（差は評価の置き場の外。確かめていない） |
| L13 | `BASE` を移したのはユーザーの判断の帰結で、承認を求める範囲に入らないことが書かれていない | spec の完了条件の段落と計測記録 §5 に書いた |
| L14 | G4 のゲートの関数の確認の出力が残っていない | UTF-8 で実行し直し、`data/2026-12-11-g4-gate-check.txt` に残した |

### code-reviewer（2026-12-11、完了の直前。HIGH 0、MED 1、LOW 9。「コミットしてよい」）

レビューの中で `uv run --locked pytest`（通常と `-X warn_default_encoding`）が 324 件合格、basedpyright が 0 件であることも確かめた。
どの指摘も完了確認の評価（`target_fresh: true`、空の target）の結果には影響しないので、評価器のコードは直さず、送り先を決めた（評価し直しは無し）。

| 指摘 | 優先度 | 対応 |
|---|---|---|
| G5・G6 が、共有の target に前の評価で残った古い `fav.exe` で合格し得る（候補が `[[bin]]` の名前、`required-features`、`[build] target` を変えて、G1 が `<target>/fav/debug/fav.exe` を作らなくなった場合。`fav_exe_bytes` も古い値になる） | MED | v0.3.0 の最初に直す（G1 の前に `fav.exe` を消し、G1 の後に無ければ G5・G6 を不合格に）。候補を自動で評価する v0.6.0 より前。ロードマップ v0.3.0 に書いた |
| 評価器の想定外の例外（ログを開けない、result.json を書けない）が終了コード 1（`fail`）になり、`error`（3）と区別できない。result.json を書く間の Ctrl+C | LOW | v0.3.0 |
| G8 は、同じ大きさで書き換えて mtime を戻した、追跡中で変更の無かったファイルを見落とす（Windows の git） | LOW | spec §6 の限界に書いた。v0.6.0（index の写しで `--really-refresh`） |
| 環境変数を消す一覧に漏れ（`*_PAT`、`*_APIKEY`、`*PASSPHRASE`、資格情報を含む `*_URL` など）。spec どおりの実装 | LOW | v0.7.0（許す一覧の方式に移る） |
| 前提のゲートが `known_failure` だと、後のゲートの `skipped` が判定 `pass` に紛れる（基準は人が変えるので、いまは起きない） | LOW | v0.3.0 |
| G3 の読み取り: `--target-dir` に括弧があると見出しを数えない（偽の不合格）。見出しがあって要約の行が 0 行のときは `error` になる | LOW | v0.3.0 |
| G8 の許す範囲が広い（`fav/tmp/**` が追跡中のテストの入力の削除まで許す。WASM の `Cargo.lock` の削除も許す） | LOW | v0.3.0（追跡中のファイルは ` M` だけを許す） |
| 前のスナップショットを取る順序とコメントがずれている（読むだけの git なので害は無い） | LOW | v0.3.0 |
| `test_binary_bytes` が全件見つからないと `null` になり、件数が消える | LOW | v0.3.0（古い `fav.exe` の修正と合わせる） |
| `.bat`・`.cmd` に解決されたツールへの引数が cmd.exe を通る（入力は利用者が指定するもの。手元の解決先は `.EXE`） | LOW | v0.7.0 |
| テスト: 信頼境界のプロセス内の試験の一部はほぼ自明、`taskkill` の絶対パスの試験は実装をなぞるだけ。振る舞いのテストが無いもの（G3 の `--list` の失敗、G5・G6 の `fav.exe` が無いとき、G8 の前のスナップショットの失敗、`hooks/` と `config` の書き換え） | LOW | v0.3.0（足すのは振る舞いを確かめるものだけ） |

2026-12-15 追記: 送り先を v0.3.0 にしたものは、ユーザーの判断で v0.3.0 とは別に v0.2.1 で直す（[v0.2.1 の spec](../v0.2.1/spec.md)）。

確かめた結果、問題が無かった点: G3〜G5・G8 の判定の順序と規則、信頼境界（基準の読み込み、候補の検証、重なりの検査、評価器が書き込む場所）、
子プロセス（ログ、時間切れと Ctrl+C、`taskkill` の絶対パス）、Windows のパス（大文字と小文字、ジャンクション、`\\?\`、ドライブ文字）。
