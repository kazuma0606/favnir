# DELE v0.4.0 — 状態ストア

Date: 2026-12-18
Status: 完了（2026-12-20。Windows 実機での確認は持ち越し）

**前提**: DELE v0.3.1 完了（`de9bb89`）
**対象マイルストーン**: DELE v1.0.0 — Walking Skeleton
**依存関係**: v0.1.0、[ADR-005](../../adr/005-state-store.md)（2026-12-20 承認）
**ブランチ**: `exp/dele`
**ロードマップ**: [roadmap-dele-v0.1-v1.0.md](../../roadmap/roadmap-dele-v0.1-v1.0.md) の v0.4.0

---

## 背景

ループの司令塔は決定的な状態機械にし、止まっても最後に確定したところから再開できるようにする（ADR-001、構想書 §5.1）。
ロードマップの v0.4.0 は、その土台として次を求めている。

- 状態の置き場を dele 自身が作り、新規・空・目印のファイルがあるときだけ使う。ジャンクションとシンボリックリンク、ドライブのルート、ホーム、`LOCALAPPDATA` そのものは拒否し、作った後で重なりを確かめ直す（v0.1.0 の spec「後のバージョンで扱う境界」）
- SQLite（WAL）に run / task / attempt / event を記録する。状態は列挙型で、状態の遷移はイベントの追記で表す
- run / task / attempt / event の ID で冪等にする（構想書 §5.1）
- 成果物はハッシュ付きで先に保存し、その後に DB のトランザクションで参照を確定する
- v0.3.1 からの持ち越し: 事前検査の印（`note`）を残す場所（マージの時に人がまとめて見るため。ADR-003 §7）

設計の決定（状態機械、イベントの形、永続化の順序、冪等性、書き手の数、置き場の守り、Checkpoint との対応）は ADR-005 に書いた。本 spec は、それをどうコードにするかを決める。

本版が作るのは、記録と読み出しの部品と、置き場を作る・見る・確かめるコマンドまで。worktree・Worker・事前検査・評価を step として流すのは v0.5.0・v0.6.0。
本版の時点では、run や task を作るのはテストと計測のスクリプトだけ。

---

## 人の承認を求める範囲

実装前の 2026-12-20 に ADR-005 の決定（§1〜§9）の承認を得た（ADR-003 §7 の「版ごとの設計判断」）。後の版にも関わる承認範囲を以下に記す。

1. **記録の形**: イベントを正とし、run・task・attempt・step・印の表はその写しにする。版を上げるのは前提・必須の項目・意味を変えるとき、消すとき、中身の上限を下げるとき、表の形を変えるときだけで、PoC の間は移行を作らず置き場を作り直す（§2・§8）
2. **状態機械**: 対象と状態、`failed`（規定回数に数える）と `aborted`（数えない）の理由の分け方、
   1 つの attempt は 1 つの候補を 1 回だけ試す（やり直しは新しい attempt。同じ attempt の中で通るまで評価し直さない。作業ツリーは attempt ごとに作る前提で、使い回すなら v0.5.0 で決め直す）、
   それを守る作業の順の前提（作業の step（`cleanup`・`report` のほか）が `succeeded` 以外で終われば後は後片づけだけ、`evaluate` は 1 つだけで直前が通過した `precheck`、`commit` は通過した `evaluate` の直後だけ、`evaluate` の後は `commit` と後片づけだけ、`commit` の後は後片づけだけ）、
   合格の条件（`commit` の step が `succeeded`）、閉じ方の前提（コミットまで成功すれば `passed` だけ、作業の step に `failed` があれば `failed` だけ）、
   何も変えない候補は変化が無いと分かった step を `failed` で閉じること、`abandoned` は終わりを確かめられなかった step と制御側が途中で止めた step に使うこと（`commit` は、コミットが無いと確かめられたときだけ）、
   評価の前の用意のうち外に作用するものは事前検査より前に、読むだけの確かめは `evaluate` の step の中に置くこと、候補が原因かどうかは step の `summary` と成果物だけから、止まらなかったとき・制御側が止めるとき・再開のときで同じ関数で決めること（返すのは `failed`（`candidate_error`）・`aborted`（`environment`・`limit`）。`candidate_error` は `precheck`・`evaluate` の `error` だけ。v0.7.0 で `timeout` を `aborted` の側へ移すなら `aborted`（`timeout`）を足し、版は上げない）、
   `precheck` と `evaluate` の step の状態は道具の判定のままで、候補が原因かどうかは attempt の理由で持つこと、
   作業の順の前提を変えるとき（評価の後や事前検査と評価の間に step を置く、評価のやり直しを許す、コミットを 2 つにする）は版が上がること、tasks.md のチェックの入れ方は v0.6.0 で決めること、
   最後の attempt が `passed` なら、新しい attempt も人の判断待ちも始められないこと、
   `interrupted` は数えないので、続けて `interrupted` になったときに止める条件を v0.7.0 で決めること、
   PoC の制約（`running` の run は一度に 1 つ、1 つの run の中で `in_progress` の task も 1 つ）（§3）
3. **外への作用**: `running` の attempt の中の step としてだけ行い、意図（`step.started`）を確定してから行って結果（`step.finished`）を確定する。当て直しでは作用をやり直さない。
   再開のときは、開いた step を、止まらなかったときと同じ材料で結果を確かめられたときだけ `step.finished`、確かめられなければ `step.abandoned` で閉じる（開いたままの `precheck`・`evaluate` は `abandoned`）。
   `commit` の step は、どの道で閉じるときも閉じる前にコミットがあるかを確かめ、あれば `succeeded`（中身が意図と違えば取り消してから、原因に応じて `failed` か `error`）、無いと確かめられたときだけ `succeeded` 以外で閉じ、確かめられなければ開いたままにして止まる（run は `running` のまま残り、git が答えるまで新しい run を始められない。git には時間の上限を付ける）。制御側は `commit` の step を途中で止めない（状態機械は git を見られないので、前提ではなく流れの決まりで守る）。
   そのうえで記録だけから、コミットまで成功していれば `passed`、作業の step に `failed` があれば `failed`、`error` があれば止まらなかったときと同じ関数で原因から `failed`（`candidate_error`）か `aborted`（`environment`・`limit`）、
   どれでもなければ `aborted`（`interrupted`）で閉じる（step を閉じた後の分かれは、再開の途中でもう一度止まっても変わらない）。最後の attempt が `passed` で task が `in_progress` なら `task.passed` を書く。
   評価の後・コミットの前に止まったものは、続けてコミットせずに `aborted` にする。
   `commit` の `intent` に親と期待する tree（前の step の `summary` から取る）を入れ、コミットはその tree から作ること。制御側が止めた attempt は、後片づけの step の後に再開のときと同じ分かれで閉じ、どれでもなければ `aborted`（`manual`・`limit`）にすること。
   受け入れる危険: 電源断は試験しない（プロセスの強制終了だけで確かめる）。Windows ではディレクトリを `fsync` できないので、電源断で参照のある成果物が欠け得る（`verify` で見つけるだけ）。
   v0.7.0 より前は、書き手が止まった後（止められたときも、自分で止まったときも）に子孫（cargo・Worker・git のフックなど）が残り得る。中身の違うコミットを取り消した後・`step.finished` の前に止まると、候補が原因の不合格が `interrupted` に変わる（v0.6.0 で決めるまで）。
   永続化の順序: 成果物を SHA-256 の名前で先に置いてから、イベントと参照を 1 つのトランザクションで確定する（SQLite は WAL、`synchronous=FULL`）（§3・§5・§6）
4. **冪等性**: `event_id` は対象の ID・種類・（繰り返す種類は）回数から決まりで作り、store が確かめる。同じ `event_id` で中身が同じなら何もせず、違えば誤りにする。run・task・attempt・step の ID は、接頭辞と UUIDv7 で制御側が一度だけ作り、その対象を始めるイベントで先に確定する。
   同じ run に同じ `key` の task を新しい ID で足そうとすると誤りにする。`key` が一意なのは run の中だけで、run をまたいだ重複は v0.6.0 の制御側が防ぐ（§4）
5. **中身の形**: 種類ごとの必須の項目（`run.started` の dele の版など）、中身は 64 KiB まで、印は 20 件まで。必須の項目を足す・変える・消すときと、上限を下げるときは版が上がり、置き場を作り直すことになる（上限を上げるのは上げない）（§4・§7・§8）
6. **書き手**: OS の排他ロックで 1 つに限る。Worker は DB を開かない。lease・fencing token は Worker を並べる段階まで入れない（§6）
7. **置き場**: 作るのは `dele state init` だけで、目印のファイルを求める。リンクをたどる前のパスの各部分と置き場の中の項目にリンクがあれば拒否する。
   作った場所でだけ開く（別の場所へ写した置き場・移した置き場は開けない。移す手順は S3 に写す版で決める。同じ場所に戻したバックアップは開ける）（§1）。
   ロードマップから広げたもの: `init` の途中で止まった跡（0 バイトの `lock` と書きかけの目印）だけの場所でも続きを作る。拒否する場所を「`LOCALAPPDATA` そのもの」から、ホーム・`LOCALAPPDATA`・`XDG_STATE_HOME`・`TEMP`・`TMP` とそれらを含む場所に広げる。
   受け入れる危険: 置き場の守りは悪意のある Worker を防がない。古いバックアップを同じ場所に戻すと記録が巻き戻り、その後にしたコミットがイベントの無いまま残る（v0.6.0 の照らし合わせか、S3 に写す版の戻す手順で扱う）
8. **印**: 事前検査の印は `precheck` の step の結果に、逃がして切り詰めた形で残し、結果の JSON 全体を成果物として必ず残す。印の規則の確かめは追記のときだけで、当て直しでは形だけを確かめる（後の版で規則の表が変わっても古い記録を当て直せる）（§7）
9. **Checkpoint**: Recovery は最後に確定したイベントまでの状態、Validated は `passed` の attempt とそのコミット。作業ツリーのスナップショット、予算の項目、Best は後の版。`commit` の `intent` の親と tree、tree を記録する、`commit` より前の step（例: `apply`）の `summary` の項目、コミットの ID を v0.6.0 で必須にするなら版が上がり、置き場を作り直す（§9）
10. **ロードマップの変更**: 再開の照らし合わせは止められた書き手の子孫が残っていないこと（v0.7.0）を前提にするので、v0.8.0（途中で落ちて再開）の依存に v0.7.0 を足す（本版の完了時。ADR-005 の影響）

承認の後に変えるときは、ADR-005 と本 spec を直してから実装する。

---

## 決めること 1: 状態の置き場の守り（`state/location.py`、`state/init.py`、`config.py`）

**設定が持つパス**（`config.py`）: `Config` に `state_dir_given` を足す。指定（または既定値）を、リンクをたどらずに絶対パスにしたもの（相対パスは今の基準で絶対パスにし、`~` を展開する。`..` も残す）。
今の `state_dir`（リンクをたどって正規化したもの）はそのまま残し、ファイルを開くときと、規則 4 のほかの規則で使う。
`paths.py` に、たどらずに絶対パスにする関数を足し、`resolve_path_arg` はそれを正規化したものを返すようにする（結果は今までと同じ）。
設定ファイルの中の相対パスの基準は、今までどおり、リンクをたどった後の設定ファイルのディレクトリ。

**規則**（`check_location(config, context)`）。どれかに当たれば `ConfigError`（終了コード 2）。メッセージには当たった規則と、当たったパスを書く。規則 4 は `state_dir_given`、ほかは `state_dir` に当てる。

1. ドライブのルート（`path.parent == path`）
2. 次のどれかと同じか、それを含む: ホーム、`LOCALAPPDATA`、`XDG_STATE_HOME`、`TEMP`、`TMP`。
   値が無い・空・相対パス・正規化できないものは飛ばす。正規化してから `paths.is_within(値, 置き場)` で調べる（`TEMP` は 8.3 形式の短い名前のことがある）
3. リポジトリ・git ディレクトリ・共通の git ディレクトリとどちらかの向きに重なる（`paths.overlaps`。`config.repo_root`・`config.git_dirs` を使う。`load_config` と同じ規則を、作った後にももう一度確かめるため）
4. `state_dir_given` の根元から 1 部分ずつ（`..` の部分も含めて、パスの部品の順に）`os.lstat` し、実在する部分のどれかがリンク（下の「リンクの判定」）。
   Windows は `..` を字面で縮めるので、`C:\a\junc\..\state` は実際にはジャンクションを通らないが、この規則で拒否する（安全側。試験の期待値にする）。
   `lstat` が `FileNotFoundError` なら、その部分は無いとみなして続ける（`..` があるので後ろの部分も調べる）。ほかの `OSError`（`PermissionError`、`NotADirectoryError`、名前の誤り）は `ConfigError`
5. 置き場があって、ディレクトリでない

**リンクの判定**: Windows は `st_file_attributes & FILE_ATTRIBUTE_REPARSE_POINT` があり、`st_reparse_tag & 0x20000000`（名前の代理）が立つもの（ジャンクション `IO_REPARSE_TAG_MOUNT_POINT`、シンボリックリンク `IO_REPARSE_TAG_SYMLINK`）。
ほかの OS は `stat.S_ISLNK`。名前の代理でない再解析ポイント（OneDrive のプレースホルダーなど）は拒否しない。
OS ごとの呼び出し（`st_file_attributes`、`st_reparse_tag`、`msvcrt`、`fcntl`）は `sys.platform` で分ける（basedpyright の strict が属性を見つけられるように）。

**目印**（`.dele-state`）: UTF-8 の JSON の object で 16 KiB まで。

```json
{"format": "dele.state/1", "store_id": "store-<UUIDv7 の 16 進>", "created_at": "<UTC の ISO 8601>", "path": "<リンクをたどった後の置き場のパス>"}
```

ほかのキー、形の違い、読めないものは `ConfigError`。開くたびに `path` が `config.state_dir` と同じことを確かめる（Windows では `os.path.normcase` で比べる）。
違えば `ConfigError`（「置き場が作られた場所と違います。写した置き場や移した置き場は使えません。新しい場所で `dele state init` をしてください」）。

**置き場の中の項目**（`check_entries(location)`）: あるものについて次を、項目ごとの `os.lstat` で確かめ、違えば `ConfigError`（`os.scandir` の `DirEntry.stat()` は使わない。Windows では `st_nlink` が 0 になる）。

- `.dele-state`・`.dele-state.tmp`・`lock`・`state.db`・`state.db-wal`・`state.db-shm` は、通常のファイルで、リンクでなく、`st_nlink` が 1（ほかの場所のファイルのハードリンクでない）。`lock` は 0 バイト
- `artifacts`・`artifacts/sha256`・`artifacts/sha256/<先頭 2 文字>`・`artifacts/tmp` は、通常のディレクトリでリンクでない
- 成果物のファイル（`sha256/<先頭 2 文字>/<sha256>`）は、読むときに通常のファイルでリンクでないことを確かめる（書き込まずに置き換えるだけなので、ハードリンクは問わない）。
  置き先が既にあるとき（`put`）は `ConfigError`、`verify` では食い違いとして報告する

**`dele state init`**（`state/init.py` の `init_store(config, context, *, after_mkdir=None) -> InitResult`。`location.py` と `store.py` をつなぐ）:

1. 規則 1〜5 を確かめる
2. 置き場が無ければ、親のディレクトリがあることを確かめて（無ければ `ConfigError`。親は作らない）、`os.mkdir(config.state_dir)` で置き場だけを作る
3. （試験のためだけの `after_mkdir` があれば呼ぶ）規則 1〜5 をもう一度確かめ、`normalize(state_dir_given)` が `config.state_dir` と同じことも確かめる（作る間のすり替えに気づく）。
   拒否したときは、作ったディレクトリも消さない（すり替えられた後のものを消さない。メッセージにそう書く）
4. 中身を見る。空、目印がある、`{lock, .dele-state.tmp}` の部分集合だけ、のどれかでなければ `ConfigError` にし、何も作らない（他人のディレクトリに `lock` を残さない）。
   あわせて置き場の中の項目を確かめる（ロックや目印を開く前に、リンクとハードリンクを拒否する）
5. 書き手のロックをつかむ（決めること 5。`lock` が無ければ作る）
6. 目印があれば読んで確かめる（形、`path`）。無ければ、`.dele-state.tmp` があれば消し（上書きしない）、排他の作成（`"xb"`）で書き、`flush`・`os.fsync` して閉じ、`os.replace` で `.dele-state` にする（ほかの OS ではディレクトリも `fsync`）。
   消すときと置き換えるときの `PermissionError` は、成果物と同じく 1 秒ほどやり直す（決めること 4）
7. DB が無いか、表が 1 つも無い（`sqlite_schema` が空。作る途中で止まった）なら、表と `meta` を 1 つの `BEGIN IMMEDIATE` のトランザクションで作る（決めること 3）。
   表があれば、`meta` が目印と同じことを確かめる
8. `artifacts/`・`artifacts/sha256/`・`artifacts/tmp/` が無ければ作り、項目を確かめる
9. 結果（`InitResult`）は、目印を書いたなら `created`、目印はあって DB かディレクトリを作ったなら `completed`、何も作らなければ `existing`。何度実行してもよい

**開く（`init` のほか）**（`open_location(config, context) -> StateLocation`）: 規則 1〜5、置き場があること、置き場の中の項目、目印（形、`path`）、の順に確かめる（項目を確かめてから目印を開く）。
置き場が無い・目印が無いときは「`dele state init` で作ってください」、`.dele-state.tmp` だけがあるときは「作成が途中です。`dele state init` をやり直してください」と書く（`ConfigError`）。
`state.db` が無いときも「作成が途中です」（`ConfigError`）。表の有無と `meta` は、DB を開くときに確かめる（決めること 3）。

テストのために、環境変数・ホーム・時計は引数で受け取る（`StateContext`。今の `PrecheckContext` と同じ考え方）。

## 決めること 2: 状態機械とイベント（`state/model.py`、`state/machine.py`）

- 列挙型（`StrEnum`）: `RunState`、`TaskState`、`AttemptState`、`StepState`、`StepKind`、`StopReason`、`FailReason`、`AbortReason`、`EventKind`。値は ADR-005 §3 のとおり（`AbortReason` に `limit` を含む）
- `Event`（凍結した dataclass）: `event_id`、`kind`、`run_id`、`task_id`、`attempt_id`、`step_id`、`payload`、`artifacts`（`ArtifactRef` のタプル）。
  確定したイベント（`StoredEvent`）は、加えて `seq` と `recorded_at` を持つ
- 種類ごとに要る ID: `run.*` は `run_id` だけ、`task.*` は加えて `task_id`、`attempt.*` は加えて `attempt_id`、`step.*` は加えて `step_id`。要らない ID があれば誤り。
  親子の関係（task はその run のもの、attempt はその task のもの、step はその attempt のもの）も確かめる
- 対象の ID の形: `^(run|task|att|step)-[0-9a-z][0-9a-z-]{0,63}$` で、項目に合った接頭辞（`run_id` は `run-`）。`new_id(prefix)` は接頭辞と `uuid.uuid7().hex` をつなぐ
- **`event_id`**（ADR-005 §4）: `machine.event_id_for(model, kind, ids) -> str` が決まりの値を返す。種類の後半は、種類の `.` より後ろ。
  - 一度きりの種類: `<対象の ID>:<種類の後半>`。`run.started`・`run.completed` は run、`task.added`・`task.passed` は task、`attempt.started`・`attempt.finished` は attempt、`step.started`・`step.finished`・`step.abandoned` は step の ID（例: `step-…:finished`）
  - 繰り返す種類: `<対象の ID>:<種類の後半>:<回数>`。`run.stopped`・`run.resumed` は run、`task.started`・`task.escalated`・`task.reopened` は task の ID。回数は、モデルが数えたその種類の回数 + 1
  - 記録（`RunRecord`・`TaskRecord`）は回数（`stops`・`resumes`・`starts`・`escalations`・`reopens`）を持つ
  - `make_event(model, kind, ids, payload, artifacts=())` は決まりの `event_id` を入れた `Event` を作る
- 中身（`payload`）の形（決めた項目のほかは誤り）:

  | 種類 | 項目（「任意」と書いたもののほかは必須） |
  |---|---|
  | `run.started` | `base_commit`（40 桁の小文字の 16 進）、`roadmap`（500 文字まで）、`dele_version`（1〜50 文字）、任意で `evaluator_commit`（40 桁の小文字の 16 進） |
  | `run.stopped` | `reason`（`StopReason`）、`detail` |
  | `run.resumed` | `detail` |
  | `run.completed`・`task.started`・`task.passed` | なし |
  | `task.added` | `key`（1〜200 文字。制御文字を含まない。同じ run の中で一意）、`title`（500 文字まで） |
  | `task.escalated`・`task.reopened`・`step.abandoned` | `detail` |
  | `attempt.started` | `number`（1 以上の整数） |
  | `step.started` | `step`（`StepKind`）、`intent`（object） |
  | `step.finished` | `status`（`succeeded`・`failed`・`error`）、`summary`（object） |
  | `attempt.finished` | `outcome`（`passed`・`failed`・`aborted`）、`reason`（`failed` なら `FailReason`、`aborted` なら `AbortReason`、`passed` なら `null`）、`detail` |

  `detail` は 2000 文字まで。`key`・`dele_version`・ID のほかの文字列は制御文字を含んでよい（JSON で逃がして保存し、表示のときに逃がす）。
- JSON の値: 文字列（対になっていないサロゲートを含まない）、64 ビットの範囲の整数（`bool` は整数とみなさない）、有限の浮動小数、真偽値、`null`、配列、文字列のキーの object。入れ子は 32 段まで。
  正規化した JSON（`json.dumps(sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)`）で 64 KiB まで
- **step の `summary`**:
  - `precheck`: `status` が `succeeded` なら `{"verdict": "pass", "notes", "notes_total"}`、`failed` なら `{"verdict": "reject", "reject_rules", "notes", "notes_total"}`、`error` なら `{"detail"}`（任意）。
    `notes` は `{"rule", "path", "detail"}` の配列で 20 件まで、`notes_total` はすべての印の数（`notes` の件数以上）、`reject_rules` は却下の規則の並べた一意の配列（1 件以上）。
    `rule` は `^[A-Z][0-9]+$`、`path` は 200 文字まで、`detail` は 400 文字まで。
    `succeeded`・`failed` のときは、参照する成果物のうち名前が `precheck.json` のものがちょうど 1 つある（ほかの成果物も参照してよい）
  - `evaluate`: `verdict`（`succeeded` なら `pass`、`failed` なら `fail`、`error` なら `error`）を必ず持つ。ほかの項目は v0.6.0 で決める（それまでは制限しない）。読むだけの確かめで止めたときも `verdict` は `error`
  - ほかの step: object であることだけを確かめる（v0.5.0・v0.6.0 で決める）
- **確かめの 2 つの水準**: `validate_event(event, *, rules)`。追記のときは、印の規則が `dele.precheck.model.RULES` で印の扱いか、却下の規則が却下の扱いかまで確かめる。
  当て直し（再生、`verify`）では `rules=None` で形だけを確かめる（ADR-005 §7。後の版で規則の表が変わっても、古い記録を当て直せる）
- **`precheck_summary(report) -> (StepState, dict)`**: 事前検査の結果の JSON（`dele.precheck/2`。`PrecheckResult.to_json()` の形）から `status` と `summary` を作る。
  `schema` が違えば誤り。パスと内容は、制御文字を `\xNN` などに逃がしてから（`precheck/run.py` の `_printable` と同じ形）切り詰める。印は先頭の 20 件
- `StateModel`: run・task・attempt・step・印の記録の辞書と、最後の `seq` を持つ。記録は凍結した dataclass で、変わるときは差し替える。
  `machine.plan(model, event) -> Changes` は ADR-005 §3 の前提を確かめて、変わる記録の一覧を返す（前提に合わなければ `TransitionError`。モデルは変えない）。
  `machine.commit(model, changes, seq)` がモデルの辞書をその場で書き換える（当て直しが件数の 2 乗にならないように、辞書を写さない）。追記と当て直しの両方がこの 2 つだけを使う
- **作業の順の前提**（ADR-005 §3。`cleanup`・`report` を後片づけの step、ほかを作業の step と呼ぶ。`step.started` の前提）:
  1. 作業の step が `succeeded` 以外で終わった attempt では、後片づけの step しか始められない
  2. `evaluate` を始められるのは、その attempt の中で直前に始めた step が `succeeded` の `precheck` のときだけ
  3. `commit` を始められるのは、その attempt の中で直前に始めた step が `succeeded` の `evaluate` のときだけ
  4. `evaluate` か `commit` の step がある attempt では、後片づけの step と `commit`（始められるかは 3 で決める）しか始められない

  `step.started` は、表の前提（attempt が `running`、`open` の step が無い）を先に確かめ、次に作業の順の前提を 1 → 4 → 2 → 3 の順に確かめる（4 は「後片づけの step でも `commit` でもない」ものを拒む。2 つ目の `evaluate` は、前の `evaluate` が `succeeded` なら 4、ほかなら 1 で拒む）。最初に当たった前提を `TransitionError` の `rule`（`order-1`〜`order-4`）に入れる。
  `rule` の名前はほかに、`open-step`（`step.started`・`attempt.finished` で `open` の step がある）と、`attempt.finished` の閉じ方の前提の `close-commit`（`commit` が `succeeded` なのに `passed` でない）・`close-failed`（作業の step に `failed` があるのに `failed` でない）・`close-passed`（`passed` なのに `commit` が `succeeded` でない。合格の条件）があり、閉じ方の前提はこの順に確かめる。ほかの表の前提に当たったときは、イベントの種類の名前（例: `task.passed`）で、どの前提かはメッセージに書く
- **合格の条件**: `attempt.finished` の `passed` は、`commit` の step が `succeeded` のときだけ
- **閉じ方の前提**（`attempt.finished` の前提）: `commit` の step が `succeeded` なら `passed` だけ。作業の step に `failed` があれば `failed` だけ（理由の対応は v0.6.0）。
  ほか（作業の step が `error`・`abandoned` で終わった、すべて `succeeded` でコミットが無い）は `failed` と `aborted` の両方を通す
- `commit` の step の閉じ方（ADR-005 §3。コミットがあるかを確かめてから閉じる）は流れの決まりで、状態機械では確かめない（git を見られないため）。v0.4.0 では生成器がこれに沿う（`commit` を `succeeded` 以外で閉じるのは、コミットが無いと確かめた形と、取り消したと確かめた形だけ）
- `attempt.started` と `task.escalated` は、その task の最後の attempt が `passed` なら通さない（attempt が無いときは `passed` でないとみなす）
- `task.passed` は、最後の attempt が `passed` のときだけ
- **重複した task**: `task.added` で同じ run に同じ `key` の task があれば `DuplicateTaskKey`（`TransitionError` の下位。既にある `task_id` を持つ）。
  制御側が足す前に引くための `task_by_key(model, run_id, key) -> TaskRecord | None` を用意する（run をまたいで引く関数は、v0.6.0 で要れば足す）
- PoC の制約: `running` の run は一度に 1 つ、1 つの run の中で `in_progress` の task は一度に 1 つ
- 再開の手順（ADR-005 §3 の「再開のとき」）を流すのは v0.6.0 の制御ループ。本版は、その手順で出るイベントの並びが前提に合うことを試験で確かめる
- 誤りの型: `EventError`（形の誤り、決まりと違う `event_id`）、`TransitionError`（前提に合わない）、`DuplicateTaskKey`、`EventConflict`（同じ `event_id` で中身が違う）

## 決めること 3: SQLite の表と追記（`state/store.py`）

- 置き場の `state.db`。接続は `sqlite3.connect(<URI>, uri=True, autocommit=True)` で開き、`BEGIN`・`COMMIT`・`ROLLBACK` を自分で出す（読み取りを 1 つのトランザクションにまとめるため）
  - URI は `Path.as_uri()` に `?mode=…` を足して作る（空白・`#`・`%`・日本語を含むパスのため）
  - 作る（`init` だけ）: `mode=rwc`。書き手: `mode=rw`（無ければ作らずに誤り）。読み手（`read_state`、`verify`、`show`）: `mode=ro`（無ければ作らずに誤り。WAL の `-wal`・`-shm` は SQLite が作ることがある）
  - 書き手と作るとき: トランザクションの外で `PRAGMA journal_mode=WAL`（結果が `wal` でなければ誤り）、`synchronous=FULL`、`foreign_keys=ON`、`busy_timeout=5000`、`trusted_schema=OFF`
  - 読み手: `busy_timeout=5000`、`trusted_schema=OFF`
  - 接続は必ず閉じる（`contextlib.closing` など。`with conn:` は閉じない。Python 3.13 から閉じ忘れは `ResourceWarning` になり、pytest の設定で誤りになる。Windows では開いたハンドルがディレクトリの名前の変更や片づけを止める）
- **開いたときに確かめる順**（書き手も読み手も）: (0) 接続の前に `state.db` があるか（無ければ「作成が途中です」で `ConfigError`。`mode=ro`・`rw` の接続の誤りで終了コード 3 にしない）、(1) `sqlite_schema` に表があるか（無ければ「作成が途中です。`dele state init` をやり直してください」で `ConfigError`）、
  (2) `PRAGMA journal_mode` が `wal`、(3) `meta` の `format` が `dele.state/1`（違えば開かない。移行はしない。ADR-005 §8）、(4) `meta` が目印と同じ（書き手と `show` は違えば `ConfigError`、`verify` は食い違いとして報告する）
- 表（すべて `STRICT`）:
  - `meta`（`key`、`value`）: `format`（`dele.state/1`）、`store_id`、`created_at`（目印と同じ値）
  - `events`（`seq` は `INTEGER PRIMARY KEY AUTOINCREMENT`、`event_id` は一意、`kind`、`run_id`、`task_id`、`attempt_id`、`step_id`、`payload`（正規化した JSON）、`recorded_at`）
  - `event_artifacts`（`seq`、`position`、`name`、`sha256`、`size`。`(seq, position)` が主キー）。成果物の参照はここだけに持つ
  - 写し: `runs`、`tasks`（`(run_id, key)` が一意）、`attempts`（`(task_id, number)` が一意）、`steps`、`notes`（`run_id`、`task_id`、`attempt_id`、`step_id`、`position`、`rule`、`path`、`detail`）。
    各行に最後に変えたイベントの `seq`、`runs` と `tasks` には回数も
- **作る**: 表と `meta` の行を、1 つの `BEGIN IMMEDIATE` のトランザクションで書く（途中で止まれば表の無い DB が残り、`init` が続きを作る）
- **書き手**（`StateWriter.open(location, context, hooks=None)`）: 書き手のロックをつかみ、DB を開いて上の順で確かめ、`events` を `seq` の順に当て直してモデルを作る（当て直せなければ `StateCorrupt`）。
  `append(event) -> AppendResult(seq, applied)`:
  1. `validate_event(event, rules=RULES)`（`EventError`）
  2. `BEGIN IMMEDIATE`
  3. `max(seq)` がモデルの最後の `seq` と違えば `StateCorrupt`（ロックの外で書かれた。何も書かない）
  4. 同じ `event_id` があれば、種類・ID・中身・成果物の参照（`event_artifacts` の行）を比べる。同じなら `ROLLBACK` して `applied=False`（`seq` は既にあるもの）、違えば `ROLLBACK` して `EventConflict`
  5. `event_id` が `event_id_for(model, …)` と同じことを確かめる（`EventError`）
  6. `machine.plan` で前提を確かめる（`TransitionError`・`DuplicateTaskKey`）
  7. 参照する成果物のファイルがあり、大きさが参照と同じことを確かめる（無ければ `ArtifactMissing`）
  8. `events`、`event_artifacts`、写しの行を書く
  9. `COMMIT` してから `machine.commit` でモデルに当てる。2〜8 のどこかで例外が出れば `ROLLBACK` し、モデルは変えない。
     `COMMIT` か `ROLLBACK` が例外を出したら、確定したかどうか分からないので、その書き手は以降の `append` を `WriterBroken` で拒む。開き直してから同じイベントでやり直す（4 で見分ける）
- 記録した時刻は、差し替えられる時計（`now`）から取る（UTC、ミリ秒）。順番は時刻ではなく `seq` で決める
- **読み手**: `read_state(location) -> StateModel` は 1 つの読み取りのトランザクション（`BEGIN` から `COMMIT` まで）の中でイベントを当て直す。ロックはつかまない。当て直せなければ `StateCorrupt`
- **確かめ**（`verify(location) -> VerifyReport`）。1 つの読み取りのトランザクションの中で:
  1. `PRAGMA integrity_check` が `ok`
  2. `meta` が目印と同じ
  3. イベントを最初から当て直せる（形の確かめ（`rules=None`）、`event_id` の決まり、前提。合わなければ最初に合わなかった `seq` と理由を報告する）
  4. 写しの表の行が、当て直した結果と同じ（3 が合わなければ「確かめられない」）
  5. 参照されるすべての成果物のファイルが、通常のファイルでリンクでなく、大きさと SHA-256 が参照と合う（リンクだったときも食い違い）
  6. 参照されない成果物のファイルと `artifacts/tmp/` の書きかけを数える（途中で止まれば残り得るので、食い違いではなく知らせるだけ）

  1〜5 のどれかが合わなければ食い違い

## 決めること 4: 成果物（`state/artifacts.py`）

- `put_bytes(data, name)`・`put_file(path, name)` → `ArtifactRef(sha256, size, name)`。書き手だけが呼ぶ
- `name` は成果物の論理的な名前（例: `precheck.json`、`eval/result.json`）。`^[0-9A-Za-z._-]+(/[0-9A-Za-z._-]+)*$` で 200 文字まで、`.`・`..` の部分は誤り
- 1 つ 1 GiB まで（超えれば `ArtifactTooLarge`。書きかけは消す）
- 手順:
  1. `artifacts/tmp/<UUIDv7 の 16 進>.part` を排他の作成で開き、1 MiB ずつ書きながら SHA-256 を計算し、`flush` と `os.fsync` をして閉じる
  2. `artifacts/sha256/<先頭 2 文字>/` が無ければ作り、通常のディレクトリでリンクでないことを確かめる
  3. 置き先 `artifacts/sha256/<先頭 2 文字>/<sha256>` が無ければ `os.replace` で置き、ほかの OS ではディレクトリも `fsync` する
  4. 置き先が既にあれば、通常のファイルでリンクでないことを確かめ（違えば `ConfigError`）、大きさと SHA-256 が合えば書きかけを消して置き先を使う。合わなければ（壊れていれば）書きかけで置き換える
  5. 途中の例外では、自分の書きかけを消してから例外を上げる
- Windows では、読み手やウイルス対策がファイルを開いている間、`os.replace`・`os.unlink` が `PermissionError` になり得る。最大 1 秒ほど短い間隔でやり直し、それでも失敗すれば例外を上げる（終了コード 3）
- 成果物の参照を確定するのは、それを参照するイベントを追記したとき（決めること 3）。成果物を置いただけでは DB は変わらない

## 決めること 5: 書き手のロック（`state/lock.py`）

- 置き場の `lock` を開き（無ければ作る）、Windows は先頭へ `seek` してから `msvcrt.locking(fd, LK_NBLCK, 1)`、ほかは `fcntl.flock(fd, LOCK_EX | LOCK_NB)` でつかむ。
  つかめなければ `StateBusy`（終了コード 3。「別の dele がこの置き場を使っています」）。`lock` には何も書かない。fd は子プロセスに継承させない（Python の既定）
- 同じプロセスの 2 つ目の書き手もつかめない（`StateBusy`）
- 書き手（`StateWriter` と `dele state init`）は、開いてから閉じるまでロックを持つ。プロセスが止まれば OS が外す
- 読み手（`read_state`、`verify`、`dele state show`・`verify`）はロックをつかまない

## 決めること 6: 印の問い合わせ

- `notes_for_run(model, run_id, *, accepted_only=False)` は、その run の `precheck` の step の印を、task・attempt・step と一緒に `seq` と位置の順で返す。
  `accepted_only=True` なら、`passed` の attempt のものだけ。各 step の `notes_total` も返す（20 件を超えた印は成果物の `precheck.json` にある）
- 見せ方（人向けの報告）は v0.6.0 で決める

## 決めること 7: コマンドと終了コード

`--state-dir` と `--config` は、今の `dele config show` と同じく全体のオプションで受け取る。

| コマンド | すること | 終了コード |
|---|---|---|
| `dele state init` | 決めること 1 の手順で置き場を作る（あれば確かめるだけ）。置き場のパス、`store_id`、形式、結果（作った・続きを作った・既にあった）を書く | 0、規則や指定の誤りは 2、ロックをつかめない・読み書きの失敗は 3 |
| `dele state show [--json]` | 下の項目を書く。`--json` は `dele.state.show/1` | 0、2、読めない・当て直せないときは 3 |
| `dele state verify` | 決めること 3 の確かめをして、項目ごとの結果と、参照されない成果物・書きかけの数を書く | 合えば 0、食い違いがあれば 1、2、読めないときは 3 |

- `dele.state.show/1` の項目: `schema`、`dele_version`、`state_dir`、`format`、`store_id`、
  `events`（`count`、`last_seq`、`last_recorded_at`。無ければ `null`）、
  `runs`（run ごとに `run_id`、`state`、`stop_reason`、`started_at`、状態ごとの task の数）、
  `current_run`（`running` の run、無ければ最後に始めた run。無ければ `null`。`run_id` と、task ごとに `task_id`、`key`、`state`、`attempts`・`failed`・`aborted` の数、開いた step（`step_id` と種類。無ければ `null`））、
  `notes`（印の数）。文章の表示は同じ項目を日本語で書き、候補やイベントから来る文字列の制御文字を逃がす
- 当て直しで誤りが出たときは、`show` は 3（「`dele state verify` で確かめてください。新しい dele で書かれた記録かもしれません」）、`verify` は 1（最初に合わなかった `seq`）
- 終了コードの意味は既存のコマンドと同じ（0 成功、1 判定の不合格、2 使い方・設定の誤り、3 判定できない・環境の失敗、130 `Ctrl+C`）。想定外の例外は 3
- `init` と `verify` は、(A) 作る・確かめるまでと (B) その後の表示を分け、(B) で失敗しても (A) の終了コードで終わる（eval・precheck と同じ）。`show` は表示が仕事なので、表示の失敗は 3
- 出力は既存の `dele.textio` で UTF-8。パスは表示するが、`--json` の結果にもそのまま入る（利用者のローカルの表示のため。記録として残すときは計測の側で伏せる）

## 決めること 8: 強制終了の試験と計測

ロードマップの完了条件「途中でプロセスを止めても、最後に確定したイベントまでの状態が残る」を、プロセスの強制終了で確かめる。RPO（失ったイベント）と RTO（開き直しにかかる時間）を測る（ADR-005 §9）。

- **子プロセス**（`loop/tests/state_child.py`）: 書き手を開いて追記する。毎行 `flush=True` で書く。最初に `pid <os.getpid()>`、書き手を開いて当て直した後に `ready` を書く。
  次に追記するイベントは、`loop/tests/state_gen.py` の生成器が作る。生成器は 2 つの段に分ける。
  (a) 開き直した直後の後始末: ADR-005 §3 の再開の手順どおり、`open` の step を閉じ（`commit` は、照らし合わせでコミットがあると確かめた形の `step.finished`（`succeeded`）、中身が意図と違って取り消した形の `step.finished`（`failed`・`error`）、無いと確かめた形の `step.abandoned` を乱数で選ぶ。ほかは `step.abandoned`）、
  後片づけの step の後に、記録だけから、`commit` が `succeeded` なら `passed`、作業の step に `failed` があれば `failed`（`FailReason` は (b) と同じ選び方で、`candidate_error` は選ばない）、`error` があれば、原因の関数の代わりに乱数で、`precheck`・`evaluate` の `error` なら `failed`（`candidate_error`）・`aborted`（`environment`）・`aborted`（`limit`）から、ほかの step の `error` なら `aborted`（`environment`・`limit`）から選び、どれでもなければ `aborted`（`interrupted`）。
  最後の attempt が `passed` で task が `in_progress` なら `task.passed`。
  プロセスの中だけで列を作る試験では、列の途中の好きな所で (a) を呼んで開き直しを模す。
  (b) その後の通常の流れ: 乱数の種で、`step.started` の次は `step.finished`（`succeeded`・`failed`・`error`）。作業の step が `succeeded` 以外で終われば、後片づけの step の後に attempt を閉じる（閉じ方の前提のとおり。`error` なら (a) と同じ選び方。`failed` なら、ADR-005 §3 の例（`precheck` は `precheck_rejected`、`evaluate` は `gate_failed`、`apply` は `patch_failed` か `no_change`、`worker` は `timeout`）に沿って `FailReason` を選び、例の無い step（`worktree`・`commit`）は `candidate_error` のほかから乱数で選ぶ（状態機械は理由と step の組を確かめない。組は v0.6.0 で決める）。`candidate_error` は `error` のときだけ）。ときどき、制御側が途中で止めた形（`step.abandoned` の後、後片づけの step の後に、再開のときと同じ分かれで、`commit` が `succeeded` なら `passed`、作業の step に `failed` があれば `failed`、`error` があれば (a) と同じく乱数で選び、どれでもなければ `aborted`（`manual`・`limit`））も出す。`commit` の step は途中で止めない（`step.abandoned` にするのは、コミットが無いと確かめた形だけ）。`precheck` には `summary`（印を含む）と `precheck.json` の成果物を付け、ほかの step にもときどき成果物を付ける。
  合格と不合格と中断の attempt、`task.passed`・`escalated`・`reopened`、`run.stopped`・`resumed`・`completed` と次の run も出す。
  前の回で止められた置き場を開き直して書き続けるので、「落ちた後に開いて書き続ける」も確かめられる。待つ間に親に止められなかったときに備え、子は 60 秒で自分で終わる
- **起動と止め方**: 親は子を `Popen[bytes]` で起動し、ほかの OS では `start_new_session=True` を付ける（`kill_tree` が `os.killpg` を使うため）。
  止めるときは `dele.evaluator.process.kill_tree`（Windows は `taskkill /F /T`）でプロセスツリーごと止める。uv の venv の `python.exe` は本物のインタプリタを子として起こすランチャーのことがあるため（子が書いた `pid` と `Popen.pid` を比べて記録する）。
  止めた後は、標準出力を EOF まで読み切ってから（すべての書き手のハンドルが閉じた印）判定し、改行で終わらない最後の行は捨てる。ロックの取り直しは 10 秒まで短い間隔でやり直す（プロセスが止まってからロックが外れるまで時間がかかり得る）
- **回ごとの判定**: その回の前の DB の最後の `seq` を基準（`B`）にし、子がその回に書いた最後の `seq` を `L`（書かなければ `B`）とする。
  `verify` が合うこと、子がその回に書いたすべての `seq` が DB にあること（失ったイベントが 0）、DB の最後の `seq` が `L` か `L + 1`（確定してから書く前に止まった 1 つ）であることを確かめる
- **止める所を決めた試験**（pytest）: `StateWriter` は試験のための差し込み口（`WriterHooks`: `after_artifact_tmp`・`after_artifact_placed`・`before_commit`）を持ち、
  子は差し込み口で「止まった所」を書いて待つ。親はそれを読んでから止め、`verify` が合うこと、`read_state` の最後の `seq` が止める前に確定したものと同じことを確かめる。
  `before_commit` で止めたイベントは残らず、書きかけ（`after_artifact_tmp`）と参照されない成果物（`after_artifact_placed`）は `verify` が 1 つずつ数える。
  成果物は中身のハッシュで名前が決まるので、差し込み口で止める回の成果物は、中身に乱数を入れて前に置いたものと同じにならないようにする
- **止める時刻を決めない試験**（pytest、同じ置き場で 3 回）: 子が `seq` を 1 行書いた後、0〜200 ミリ秒のでたらめな時間で止める（どの回も書いている最中を止める）。回ごとの判定をする
- **計測**（`docs/dele/measurements/scripts/state_kill_test.py`）: 同じ置き場で 200 回（乱数の種を記録）。子は `loop/tests/state_child.py` を使う。
  - 10 回に 1 回（20 回）は、起動してから 0〜300 ミリ秒で止める（起動中・当て直し中に止める回）。ほかの 180 回は、`ready` から 0〜1000 ミリ秒で止める
  - 毎回、止める → 開き直し（ロックを取れるまでの時間、当て直しの時間）→ `verify` → 回ごとの判定
  - 回ごとに、止めた段（`ready` の前か後か）、その回に確定したイベントの数、`B`・`L`・DB の最後の `seq`、`verify` の結果、開き直しにかかった時間とその時点のイベントの数を記録する
  - まとめとして、食い違いの数、失ったイベントの数（0 であること）、最後の `seq` の差（0 か 1）の内訳、`ready` の後に止めて 1 件以上確定した回の数（150 回以上であること）、
    参照されない成果物と書きかけの数、開き直しにかかった時間の最大（とその時点のイベントの数）、イベントの総数と種類ごとの数、子の `pid` と `Popen.pid` が違った回数を記録する
  - 出力に置き場の絶対パスは書かない。置き場は `$LOCALAPPDATA/dele-v040/` の下に作り、終わったら消す
- 電源断は試験しない（ADR-005 §5。SQLite と OS の `fsync` に頼る）

---

## テスト

件数は目標にしない。振る舞いを確かめるものだけを足す。拒否の試験は終了コードだけでなく、当たった規則まで確かめる（別の理由で通らないように。状態機械の拒否は `TransitionError` の `rule`（`rule` が種類の名前のときはメッセージも）、ほかはメッセージ）。

- `test_config.py`・`test_paths.py`: `state_dir_given` がリンクをたどらない絶対パスになる（相対パス、`~`、`..`、既定値）。`resolve_path_arg` の結果は今までと同じ
- `test_state_location.py`:
  - 拒否する場所（ドライブのルート、ホーム・`LOCALAPPDATA`・`XDG_STATE_HOME`・`TEMP`・`TMP` と同じ場所とそれらを含む場所、値が相対・空のときは飛ばす、リポジトリとの重なり）
  - パスの途中のジャンクション（`_winapi.CreateJunction`。Windows だけ）を、`init` のときと、`init` の後に途中の部分を置き場の写しへのジャンクションにすり替えたときの両方で、リンクの規則で拒否する。
    `C:\a\junc\..\state` の形も拒否する
  - `after_mkdir` で作った直後にすり替えると拒否し、作ったディレクトリを消さない（リポジトリとの重なり、ジャンクション）
  - 親のディレクトリが無ければ拒否し、何も作らない。置き場がファイルなら拒否する（規則 5）。規則 4 の `lstat` が `PermissionError` なら拒否する（差し替えて確かめる）
  - 移した置き場（パスが違う）を開かない。同じ場所に戻した写しは開ける
  - 目印の無い空でないディレクトリを拒否し、何も作らない（`lock` も残さない）。0 バイトの `lock` と `.dele-state.tmp` だけなら続きを作る。中身のある `lock` は拒否する
  - 置き場の中の項目の誤り（`artifacts` がジャンクション、`state.db` がディレクトリ、`.dele-state.tmp`・`state.db` が外のファイルのハードリンク（拒否し、外のファイルは変わらない））。
    シンボリックリンクの `lock` は作れる環境でだけ確かめる
  - 目印の形の誤り（JSON でない、形式の違い、ほかのキー、16 KiB を超える）
  - `init` を 2 回しても変わらない（`existing`）。目印を書いた後で止まった `init`、表の無い DB を残して止まった `init` を、やり直すと続きを作る（`completed`）
  - `init` していない置き場を開くと「`dele state init` で作ってください」、作成が途中なら「やり直してください」（`state.db` が無い、0 バイトの `state.db`、表の無い `state.db`。どれも終了コード 2）
  - 空白・`#`・`%`・日本語を含む名前の置き場で `init`・追記・`verify` ができる
- `test_state_model.py`:
  - ADR-005 §3 の表の各行の、前提に合う場合と合わない場合（各前提を 1 つずつ崩す）
  - 作業の順の前提を崩す `step.started` を通さず、`rule` が最初に当たった前提になる（書いていない step は `succeeded`）:
    - `order-1`: `precheck`（`failed`）→ `precheck`、`worker`（`error`）→ `worker`、`apply`（`abandoned`）→ `apply`、`evaluate`（`error`）→ `evaluate`、`evaluate`（`failed`）→ `commit`、`commit`（`failed`）→ `commit`
    - `order-4`: `evaluate` → `evaluate`、`evaluate` → `worker`、`commit` → `apply`
    - `order-2`: `precheck` → `apply` → `evaluate`、`precheck` の無い `evaluate`、`precheck` → `cleanup` → `evaluate`、前の attempt を `precheck` の後に `aborted` で閉じ、次の attempt を `evaluate` から始める
    - `order-3`: `precheck` → `commit`、`evaluate` → `report` → `commit`、`commit` → `commit`、前の attempt を `evaluate` の後に `aborted` で閉じ、次の attempt を `commit` から始める
    - `open-step`: `open` の step があるときの `step.started`・`attempt.finished`
    後片づけの step はどの後でも始められる
  - 合格の条件と閉じ方の前提: `worktree` → `worker` → `apply` → `precheck` → `evaluate` → `commit` → `cleanup` → `report` を `passed` で閉じられ、`cleanup` が `failed` でも、`report` が無くても `passed`。
    `commit` が `succeeded` の attempt は `aborted`・`failed` で閉じられない（`close-commit`）。`commit` が無い・`commit` が `error` の attempt は `passed` で閉じられない（`close-passed`）。
    作業の step に `failed` があれば（`commit` の `failed` を含む）`passed`・`aborted` で閉じられない（`close-failed`）。作業の step が `error` か `abandoned` で終わったら `failed` でも `aborted` でも閉じられる。
    step がすべて `succeeded` でコミットが無ければ `failed`・`aborted`（`manual`）で閉じられる
  - 最後の attempt が `passed` の task では `attempt.started`・`task.escalated` を通さない。attempt が 1 つも無い task は `task.escalated` できる
  - 再開の手順で出るイベントの並び（`open` の step を `step.abandoned` で閉じ、`cleanup` の後に `aborted`（`interrupted`）。開いたままの `commit` を `succeeded` で閉じたら `cleanup`・`report` の後に `passed`。開いたままの `commit` の中身が意図と違えば、取り消して `step.finished`（`failed`）、`cleanup` の後に `failed`。取り消して `step.finished`（`error`）なら、`cleanup` の後に `aborted`（`environment` か `limit`）。
    `evaluate`（`failed`）の後に止まったものは `failed`。`evaluate`（`error`）の後に止まったものは `failed`（`candidate_error`）か `aborted`（`environment`・`limit`）。
    `evaluate`（`succeeded`）の後・`commit` の前に止まったものは、再開の手順が `cleanup` から始めるので `commit` を始められず、`aborted`（`interrupted`）。`attempt.finished`（`passed`）の後に止まったものは `task.passed`）が前提に合う
  - 生成器（`state_gen.py`）: 乱数の種を決めて、途中で (a) を呼びながら作った列に 14 の種類がすべて出て、どれも前提に合う
  - `event_id`: 決まりと違うと `EventError`。escalate → reopen → start → 2 回目の escalate → reopen → start が通り、2 回目の `event_id` に回数 2 が入る
  - `DuplicateTaskKey` が既にある `task_id` を持つ、`task_by_key`
  - 中身の形（足りない項目、決めていない項目、型の違い、`bool` の `number`、NaN、64 ビットの外の整数、深すぎる入れ子、64 KiB を超える、対になっていないサロゲート、`key` の制御文字、
    `detail` の改行は通る、`run.started` の `dele_version` は必須で `evaluator_commit` は任意）、ID の形と接頭辞と親子の関係
  - `precheck` の `summary`（`status` と `verdict` の組、`notes_total`、`reject_rules`、`precheck.json` の参照が要る）。印でない規則は追記で拒否し、当て直しでは通る
  - `evaluate` の `summary` の `verdict` と `status` の組
  - `precheck_summary`: 制御文字を逃がす、切り詰める、20 件と総数、却下の規則、`schema` の違い
  - 正規化した JSON がキーの順に依らない
- `test_state_store.py`:
  - 追記して開き直すと同じ状態。型注釈の契約を外れて未知の種類や不正な ID、成果物の参照を渡しても、再生できない行を残さず `EventError` を返す
  - すべての種類のイベントで、同じイベントを 2 回追記しても `events` と写しの表が変わらない（`applied=False`）。書き手を開き直した後の 2 回目も同じ
  - 同じ `event_id` で中身（成果物の参照を含む）が違えば `EventConflict` で何も書かない、前提に合わないイベントで何も書かない、成果物が無い・大きさが違うと何も書かない
  - ロックの外で書かれた（`max(seq)` がモデルと違う）と `StateCorrupt`
  - `BEGIN IMMEDIATE` の直後の例外は取り消して同じ書き手でやり直せる。`COMMIT` が例外を出した後（差し替えて確かめる）は `WriterBroken`。開き直して同じイベントを追記すると、確定していれば `applied=False`
  - 乱数の種を決めて作った正しいイベントの列（`state_gen.py`）を追記すると、写しの表（`notes` を含む）が当て直しの結果と同じ
  - `PRAGMA` の値、スキーマの版の違いで開かない、目印だけで DB の無い置き場に `show`・`verify` をしても `state.db` ができない
  - `verify` が見つけるもの（写しの行を書き換えた、成果物を消した・書き換えた・リンクにした、`meta` と目印の食い違い、当て直せないイベント（最初の `seq`））と、知らせるだけのもの（参照されない成果物、書きかけ）
  - `notes_for_run`（`accepted_only` と `notes_total` を含む）
- `test_state_artifacts.py`: 中身と SHA-256、同じ中身は 1 つ、壊れた置き先を置き換える、置き先がリンクなら拒否する、途中の例外で書きかけを消す、1 GiB の上限（上限を差し替えて確かめる）、`name` の形、
  `os.replace` が数回 `PermissionError` になってもやり直して置ける（差し替えて確かめる）
- `test_state_lock.py`: 別のプロセスが持つロックで `StateBusy`、同じプロセスの 2 つ目の書き手で `StateBusy`、ロックを持つプロセスを強制終了すると次がつかめる、
  読み手はロックを持つ書き手がいても読める、`lock` のファイルが 0 バイトのまま
- `test_state_crash.py`: 決めること 8 の、止める所を決めた試験（3 か所）と止める時刻を決めない試験
- `test_state_cli.py`: `dele state init`・`show`・`verify` の出力と終了コード、`--json` の形（`dele.state.show/1` の項目）、置き場の誤りで 2、ロックで 3、食い違いで 1、
  当て直せない記録で `show` が 3、想定外の例外で 3、`KeyboardInterrupt` で 130（差し替えて確かめる）。`test_cli.py` の版の期待（0.3.1 → 0.4.0）

---

## 完了条件

- [x] ADR-005 の決定を人が承認した（実装の前）
- [x] 決めること 1〜8 を実装し、§テストのテストを足す
- [x] 同じイベントを 2 回追記しても状態が変わらない（ロードマップの完了条件）: すべての種類のイベントで、開き直した後も含めて確かめる
- [x] 途中でプロセスを止めても、最後に確定したイベントまでの状態が残る（ロードマップの完了条件）: 止める所を決めた試験と止める時刻を決めない試験が通り、
  計測の 200 回で食い違いと失ったイベントが 0、`ready` の後に止めて 1 件以上確定した回が 150 回以上
- [x] 置き場の守り（決めること 1）の試験が通る。2026-12-20 に、Linux での全検証の通過を本版の完了条件とし、本物のジャンクションを使う試験の Windows 実機での実行を持ち越すことを承認。試験は残し、skip の理由を記録する
- [x] 事前検査の印を `precheck` の step の結果に残し、run ごとに引ける
- [x] `uv run basedpyright` が 0 件、`uv run pytest` と `uv run python -X warn_default_encoding -m pytest` がすべて通る（skip の数と理由を記録する）
- [x] `uv sync --locked` が通り、`dele --version` が `dele 0.4.0`
- [x] §変更するファイルのほかに差分が無い（`loop/` と `docs/dele/` だけ。`.claude/settings.local.json` は除く）
- [x] 文書の更新: ADR-005 の状態、ADR-001（決定 9 の対策、未決定事項）、ADR-003 §7（印を残す場所）、ロードマップの v0.4.0 と v0.8.0 の依存（v0.7.0 を足す。ADR-005 の影響）、`docs/dele/README.md`、`loop/README.md`、`loop/CHANGELOG.md`、計測記録

## 検証コマンド

Git Bash で、リポジトリのルートから。

```bash
cd loop && uv sync --locked && uv run dele --version
uv run basedpyright
uv run pytest
uv run python -X warn_default_encoding -m pytest
cd ..
# 計測専用の未作成のディレクトリを使う。スクリプトは自分で作った store だけを消す
(
  set -e
  W="${LOCALAPPDATA:?}/dele-v040"
  mkdir "$W"
  uv run --locked --project loop python docs/dele/measurements/scripts/state_kill_test.py "$W/store" --rounds 200 --seed 20261220
  rmdir "$W"
)
git diff --name-only de9bb89 && git status --short --untracked-files=all
```

## 着手前の注意

- ADR-005 の承認の前に実装を始めない（計画の文書と spec-reviewer まで）
- 既定の置き場（`%LOCALAPPDATA%\dele`）は本版では作らない。試験は pytest の一時ディレクトリ、計測は `$LOCALAPPDATA/dele-v040/` を使い、終わったら消す
- 子プロセスの強制終了は、自分が起動した子プロセス（とその子孫）だけに使う
- `import _winapi`（試験でジャンクションを作る）が basedpyright の strict で通るかを、最初に確かめる

## スコープ外

- worktree、Worker、パッチの適用（v0.5.0）。制御ループ、`open` の step の照らし合わせと再開の手順を流すこと、人向けの報告、印の見せ方（v0.6.0）
- 規定回数の値と止める条件、ディスクと GPU の事前確認、人がやめると決めた task の状態（v0.7.0）
- 参照されない成果物と書きかけの消し方（GC）、成果物と DB の S3 への写し、置き場を移す手順（ADR-004）
- 作業ツリーのスナップショット、予算の項目、Best Checkpoint（ADR-005 §9）
- lease・heartbeat・fencing token（Worker を並べる段階）、スキーマの移行
- run・task を作るコマンド（v0.6.0 の制御ループが作る）

## 後のバージョンで扱う境界（メモ）

- Worker が同じ利用者の権限で動く間は、置き場のファイルを書き換えられる。置き場の守りは打ち間違いと既存のディレクトリの巻き込み、確かめた後のすり替えや写しに気づくためのもので、悪意のある Worker は防げない（ADR-003 の「候補のコードを OS で分離するか」）
- 置き場の守りを確かめるのは開くとき。長く開いたままの書き手（v0.6.0 の制御ループ）は、開いている間のすり替えに気づかない（Windows では開いたハンドルが親のディレクトリの名前の変更を止めるので起きにくい）。要れば、作用の前に確かめ直す
- OS のロックは DB の書き手だけを守る。書き手が止まった後（止められたときも、自分で止まったときも）に子孫（cargo・Worker・git）が残っていないことは、v0.6.0 の再開の前に確かめる（v0.7.0 のジョブオブジェクト。ADR-005 §6）
- 開くたびにイベントを最初から当て直す。イベントが増えて遅くなれば、写しの表からの読み出しかスナップショットを考える（PoC の 1 run は数百件の見込み。計測の 200 回のイベントの総数と当て直しの時間を記録する）
- Windows ではディレクトリを `fsync` できない（ADR-005 §5）
- `recorded_at` は壁時計なので戻り得る。順番は `seq` で決め、時刻は表示と記録のためだけに使う
- worktree を置き場の下に作るかは v0.5.0 で決める（v0.1.0 の spec の MAX_PATH のメモ）。作るなら、消す処理でリンクをたどらないことも要る
- プロセスが止まった後の再開を記録するイベント（`run.recovered` など）は v0.6.0 で決める（ADR-005 の未決定事項）
- 新しい dele が足した種類・値・項目や、上げた上限を超える中身を含む置き場は、古い dele では当て直せない（ADR-005 §8）

## 変更するファイル

- 新規: `loop/src/dele/state/__init__.py`、`location.py`、`init.py`、`model.py`、`machine.py`、`store.py`、`artifacts.py`、`lock.py`、`run.py`（コマンドの処理と表示）
- `loop/src/dele/config.py`（`state_dir_given`）、`loop/src/dele/paths.py`（リンクをたどらずに絶対パスにする関数）、`loop/src/dele/cli.py`（`state` のコマンド）
- 新規: `loop/tests/test_state_location.py`、`test_state_model.py`、`test_state_store.py`、`test_state_artifacts.py`、`test_state_lock.py`、`test_state_crash.py`、`test_state_cli.py`、
  強制終了の試験の子プロセス（`loop/tests/state_child.py`）と、正しいイベントの列の生成器（`loop/tests/state_gen.py`）
- `loop/tests/test_cli.py`（版の期待）、`loop/tests/test_config.py`・`test_paths.py`（`state_dir_given`）
- Linux で既存の試験が Windows の環境を前提にしていたため、`loop/tests/` の `test_cli.py`・`test_config.py`・`test_environ.py`・`test_process.py` の入力と期待値を OS に合わせる（評価器の実装は変えない）
- `loop/pyproject.toml`、`loop/uv.lock`（0.4.0）、`loop/README.md`、`loop/CHANGELOG.md`
- 新規: `docs/dele/measurements/scripts/state_kill_test.py`、計測記録と `docs/dele/measurements/data/` の出力
- `docs/dele/adr/005-state-store.md`（新規）、`001-scope-and-process.md`、`003-evaluator-trust-boundary.md`
- `docs/dele/roadmap/roadmap-dele-v0.1-v1.0.md`、`docs/dele/README.md`、`docs/dele/versions/v0.4.0/`
