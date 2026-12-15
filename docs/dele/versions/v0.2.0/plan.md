# DELE v0.2.0 Plan — 評価器

---

## 実装順序

> tasks.md との対応: Step 1 = T1、Step 2 = T2、…、Step 10 = T10
> （T0: 事前確認、T11: 最終確認と tasks.md の更新は tasks.md 固有のため Step には含めない）

依存の向き:

```
cli.py → config.py → paths.py → errors.py
cli.py → evaluator.run → gates.py → process.py, parsing.py, workspace.py, model.py, environ.py
                       → metrics.py → gates.py（Session）、process.py
                       → baseline.py → paths.py
evaluator.* → textio.py（child_env）
```

`evaluator` の中から `cli.py` と `config.py` には依存しない（状態の置き場とは独立）。
型チェック（`uv run basedpyright`）は各 Step の終わりに回し、strict の指摘を溜めない。

### spec-reviewer の指摘を受けた追加（2026-12-10。Step 1〜7 の実装の後に反映）

下の各 Step の記述に、次を足す（詳細は spec、指摘と対応は tasks.md のレビュー記録）。

- Step 1: `find_git_dirs` は `.git` が無ければ空を返す（v0.1.0 のテストのため）。評価器のチェックアウトに `.git` が無いときは `evaluator_at` が `ConfigError`。
  `paths.is_within`（一方向の包含）を足す
- Step 2: `cargo_test_binaries`（`Running` と `Doc-tests` の見出しの数と実行ファイルの名前）、`fav_check_output`（エラーコード、要約の行、コードの無いエラー）。
  名前は pytest に集められないよう `test_` で始めない
- Step 3: 終了は 0.5 秒の間隔で繰り返し待つ。`taskkill` は絶対パス。`Redactor` は `/` 区切りの形も置き換える
- Step 5: 候補に対する git に `--no-optional-locks` と `GIT_COMMON_DIR`。`CandidateGit` に `common_dir` を足す。
  スナップショットに git のメタデータのハッシュ、読めないファイルの印
- Step 6: `environ.py`（環境変数を絞る、ツールを PATH の絶対パスの項目から探す）。G3 の見出しと要約の行の数の比較、G4 の `--include-ignored` と合計の確認、
  G5 の要約の行の確認。`prepare` でカレントディレクトリとツールの場所を確かめる。前のスナップショットを最初に取る。
  指標に `test_binary_bytes`、`target_bytes_start`、`target_fresh`。結果の文字列（`paths` 以外）をすべて伏せる。`unverified_gates`
- Step 7: 要約に「未検証: G4（既知の失敗）」
- テスト: `test_environ.py` を足し、spec §10 の表のとおりに各テストを足す。偽のツールに `write_paths`、`commands`、`binary_bytes`、`probe_env`

### 再レビュー（2026-12-10）を受けた追加と、下の本文と実装の違い

再レビューの指摘（tasks.md のレビュー記録）で、次を足した。

- Step 6: `build_env_vars` は子プロセスに渡した環境変数から取る。ステップの `error` も伏せる。クリーンビルドの target は中断されても消す
- Step 7: `prepare` の最中の `Ctrl+C` も終了コード 130 にする
- Step 9: 指標の基準値は `target_fresh` の実行から取る。評価し直すときは worktree を同じパスで作り直す。G4 の確認のスクリプトを計測記録の置き場に写す

下の各 Step の本文は着手前の案のままで、実装では次の名前と形になった（本文は書き換えない）。

| Step | 本文の案 | 実装 |
|---|---|---|
| 2 | `test_totals`、`test_names`、`test_ok` | `cargo_test_totals`、`listed_test_names`、`has_passed`（pytest に集められないよう `test_` で始めない） |
| 3 | `run_step(name, argv, *, cwd, env, log_path, timeout, redact)` | ログのファイル名を決める `log_name` が増えた |
| 5 | `Candidate.dot_git_bytes`、`take_snapshot(candidate_git, candidate)`、`evaluator_state(evaluator, baseline)` | `Candidate.dot_git`、`take_snapshot(git)`、`evaluator_state(evaluator, *, watched, git, env)` |
| 5 | `conftest.py` に git の補助 | `tests/support.py`（`pythonpath` に `tests` を入れて共有する。`conftest.py` はフィクスチャだけ） |
| 6 | `Tools` は `cargo`、`wasm_pack`、`git`、`fav`。`EvalRequest` に `gates` | `Tools` に `rustc` が増えた。`EvalRequest` に、選んだゲート（`requested`）と G1 を足した後のゲートの両方を持つ |
| 6 | 偽のツールは `fake_cargo.py`、`fake_fav.py`、`fake_wasm_pack.py` の 3 本 | `tests/fakes/fake_tool.py` の 1 本（2 つ目の引数がツールの名前） |

### Step 1: `errors.py`、`paths.py`、`config.py` の変更

- `ConfigError` を `errors.py` に移し、`config.py` からも同じ名前で import できるようにする（v0.1.0 のテストが `dele.config.ConfigError` を使う）
- `config.py` のパスの補助関数を `paths.py` に公開関数として移す。名前の案:
  `resolve_path_arg(raw, *, base, home, what)`（旧 `_absolute`）、`normalize(path, *, what)`、`check_drive_letter(path, *, what)`、
  `overlaps(a, b)`、`find_repo_root(start)`、`find_git_dirs(repo_root)`。`config.py` は `find_repo_root` を再び公開する（v0.1.0 のテストが使う）
- `find_git_dirs`: `.git` がディレクトリならそれを返す。ファイルなら `gitdir: <path>` を読み（相対パスは `.git` のあるディレクトリが基準）、
  その先の `commondir`（相対パスは git ディレクトリが基準。無ければ git ディレクトリ自身）を返す。重複は除く
- `resolve_config`: `repo_root` があれば `find_git_dirs` を呼び、重なりの確認の相手（守る対象）にする。`Config.git_dirs` を足す
- `load_config`: `find_repo_root` が `None` なら `ConfigError`
- `cli.py` の `config show` に `git_dirs` を足す。`pyproject.toml` のバージョンを `0.2.0` にし、`uv lock` で `uv.lock` を更新する
- v0.1.0 のテストを直す（バージョン、`config show` のキー）。`test_config.py` に git ディレクトリの重なりとチェックアウトが見つからない場合、
  `test_paths.py` に `find_git_dirs` の形の誤りを足す（git を使わずに `.git` ファイルと `commondir` を自分で置いて作る）

### Step 2: `evaluator/model.py` と `evaluator/parsing.py`

- `model.py`: `GateId`（`StrEnum`、G1〜G8）、`GateStatus`（`pass`、`fail`、`error`、`skipped`、`known_failure`）、`Verdict`、
  `StepResult`、`GateResult`、`MetricSamples`、`EvalResult` などの frozen dataclass と、JSON 用の `dict` への変換。
  判定（`verdict`）と `complete` の計算は純粋関数にする
- `parsing.py`（純粋関数。入力は `str`）:
  - `test_totals(text)`: `test result: (ok|FAILED)\. N passed; N failed; N ignored; N measured; N filtered out` の行の合計と行数
  - `test_names(text)`: `: test` と `: bench` で終わる行から名前の集合
  - `test_ok(text, name)`: `test <name> ... ok` の行があるか
  - `error_codes(text)`: 行頭の `error[Exxxx]` をコードごとに数える
  - `fav_test_totals(text)`: `fav test` の `test result: ok. N passed; N failed` の合計
- `test_parsing.py`: ベースライン計測のログの形（`docs/dele/measurements/` には無いので、形を写した短い文字列）で確かめる

### Step 3: `evaluator/process.py`

- `run_step(name, argv, *, cwd, env, log_path, timeout, redact) -> StepResult`
  - `Popen(argv, cwd=cwd, env=env, stdin=DEVNULL, stdout=<ログ>, stderr=STDOUT)`。POSIX では `start_new_session=True`
  - `wait(timeout)` が `TimeoutExpired` なら `kill_tree()` してから待ち、`timed_out=True`
  - `KeyboardInterrupt` も `kill_tree()` してから再び送出する
  - `OSError`（ツールが無いなど）は `error` に文言を入れ、`exit_code=None`
- `kill_tree(proc)`: Windows は `taskkill /F /T /PID <pid>`（終了コードと出力は捨てる）の後に `proc.kill()`、POSIX は `os.killpg(pid, SIGKILL)`
- `Redactor`: 絶対パス → `<candidate>` などの置き換え（長いものから）。argv と cwd の表示に使う
- `capture(argv, *, cwd, env, timeout) -> str | None`: ツールのバージョンなど短い出力を UTF-8 で読む（失敗は `None`）
- `test_process.py`: 子が孫（ファイルに書き続ける Python）を起こして眠る。時間切れの後、孫のファイルが伸びないことで止まったと確かめる

### Step 4: `evaluator/baseline.toml` と `evaluator/baseline.py`

- `Baseline`（frozen）: `name`、`commit`、`test_names`（`frozenset[str]`）、`test_names_path`、`known_failures`（`Mapping[GateId, str]`）、
  `g5_known_errors`（`Mapping[str, int]`）、`g8_generated`、`g8_known_issues`
- `load_baseline(evaluator_root, *, toml_text=None) -> Baseline`: 省略時は `importlib.resources.files("dele.evaluator") / "baseline.toml"` を読む。
  spec §5 の規則で検証し、誤りは `ConfigError`
- テスト名の一覧のパスは、`evaluator_root` からの相対パスを正規化し、`evaluator_root` の中にあることを確かめてから読む
- `test_baseline.py`: 同梱のものが読めること（件数 4,643、`importlib.resources` の場所が評価器のチェックアウトの中）と、各誤り

### Step 5: `evaluator/workspace.py`

- `Evaluator`（frozen）: `root`、`git_dirs`（`find_git_dirs` の結果）、`common_dir`
- `locate_evaluator() -> Evaluator`: `dele` パッケージの位置から `find_repo_root`。見つからなければ `ConfigError`
- `Candidate`（frozen）: `root`、`git_dir`、`dot_git_bytes`
- `validate_candidate(path, evaluator) -> Candidate`: spec 決めること 2 の 2 の 4 条件と、守る対象との重なり。git は起動しない
- `CandidateGit`: `git --git-dir=... --work-tree=...` を組み立てて実行する。`head()`、`status_entries()`
- `Snapshot`（frozen）と `take_snapshot(candidate_git, candidate) -> Snapshot`、`compare(before, after, generated, known_issues) -> HygieneReport`
- `evaluator_state(evaluator, baseline) -> (commit, dirty)`: 評価器のチェックアウトで `git rev-parse HEAD` と、`loop` と基準の一覧の `git status`
- `conftest.py`: `git_repo`（一時ディレクトリに `git init`、ファイルを置いてコミット）と `linked_worktree` の補助。
  `GIT_CONFIG_GLOBAL`（空のファイル）、`GIT_CONFIG_NOSYSTEM=1`、作者名とメールを環境変数で渡す
- `test_workspace.py`: spec §10 の表の行

### Step 6: `evaluator/gates.py`、`evaluator/metrics.py`、`evaluator/run.py`、偽のツール

- `Tools`（frozen）: `cargo`、`wasm_pack`、`git`（argv の先頭）、`fav`（`None` なら `<target>/fav/debug/fav.exe`）
- `EvalRequest`（frozen）: `candidate`、`target_root`、`out_dir`、`gates`、`clean_builds`、`rebuilds`、`timeout`
- `EvalContext`（frozen）: `evaluator`、`baseline`、`tools`、`env`（引き継ぐ環境変数）、`platform`、`cwd`、`home`
- `prepare(raw 引数, context) -> EvalRequest`: パスの検証（spec §2）、`--out` の作成、`--target-dir` の作成
- `evaluate(request, context) -> EvalResult`: spec §3・§4 の順序。各ゲートは `GateResult` を返す関数。ゲートの関数の中の例外は `error` にする
- `metrics.py`: `dir_size`（`os.walk`、リンクはたどらない）、`count_packages`、`free_bytes`、クリーンビルド（作る → ビルド → 容量 → `shutil.rmtree`）、再ビルド
- `write_result(result, out_dir)`: `result.json`（UTF-8、`ensure_ascii=False`、インデント 2）
- `tests/fakes/fake_cargo.py`、`fake_fav.py`、`fake_wasm_pack.py`: 1 つ目の引数にシナリオの JSON のパスを受け取り、残りの引数で振る舞いを選ぶ。
  呼ばれた引数を `calls.jsonl` に追記する（既知の失敗が呼ばれないことの確認用）
- `test_evaluate.py`: spec §10 の表の行

### Step 7: `cli.py` の `eval` と信頼境界のテスト

- `main(argv=None, *, eval_context=None) -> int`。`eval_context` が `None` なら実際の値で組み立てる（`locate_evaluator`、`load_baseline`、`Tools()`、`os.environ` など）
- 要約の出力（spec §2）と `--json`。終了コード 0・1・2・3。`KeyboardInterrupt` は 130
- `test_cli.py`、`test_trust_boundary.py`: spec §10 の表の行

### Step 8: 型チェックとテストの実行

```bash
cd loop
uv run basedpyright
uv run pytest
uv run python -X warn_default_encoding -m pytest
uv run dele --version          # dele 0.2.0
uv run dele eval --help
```

### Step 9: 完了確認の評価（基準コミット）

1. 両方の Ollama の `/api/ps` が空であることを確かめる。C: の空きを記録する
2. `git -c core.autocrlf=false worktree add --detach "$W\wt" 9f319ac677a9ea53a168f9972d7a78571986d230`（Git Bash。spec の検証コマンド。
   基準コミットは 2026-12-11 に `599f477` から favnir v110.0.1 の `9f319ac` に取り直した。`baseline.toml` とそのテストも合わせて直す）
3. `uv run --locked --project loop dele eval --candidate ... --target-dir ... --out ...\out-3 --clean-builds 3 --rebuilds 3`（カレントはリポジトリのルート。
   `out-1` と `out-2` は `599f477` の評価。
   ディスクの使用の最大は、クリーンビルドの各回の容量の最大と、全ゲートの後の `target_bytes` と `wasm_target_bytes` の和の、大きいほうで見積もる）
4. spec の完了条件の各項目を result.json で確かめる。テスト名の一覧は基準のファイルと完全一致（Python の集合で比べる。基準の一覧は作業ツリーでは CRLF）
5. 候補の中に `fav/target/` と `crates/favnir-wasm/target/` が無いことを確かめる
6. G4 のゲートの関数を、本物の cargo で動かす（`docs/dele/measurements/scripts/g4_gate_check.py`。`gates.BOOTSTRAP_TEST` と `BOOTSTRAP_ARGS` を差し替え、
   G4 を既知の失敗にしない基準の文字列で `evaluate` を `--gate G4` 相当で呼ぶ。spec の完了条件の 3 通り。ケースごとに新しい `--out`）
7. 食い違いがあれば spec の「完了確認の結果が基準と食い違ったとき」の手順で扱う
8. レビューの対応で評価の手順やゲートの判定を変えたら、同じ作業用の場所（target を使い回す）で評価し直す。
   その前に worktree を同じパスで作り直す（`git worktree remove --force` の後に `git worktree add --detach`。前の評価で書き換わった `fav/tmp` と
   `Cargo.lock` を戻すため。同じパスなら cargo の指紋は変わらない）。`--out` は毎回新しくする。
   指標の基準値は、基準コミット `9f319ac` を空の target から評価した 3 回目（out-3）から取る（spec §4）。ゲートの結果は最後の実行から取り、両方を残して計測記録に書く
9. 結果を、`paths` を伏せて `docs/dele/measurements/data/` に置く（out-1 は `2026-12-10-evaluator-run1.json`、out-2 は `2026-12-11-evaluator-run2.json`、
   out-3 は `2026-12-11-evaluator-baseline.json`。評価し直したら、その結果も別の名前で置く）
10. 作業用の場所は、コードレビューの対応が終わるまで残す。消すのは T11 の最後（`git worktree remove --force`、作業用の場所を消し、
    `git worktree list` が 1 行だけであることと、作業用の場所が無いことを確かめ、空きの数値を記録する）

### Step 10: 文書

- `docs/dele/measurements/2026-12-10-evaluator-baseline.md`: G4 の確認（2 通りの実行と結果、ログの要約。パスは伏せる）、評価器による基準コミットの評価の結果、
  2026-12-09 との違い（target の置き場、G4）、G4 のゲートの関数の手作業の確認
- `docs/dele/measurements/scripts/watch_g4.ps1` と `g4_gate_check.py`: G4 の確認に使った監視のスクリプトと、G4 のゲートの関数の確認のスクリプト（スクラッチパッドから写す。パスは伏せる）
- `docs/dele/measurements/2026-12-09-baseline.md`: 冒頭と §3 の G4 の行に、訂正の注記（日付つき。元の記述は消さない）
- `docs/dele/adr/003-evaluator-trust-boundary.md`: §2 に v0.2.0 の規則（決めること 2。環境変数とツールの場所を含む）、§4 の G4 のコマンドと G3 の `--no-fail-fast`・見出しの数、
  G5 の要約の行、既知の失敗に G4、§3 の表に基準のテスト名の一覧（保護パスの候補。v0.3.0 で確定）、
  未決定事項（I-1 の修正、メモリの上限、`#[ignore]` の追加、`.fav` のテストの削除、OS の分離）
- ロードマップ: v0.2.0 を完了にし、完了条件と「G1〜G8 を個別に実行できる」に G4 の例外を注記する。
  v0.3.0、v0.5.0、v0.6.0（評価器の固定）、v0.7.0 に spec「後のバージョンで扱う境界」の項目を足す
- `docs/dele/README.md`: 現在地（v0.2.0 完了、G4 の発見）
- `loop/README.md`: `dele eval` の使い方、起動はコンソールスクリプトからという注意（`PYTHONPATH` を設定しないことを含む）、G4 を手で実行しない注意
- `loop/CHANGELOG.md`: `[0.2.0] — <実装を終えた日>`

### 最終確認（T11）

spec の「検証コマンド」を上から実行する。favnir の CI と同じチェックは、`fav/` を変更しないので対象外。

その後、プロジェクトの規則どおり「テスト全通過 → tasks.md を COMPLETE（T0 を含む全チェックボックスを `[x]`）→ code-reviewer → 指摘と対応を tasks.md に記録」の順に進める。
完了条件の読み替え（spec の完了条件の表と、承認を求める範囲の 2 つ）は人の承認を要するので、完了報告で確認を求める。
承認までは tasks.md の状態を「COMPLETE（完了条件の読み替えは人の承認待ち）」とし、ロードマップと README も「承認待ち」と書く。
退けられたときの扱いは spec の完了条件に書いた。作業用の場所は、レビューの対応と評価し直しが終わってから消す。
