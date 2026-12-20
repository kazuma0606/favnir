# DELE v0.4.0 Plan — 状態ストア

Date: 2026-12-18

spec の決めること 1〜8 を、新しいパッケージ `loop/src/dele/state/` と `dele state` のコマンドで実装する。
**ADR-005 の承認の前に実装を始めない。**

## 実装順序

下の部品から順に作り、それぞれの段で、その段のテストのファイルを足して通してから次に進む。

### Step 0: 型チェックの下調べ

- `import _winapi`（試験でジャンクションを作る）と、`st_reparse_tag`・`st_nlink`・`msvcrt.locking`・`fcntl.flock` を `sys.platform` で分けた書き方が、basedpyright の strict で通るかを小さなファイルで確かめる（確かめたファイルは残さない）

### Step 1: `model.py`（決めること 2）

- 列挙型（`RunState`、`TaskState`、`AttemptState`、`StepState`、`StepKind`、`StopReason`、`FailReason`、`AbortReason`、`EventKind`）
- `ArtifactRef`、`Event`、`StoredEvent`（凍結した dataclass）。ID の形（接頭辞、正規表現）、`new_id(prefix)`
- 中身の形の確かめ（種類ごとの必須と任意の項目、型、`bool` を整数とみなさない、対になっていないサロゲート、`key` の制御文字、長さ、JSON の値の範囲、入れ子 32 段、正規化した JSON で 64 KiB）と、正規化した JSON（`canonical_json`）
- step の `summary`（`precheck` と `evaluate`）。`validate_event(event, *, rules)` の 2 つの水準（追記は `RULES` まで、当て直しは形だけ）
- `precheck_summary(report)`（制御文字を逃がす、切り詰める、20 件と総数、却下の規則）
- 誤りの型: `EventError`、`TransitionError`（当たった前提を `rule` に持つ）、`DuplicateTaskKey`、`EventConflict`
- テスト: `test_state_model.py` のうち、中身の形・`summary`・`precheck_summary`・正規化した JSON

### Step 2: `machine.py`（決めること 2）

- 記録の型（`RunRecord`、`TaskRecord`、`AttemptRecord`、`StepRecord`、`NoteRecord`。凍結した dataclass。回数を含む）と `StateModel`（記録の辞書、最後の `seq`）
- `event_id_for(model, kind, ids)`、`make_event(...)`
- `plan(model, event) -> Changes`: ADR-005 §3 の表の前提を確かめ、変わる記録を返す（モデルは変えない）。親子の関係、PoC の制約（`running` の run は 1 つ、`in_progress` の task は 1 つ）、
  作業の順の前提の 4 つ（`step.started`。表の前提の後に 1 → 4 → 2 → 3 の順に確かめ、当たった前提を `rule` に入れる）、合格の条件（`commit` が `succeeded`）、閉じ方の前提（`attempt.finished`。`close-commit`・`close-failed`・`close-passed` の順）、`open-step`、最後の attempt が `passed` なら `attempt.started`・`task.escalated` を通さない、`task.passed` に要る最後の `passed` の attempt、同じ `key` の `DuplicateTaskKey`
- `commit(model, changes, seq)`: モデルの辞書をその場で書き換える
- `replay(events) -> StateModel`（形だけの確かめと `event_id` の決まりを含む）、`notes_for_run(model, run_id, *, accepted_only=False)`、`task_by_key(model, run_id, key)`
- `loop/tests/state_gen.py`: 乱数の種と今の状態から、次の正しいイベントを作る生成器。(a) 開き直した直後の後始末（再開の手順どおり `passed`・`failed`・`aborted`。開いたままの `commit` は、コミットがあると確かめた形の `succeeded`、取り消した形の `failed`・`error`、無いと確かめた形の `abandoned`。列の途中でも呼べる）と、
  (b) その後の通常の流れ（`step.finished` の 3 つの結果、`precheck` の `summary` と成果物、合格・不合格・中断、制御側が止めた形（後片づけの後に、再開のときと同じ分かれ。`commit` は途中で止めない）、escalate と reopen、run の停止・再開・完了）の 2 つの段
- テスト: `test_state_model.py` の残り（前提の表、作業の順の前提（最初に当たった前提の `rule` を確かめる）、合格の条件と閉じ方の前提、最後の attempt が `passed` の task、再開の手順の並び（`error` の後に止まったもの、取り消した `commit` を含む）、`event_id`、`DuplicateTaskKey`、生成器の列に 14 の種類が出ること）

### Step 3: `config.py`・`paths.py`、`location.py` と `lock.py`（決めること 1・5。DB を除く）

- `paths.py` にリンクをたどらずに絶対パスにする関数を足し、`resolve_path_arg` はそれを正規化したものを返す。`Config.state_dir_given` を足す（既存の `test_config.py`・`test_paths.py` が通ることも確かめる）
- `StateContext`（環境変数、ホーム、時計）と `default_state_context()`
- `check_location(config, context)`: 規則 1〜5（規則 4 は `state_dir_given`、ほかは `state_dir`）とリンクの判定
- 目印の読み書き（`.dele-state.tmp` を消してから `"xb"`、`fsync`、`os.replace`、`PermissionError` のやり直し）と `path` の確かめ、
  `check_entries`（項目ごとの `os.lstat` で種類、リンク、`st_nlink`、`lock` の 0 バイト。`DirEntry.stat()` は使わない）、中身が使い始めてよい形かの確かめ、`open_location`（規則 → 有無 → 項目 → 目印の順）
- `WriterLock`（`seek` してから `msvcrt.locking` / `fcntl.flock`。つかめなければ `StateBusy`）
- テスト: `test_config.py`・`test_paths.py` の追加、`test_state_location.py` のうち DB の要らないもの（規則、ジャンクション、ハードリンク、目印、中身）、`test_state_lock.py`

### Step 4: `artifacts.py`（決めること 4）

- `ArtifactStore(location)`: `put_bytes`、`put_file`、`path_of(sha256)`、`check(ref)`（有無と大きさ）、`verify_file(ref)`（通常のファイル、SHA-256）
- 書きかけの作り方、`sha256/<先頭 2 文字>/` の作成と確かめ、置き先の扱い（無い、合う、壊れている、リンク）、`PermissionError` のやり直し、例外のときの片づけ、上限（差し替えられる定数）、`name` の形
- テスト: `test_state_artifacts.py`

### Step 5: `store.py`（決めること 3・8 の差し込み口）

- 接続（`Path.as_uri()` と `mode=rwc`・`rw`・`ro`、`autocommit=True`、`PRAGMA`、必ず閉じる）と、開いたときに確かめる順（ファイルの有無 → 表の有無 → `journal_mode` → `format` → 目印）
- DDL（`STRICT`）と `meta` を 1 つのトランザクションで作る `create_schema`
- `StateWriter.open(location, context, hooks=None)`: ロック、確かめ、当て直し。`append(event) -> AppendResult`（手順 1〜9、`WriterBroken`）、`artifacts`（`ArtifactStore`）
- `WriterHooks`（`after_artifact_tmp`・`after_artifact_placed`・`before_commit`。試験のためだけ）
- `read_state(location)`、`verify(location) -> VerifyReport`（6 つの確かめ）
- テスト: `test_state_store.py`

### Step 6: `init.py`、`run.py` と `cli.py`（決めること 1 の `init` の手順と決めること 7）

- `init.py` の `init_store`: 手順 1〜9 を、`location.py`（Step 3）と `store.create_schema`（Step 5）をつないで組み立てる（`after_mkdir` を含む）
- `run.py`: `state_init`、`state_show`（要約と `dele.state.show/1`）、`state_verify` と表示（制御文字を逃がす）
- `cli.py` に `state` のコマンドとサブコマンド（`init`、`show`、`verify`）を足す。`ConfigError` は 2、`StateBusy`・`StateCorrupt`・`WriterBroken`・`OSError`・`sqlite3.Error` は 3、`verify` の食い違いは 1、
  `Ctrl+C` は 130、想定外の例外は 3。`init`・`verify` は (A) と (B) を分ける
- テスト: `test_state_location.py` の残り（`init` の手順、`after_mkdir`、途中で止まった `init`、作成が途中のメッセージ、パスの文字）、`test_state_cli.py`

### Step 7: 強制終了の試験（決めること 8）

- `loop/tests/state_child.py`: 引数で、止める所（差し込み口の名前）か「続けて追記」を受け取る。最初に `pid`、当て直した後に `ready` を書き、毎行 `flush=True`。
  止める所では名前を書いて待ち、続けて追記では `COMMIT` してモデルに当てるたびに `seq` を書く。60 秒で自分で終わる
- `test_state_crash.py`: 子を `Popen[bytes]`（ほかの OS は `start_new_session=True`）で起動し、出力を読んでから `kill_tree` で止める。
  標準出力を EOF まで読み切り、改行で終わらない最後の行を捨て、ロックを 10 秒までやり直して取る。回ごとの判定（`B`・`L`、失ったイベント、`verify`）をする

### Step 8: テストの見直し

- spec §テストの項目が、Step 1〜7 で足したテストのどこかにあることを照らし合わせ、抜けを足す
- ジャンクションの試験は Windows だけ（ほかは skip）。シンボリックリンクは作れる環境でだけ確かめる（作れなければ skip。skip の数と理由を記録する）
- 2026-12-20 の承認により、Linux の全検証を完了判定に使い、Windows 実機でのジャンクションの確認を持ち越す。Windows 向けの型チェックも行う

### Step 9: バージョンと `loop/` の文書

- `loop/pyproject.toml` と `loop/uv.lock` を 0.4.0、`test_cli.py` の版の期待
- `loop/README.md`（`dele state` のコマンド、置き場の形、終了コード）、`loop/CHANGELOG.md`（`[0.4.0]`）

### Step 10: 型チェック、テスト、計測

- `uv run basedpyright`、`uv run pytest`、`uv run python -X warn_default_encoding -m pytest`、`uv sync --locked`、`dele --version`
- `docs/dele/measurements/scripts/state_kill_test.py` を書き（子は `loop/tests/state_child.py`）、`$LOCALAPPDATA/dele-v040/store` で同じ置き場を 200 回（20 回は起動中、180 回は `ready` の後に止める）。
  出力を `docs/dele/measurements/data/` に置き（パスは伏せる）、計測記録を書く。終わったら置き場を消す

### Step 11: 文書（完了時。spec §完了条件の文書の更新）

- ADR-005 の状態（承認の日付）、ADR-001（決定 9 の対策を v0.4.0 で入れた、未決定事項の状態機械などは ADR-005 へ、Checkpoint のスキーマは一部）、ADR-003 §7（印を残す場所は ADR-005 §7）
- ロードマップの v0.4.0 の状態と結果、v0.8.0 の依存に v0.7.0 を足す（ADR-005 の影響。版の表と v0.8.0 の節の両方）、`docs/dele/README.md` の現在地と計測記録の表

### 最終確認と tasks.md の更新

- `git diff --name-only de9bb89` と `git status --short --untracked-files=all` に、`loop/` と `docs/dele/` のほかは `.claude/settings.local.json` だけ
- tasks.md を COMPLETE にして記録の表を埋め、code-reviewer に回す。指摘を直して記録する

## 注意

- 試験で強制終了するのは、試験が起動した子プロセスとその子孫だけ
- 既定の置き場（`%LOCALAPPDATA%\dele`）は作らない
- テストで環境変数を変えるときは `monkeypatch` を使い、プロセスのカレントディレクトリは変えない。一時ファイルは pytest の `tmp_path`
- SQLite の接続とファイルは必ず閉じる（`contextlib.closing`、`with open(...)`）。閉じ忘れは `ResourceWarning` で試験が落ち、Windows ではジャンクションへのすり替えや片づけが失敗する
- 強制終了の試験と計測は、ほかの `cargo test` や評価と同時に動かさない（時間の計測がぶれる）
