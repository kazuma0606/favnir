# DELE v0.4.0 Tasks — 状態ストア

Date: 2026-12-18
Status: 計画（ADR-005 の承認待ち）

---

## T0: 事前確認

- [x] HEAD が v0.3.1 のコミット（`de9bb89`）で、未コミットの変更が本版の計画の文書（`docs/dele/versions/v0.4.0/`、`docs/dele/adr/005-state-store.md`）と `.claude/settings.local.json` だけ
- [x] `cd loop && uv run --locked pytest -q` が 801 passed（v0.3.1 の最後と同じ）
- [x] `git worktree list` が 1 行、C: の空きを記録の表に書く
- [x] spec-reviewer の指摘を spec・plan・tasks・ADR-005 に反映し、レビュー記録に書く（11 回。9〜11 回目は HIGH・MED が 0 で、LOW は文言の細部。11 回目の LOW の直しは文言だけなので、もう一度のレビューはしていない）
- [x] DELE のロードマップの版の表の v0.4.0 を「計画中」にし、冒頭の改訂の行に ADR-005 の起票を書く（`docs/dele/README.md` の現在地と ADR の表にも足した）
- [ ] ADR-005 の決定を人が承認した（承認の日付と、変えたところがあればその内容を記録に書く）
- [ ] `import _winapi` と OS ごとの呼び出し（`st_reparse_tag`・`st_nlink`・`msvcrt`・`fcntl`）の書き方が basedpyright の strict で通る（plan Step 0）

## T1: `model.py`（plan Step 1）

- [ ] 列挙型、`ArtifactRef`・`Event`・`StoredEvent`、ID の形と `new_id`
- [ ] 中身の形の確かめと正規化した JSON、step の `summary`（`precheck`・`evaluate`）、`validate_event` の 2 つの水準
- [ ] `precheck_summary`
- [ ] `EventError`・`TransitionError`（当たった前提の `rule`）・`DuplicateTaskKey`・`EventConflict`
- [ ] `test_state_model.py` のうち中身の形・`summary`・`precheck_summary`・正規化した JSON

## T2: `machine.py`（plan Step 2）

- [ ] 記録の型（回数を含む）と `StateModel`（辞書をその場で書き換える）
- [ ] `event_id_for`・`make_event`
- [ ] `plan`（ADR-005 §3 の表の前提、親子、PoC の制約、作業の順の前提（表の前提の後に 1 → 4 → 2 → 3 の順に確かめ、`rule` に入れる）、合格の条件、閉じ方の前提（`close-*`・`open-step` の `rule`）、`DuplicateTaskKey`）と `commit`
- [ ] `replay`、`notes_for_run`、`task_by_key`
- [ ] `state_gen.py`（後始末と通常の流れの 2 つの段。後始末は列の途中でも呼べる。`commit` を `succeeded` 以外で閉じるのはコミットが無いと確かめた形と取り消した形だけ、制御側が止めた形は後片づけの後に再開のときと同じ分かれ）、`test_state_model.py` の残り（前提の表、作業の順の前提（最初に当たった前提の `rule` を確かめる）、合格の条件と閉じ方の前提、最後の attempt が `passed` の task、再開の手順の並び（`error` の後に止まったもの、取り消した `commit` を含む）、`event_id`、生成器の列に 14 の種類が出ること）

## T3: `config.py`・`paths.py`、`location.py` と `lock.py`（plan Step 3）

- [ ] `state_dir_given` と、リンクをたどらずに絶対パスにする関数
- [ ] `StateContext`、`check_location`（規則 1〜5）
- [ ] 目印（消してから `"xb"`、形、`path`）、`check_entries`（種類、リンク、`st_nlink`、`lock` の 0 バイト）、使い始めてよい中身の確かめ、`open_location`
- [ ] `WriterLock`、`StateBusy`
- [ ] `test_config.py`・`test_paths.py` の追加、`test_state_location.py` のうち DB の要らないもの、`test_state_lock.py`

## T4: `artifacts.py`（plan Step 4）

- [ ] `put_bytes`・`put_file`（書きかけ、`fsync`、`sha256/<先頭 2 文字>/`、置き先の扱い（無い、合う、壊れている、リンク）、`PermissionError` のやり直し、例外のときの片づけ、上限、`name`）
- [ ] `check`・`verify_file`
- [ ] `test_state_artifacts.py`

## T5: `store.py`（plan Step 5）

- [ ] 接続（`Path.as_uri()` と `mode`、`autocommit`、`PRAGMA`、必ず閉じる）、開いたときに確かめる順、DDL と `meta` を 1 つのトランザクションで作る、スキーマの版
- [ ] `StateWriter`（ロック、当て直し、`append` の手順 1〜9、`WriterBroken`、`WriterHooks`）
- [ ] `read_state`、`verify`（6 つの確かめ）
- [ ] `test_state_store.py`

## T6: `init.py`、`run.py` と `cli.py`（plan Step 6）

- [ ] `init_store` の手順 1〜9（`after_mkdir` を含む）
- [ ] `dele state init`・`show`（`--json` は `dele.state.show/1`）・`verify`
- [ ] 終了コード（0・1・2・3・130、想定外の例外は 3、`init`・`verify` の (A) と (B)）
- [ ] `test_state_location.py` の残り、`test_state_cli.py`

## T7: 強制終了の試験とテストの見直し（plan Step 7・8）

- [ ] `state_child.py`（`pid`・`ready`・`seq`）と `test_state_crash.py`（止める所を決めた 3 か所、止める時刻を決めない試験を同じ置き場で 3 回、回ごとの判定）
- [ ] spec §テストの項目と、足したテストの照らし合わせ

## T8: バージョンと `loop/` の文書（plan Step 9）

- [ ] `pyproject.toml`・`uv.lock` を 0.4.0、`test_cli.py` の版の期待
- [ ] `loop/README.md`、`loop/CHANGELOG.md`

## T9: 型チェック、テスト、計測（plan Step 10）

- [ ] `basedpyright` 0 件、pytest（通常と `-X warn_default_encoding`）がすべて通る（skip の数と理由を記録の表に書く）、`uv sync --locked`、`dele 0.4.0`
- [ ] `state_kill_test.py` で同じ置き場を 200 回（20 回は起動中、180 回は `ready` の後）。食い違い 0、失ったイベント 0、`ready` の後に止めて 1 件以上確定した回が 150 回以上。最後の `seq` の差の内訳、回ごとの開き直しの時間とその時点のイベントの数（と最大）、イベントの総数と種類ごとの数、参照されない成果物と書きかけの数、`pid` が違った回数を記録する。出力を data に置き、計測記録を書く。置き場を消す

## T10: 文書（plan Step 11。完了時）

- [ ] ADR-005 の状態、ADR-001、ADR-003 §7
- [ ] ロードマップの v0.4.0 と v0.8.0 の依存（v0.7.0 を足す。版の表と v0.8.0 の節）、`docs/dele/README.md`

## T11: 最終確認と tasks.md の更新

- [ ] `git diff --name-only de9bb89` と `git status --short --untracked-files=all` に、`loop/` と `docs/dele/` のほかは `.claude/settings.local.json` だけ
- [ ] 本ファイルを COMPLETE にし、全チェックボックスを `[x]` にする。記録の表を埋める
- [ ] code-reviewer を実行し、指摘と対応をレビュー記録に書く
- [ ] 完了報告

---

## 完了条件（spec と 1 対 1）

| 完了条件 | タスク |
|---|---|
| ADR-005 の承認 | T0 |
| 決めること 1〜8 の実装とテスト | T1〜T7 |
| 同じイベントを 2 回追記しても状態が変わらない（すべての種類、開き直した後も） | T5、T7 |
| 途中でプロセスを止めても、最後に確定したイベントまでの状態が残る（`ready` の後に止めて確定した回が 150 回以上） | T7、T9 |
| 置き場の守り（本物のジャンクション） | T3、T6 |
| 事前検査の印を残して run ごとに引ける | T1、T2、T5、T7 |
| `basedpyright`、pytest（skip の数と理由） | T9 |
| `uv sync --locked`、`dele 0.4.0` | T8、T9 |
| `loop/` と `docs/dele/` 以外に差分が無い | T11 |
| 文書の更新 | T8、T9、T10 |

---

## 記録

| 項目 | 値 |
|---|---|
| T0 の時点の HEAD と C: の空き | `de9bb89`、54.83 GB（2026-12-18）。pytest 801 passed（199.71 秒）、`git worktree list` は 1 行 |
| ADR-005 の承認 | |
| 型チェックとテスト（skip の数と理由） | |
| 強制終了の試験（pytest） | |
| 計測（200 回） | |
| 差分の確かめ | |

### 計画との違い・実装の中で分かったこと

---

## レビュー記録

### spec-reviewer 1 回目（2026-12-18）: HIGH 2、MED 10、LOW 16

計画の確かめのために、SQLite 3.50.4 の読み取り専用の開き方（`mode=ro` で WAL を読める。無い DB は作らずに誤り。`-wal`・`-shm` は作られる）と、
ジャンクションの `lstat`（`st_reparse_tag` が `0xa0000003` で名前の代理のビットが立つ、`os.path.islink` は偽）を一時ディレクトリで確かめた。

| 指摘 | 対応 |
|---|---|
| HIGH-1 繰り返し起きる task・run のイベントの `event_id` が 1 回目と同じになり、2 回目が捨てられる | `event_id` を決まりで作る（一度きりは `<ID>:<種類>`、繰り返すものは `<ID>:<種類>:<回数>`）。store が `event_id_for` と比べる。全種類の 2 回追記と escalate → reopen の繰り返しの試験を足し、承認を求める範囲の 3 に入れた（ADR §4、spec 決めること 2・3） |
| HIGH-2 リンクをたどった後のパスを調べるので、ジャンクションの守りが効かない。「リンクの先に置く」がロードマップと食い違う | `Config.state_dir_given`（たどる前の絶対パス）の各部分を `lstat` し、名前の代理の再解析ポイントを拒否する。実体（`st_dev`・`st_ino`）とたどった後のパスを目印と `meta` に書いて開くたびに比べる。「リンクの先に置く」を消した。`config.py`・`paths.py` を変更するファイルに足し、拒否の試験はメッセージまで確かめる（ADR §1、spec 決めること 1） |
| MED-1 作った後に、リポジトリとの重なりを確かめ直すことが書かれていない | 規則 3 にリポジトリとの重なりを入れ、`init` の手順 3 で規則 1〜5 をすべて確かめ直す。`after_mkdir` で作った直後のすり替えの試験を足した |
| MED-2 合格の条件に穴（却下の後の評価、複数の評価、評価の結果の意味、評価の後のコミットの失敗） | 合格の条件を 3 つにし、`evaluate` の結果の意味（`succeeded` = pass）を決めた。条件を 1 つずつ崩す試験を足した（ADR §3、spec 決めること 2） |
| MED-3 step を attempt の中にしか置けず、v0.6.0 の「記録 → 削除 → 報告」とぶつかる | 外への作用は attempt の中の step だけにし、`attempt.finished` を `cleanup`・`report` の後に置く。再開の順（step を閉じる → `cleanup` → `aborted`）を書いた。run の step は要るようになったら足す（ADR §3、却下した選択肢） |
| MED-4 印の確かめが `RULES` に結びつき、後の版で当て直しが壊れ得る | `RULES` との突き合わせは追記のときだけ（`validate_event` の 2 つの水準）。ADR §8 に版を上げるもの・上げないものを書いた |
| MED-5 候補から来る文字列（制御文字、多い印）で印の記録が失敗し得る | `precheck_summary` で逃がして切り詰め、20 件と総数にする。`detail` などの文章の項目は制御文字を拒否しない（表示のときに逃がす）。`precheck.json` の参照を必須にし、却下の規則を残す |
| MED-6 読み手が DB を作り得る。読み取りが 1 つのトランザクションにならない | 読み手は `mode=ro`、書き手は `mode=rw`、作るのは `init` の `mode=rwc` だけ。`autocommit=True` で `BEGIN` を自分で出す。`show`・`verify` で `state.db` ができない試験を足した |
| MED-7 DB を作る途中で止まると、`init` をやり直しても直らない | DDL と `meta` を 1 つのトランザクションで書き、表の無い DB は作りかけとして続きを作る。目印は `.dele-state.tmp` と `os.replace` で書く |
| MED-8 `verify` の確かめ 2（`meta` と目印）が、開くときの誤り（2）に先に当たる | `verify` は `meta` と目印の食い違いを食い違い（1）として報告する。目印が無い・形が違うのは 2 |
| MED-9 強制終了の試験の読み取り（出力のためこみ、読み切り）、venv のランチャー、ロックが外れるまでの遅れ | `flush=True` と `pid` の出力、`kill_tree`（`taskkill /F /T`）、EOF まで読んで最後の半端な行を捨てる、ロックを 10 秒までやり直す（spec 決めること 8、plan Step 7） |
| MED-10 重複配送を呼び出し側が見分けられない | `task_by_key` と、既にある `task_id` を持つ `DuplicateTaskKey` を足した。Worker の結果の 2 回目は同じ step の `event_id` で見分ける（ADR §4） |
| LOW-1 `init` がロックの前に中身を見ない（他人のディレクトリに `lock` を残す） | 中身を見てからロックをつかむ。使い始めてよい中身を「空・目印・0 バイトの `lock` と `.dele-state.tmp` だけ」にした |
| LOW-2 置き場の中の項目（`artifacts` など）がリンクでないことを確かめていない | 開くたびに種類とリンクでないことを確かめる。試験を足した |
| LOW-3 `FILE_ATTRIBUTE_REPARSE_POINT` だけで見るとリンクでないものも拒否する。環境変数の値の正規化 | 名前の代理のビット（`0x20000000`）で見る。値は正規化してから比べ、無い・相対は飛ばす |
| LOW-4 basedpyright の strict で OS ごとの属性が見つからない | `sys.platform` で分けると書き、plan Step 0 で `_winapi` を含めて先に確かめる |
| LOW-5 `msvcrt.locking` の位置、書かないこと、継承、同じプロセスの 2 つ目 | 決めること 5 に書き、試験を足した |
| LOW-6 Windows の `os.replace`・`unlink` の `PermissionError`、`sha256/<先頭 2 文字>/` の作成 | 1 秒ほどやり直す。ディレクトリを作って確かめる手順を足した |
| LOW-7 予算・時間の上限で途中で止める理由が無い。`timeout` を数えることの見直し | `AbortReason.limit` を足し、`timeout` は v0.7.0 で見直す余地を書いた |
| LOW-8 人がやめると決めた task の状態が無い | ADR の未決定事項とスコープ外に書いた（v0.7.0 で種類を足す。版は上げない） |
| LOW-9 落ちた後の再開を記録するイベントが無い | ADR の未決定事項と後の版の境界に書いた（v0.6.0） |
| LOW-10 `run.started` に評価の条件が無い | `dele_version`（必須）と `evaluator_commit`（任意）を足した |
| LOW-11 CLI の細部（130、想定外の例外、表示の失敗、当て直しの誤り、`show/1` の項目） | 決めること 7 に書き、試験を足した |
| LOW-12 `bool` を整数とみなす、対になっていないサロゲート、`events.artifacts` と `event_artifacts` | 中身の確かめと `verify` の 5 に足した |
| LOW-13 ADR と spec の小さな食い違い（既にある置き先、壊れた置き先の置き換え、TEMP・TMP） | ADR §1・§5 を spec にそろえた |
| LOW-14 plan の順序（Step 3 が Step 5 の DDL を要る） | Step 3 は DB を除き、`init` の手順は Step 6 で組み立てる |
| LOW-15 計測の置き場（毎回新しいか同じか）、失ったイベントの定義、子の置き場所、skip の記録 | 同じ置き場で 200 回、失ったイベントを定義、子は `loop/tests/state_child.py`、T9 に skip の数と理由を書く |
| LOW-16 OS のロックが守る範囲、Transactional Outbox と ACK | ADR §6 に書いた |

### spec-reviewer 2 回目（2026-12-18）: HIGH 0、MED 7、LOW 15

1 回目の HIGH の 2 件は、直し方が正しいと確かめられた。2 回目の指摘の多くは、1 回目の直し（跡を許す、実体で縛る、合格の条件）から生まれた穴と、承認を求める範囲の漏れ。

| 指摘 | 対応 |
|---|---|
| MED-1 事前検査の後に候補を変えた attempt（precheck → apply → evaluate）が合格になる | 合格の条件 2 に「最後の precheck と最後の evaluate の間に始めた step は evaluate だけ」を足した。何も変えない候補は v0.6.0 の `no_change` で守ると書いた。2 つの試験を足した |
| MED-2 再開の手順が `aborted` に決め打ちで、コミット済みの attempt も中断にする。`open` の step が無い場合が抜けている | 再開のときは、step を閉じた後、合格の条件を満たせば `cleanup`・`report` の後に `passed`、満たさなければ `cleanup` の後に `aborted`。`open` の step が無くても同じ手順（ADR §3）。並びの試験を足し、承認の範囲 3 に入れた |
| MED-3 `init` が、途中の跡の `lock`・`.dele-state.tmp` をリンクかどうか確かめる前に開いて上書きする。`-wal`・`-shm` が項目に無い | 項目の確かめ（種類、リンク、`st_nlink` が 1、`lock` は 0 バイト）をロックの前に移し、`.dele-state.tmp`・`-wal`・`-shm`・成果物のファイルを足した。`.dele-state.tmp` は消してから `"xb"` で作る。ハードリンクの試験を足した |
| MED-4 実体（`st_dev`・`st_ino`）で縛ると、バックアップから戻した置き場も開けない | 実体では縛らず、作った場所のパスだけで縛る（同じ場所に戻したバックアップは開ける。移す手順は S3 に写す版）。却下した選択肢に書き、承認の範囲 7 に結果を書いた。目印と `meta` から `device`・`inode` を外した |
| MED-5 構想書 §5 の Checkpoint（Recovery・Validated・Best）との対応が無い | ADR §9 に対応の表、スナップショットと予算の項目は後の版、RPO と RTO の測り方を書いた。影響の節に ADR-001 の「Checkpoint のスキーマ」をどこまで扱ったかを書いた |
| MED-6 承認を求める範囲に、後の版を縛る決定が漏れている | 「§1〜§9 はすべて縛る。とくに見てほしいもの」に変え、9 項目にした（§5 の順序、再開の手順、PoC の制約、Worker は DB を開かない、中身の必須の項目と上限、`key` の一意の範囲、場所の縛りの結果、Checkpoint） |
| MED-7 時刻を決めずに止める試験と計測が、書いている最中を一度も止めずに通り得る | 子が `ready` を書き、計測は 180 回を `ready` から 0〜1000 ミリ秒、20 回を起動中に止める。pytest は `seq` を 1 行書いた後に止める。回ごとの基準 `B`・`L` を決め、完了条件に「`ready` の後に止めて 1 件以上確定した回が 150 回以上」を足した |
| LOW-1 ADR の `event_id` の形が「種類」、spec は「種類の後半」 | ADR を「種類の後半」にそろえた |
| LOW-2 理由 2 が言い過ぎ。種類を足すときの決め方 | 「`make_event` で作る限り」に限った。§8 に「一度きりか繰り返すかも決める」を足した |
| LOW-3 `COMMIT` の例外の後に同じ書き手でやり直すと、誤った知らせになる | `COMMIT`・`ROLLBACK` の例外の後は `WriterBroken` で以降の追記を拒み、開き直してやり直す。`max(seq)` の確かめを同じ `event_id` の確かめより前に移した |
| LOW-4 run の step を「種類を足すだけ」と書くのは §8 と食い違う | 「新しい種類（例: `run.step_started`）として足す」に直した |
| LOW-5 規則ごとにどちらのパスに当てるか。`..` の扱い、設定ファイルの基準 | 規則 4 は `state_dir_given`、ほかは `state_dir` と書いた。`C:\a\junc\..\state` を拒否することを試験の期待値にした。設定ファイルの基準を書いた |
| LOW-6 `mkdir(parents=True)` が中間のディレクトリを残す | 親があることを求めて置き場だけを作る。作った直後の確かめで拒否したときは消さない |
| LOW-7 読み手の確かめの順（0 バイトの DB が 3 になる） | 表の有無 → `journal_mode` → `format` → 目印、の順を書いた |
| LOW-8 閉じていない接続が `ResourceWarning` で試験を落とし、Windows のハンドルが片づけを止める | 接続は `contextlib.closing` などで必ず閉じる、と spec と plan に書いた |
| LOW-9 URI の作り方 | `Path.as_uri()` に `?mode=…` を足す。空白・`#`・`%`・日本語の名前の試験を足した |
| LOW-10 `init_location` を置くモジュールが互いに import し合う | `state/init.py` の `init_store` にし、変更するファイルに足した |
| LOW-11 「段ごとにテストを通す」と、テストを最後にまとめた Step 8 が合わない | Step 1〜7 に段ごとのテストのファイルを書き、Step 8 は照らし合わせだけにした |
| LOW-12 `key` の一意は run の中だけ | ADR §4 と承認の範囲 4 に、run をまたいだ重複は v0.6.0 の制御側が防ぐと書いた |
| LOW-13 成果物のファイルと `.part` がリンクでないことを確かめていない | 読むとき（置き先が既にあるとき、`verify`）に通常のファイルでリンクでないことを確かめる。試験を足した |
| LOW-14 長く開いたままの書き手は途中のすり替えに気づかない | 後のバージョンで扱う境界に書いた |
| LOW-15 細部（`precheck.json` の数え方、POSIX の `start_new_session`、古い dele で開いたとき、モデルを写す費用、実体の取り方） | `precheck.json` は「その名前のものがちょうど 1 つ」、子は `Popen[bytes]` と `start_new_session=True`、ADR §8 と表示に古い dele のことを書いた、モデルの辞書はその場で書き換える。実体の確かめは MED-4 で外した |
| 過剰な設計 1: 成果物の参照を 3 か所に持つ | `events.artifacts` の列と `artifacts` の表を外し、`event_artifacts`（`size` つき）だけにした |
| 過剰な設計 2・3: `meta` が目印と同じ実体とパスを持つ、実体の縛り | `meta` は `format`・`store_id`・`created_at` だけにした。実体の縛りは外した |
| 過剰な設計 4: 写しの表 5 つと `verify` の 4 | 残した（ADR の却下した選択肢に理由がある）。承認のときに人に確かめる |

### spec-reviewer 3 回目（2026-12-18）: HIGH 1、MED 2、LOW 15

2 回目の対応のうち、`init` の手順の順番（途中で止まった跡の 4 通りと 2 つの `init` の同時実行をたどった）、パスで縛ること、消し忘れが無いことは確かめられた。

| 指摘 | 対応 |
|---|---|
| HIGH-1 合格の条件がコミットを求めないので、評価の後・コミットの前に止まると、再開で `passed` になり作業ツリーを消して変更が失われる | 条件 3 を「最後の評価より後に `commit` があり、最後の `commit` が `succeeded`」にし、コミットの無い合格を無くした。再開のときに続けてコミットしない理由（子孫が作業ツリーを書き換えたかもしれない）を書いた。試験を足し、承認の範囲 2・3 に入れた |
| MED-1 条件 2 が、不合格の評価の後の評価のやり直しも通す（ときどき落ちるテストの判断を状態機械が先取りする） | 間の評価は `error` か `abandoned` だけにした。v0.6.0 で人が許すと決めたら前提を変える。試験を 2 つ足した |
| MED-2 生成器が状態だけで決めるので、step が 1 つも終わらない列しか出ない | 生成器を「開き直した直後の後始末」と「その後の通常の流れ」の 2 つの段に分けた。14 の種類がすべて出ることを試験で確かめ、計測に種類ごとの数を記録する |
| LOW-1 `os.scandir` の `DirEntry.stat()` は Windows で `st_nlink` が 0 | 項目ごとの `os.lstat` を使い、`DirEntry.stat()` は使わないと書いた |
| LOW-2 規則 4 の `lstat` が「無い」以外で失敗したとき。規則 5 の試験が無い | `FileNotFoundError` は無いとみなして続け、ほかは `ConfigError`。規則 5 と `PermissionError` の試験を足した |
| LOW-3 `open_location` が項目を確かめる前に目印を開く | 規則 → 有無 → 項目 → 目印の順にした |
| LOW-4 目印の消去と置き換えの `PermissionError` | 成果物と同じく 1 秒ほどやり直す |
| LOW-5 `state.db` が無いと `mode=ro` の接続の誤りで 3 になる | 接続の前にファイルの有無を見て「作成が途中です」（2）にする。試験を足した |
| LOW-6 ADR が成果物のファイルにもハードリンク 1 つを求める | ADR から外した（置き換えるだけなので問わない） |
| LOW-7 `verify` で成果物のファイルがリンクだったときの終了コード | `put` は `ConfigError`、`verify` は食い違い（1）と書き分けた |
| LOW-8 `attempt.finished` の前に要る step の書き方が 2 か所で違う | 「`cleanup`（と、あれば `report`）の後」にそろえた（流れの決まり） |
| LOW-9 `notes` の表の列、「各行に回数」 | `notes` に `run_id`・`task_id`・`attempt_id` を足し、回数は `runs`・`tasks` だけと書いた |
| LOW-10 §9 の保存の時点の対応の抜け | 変更の完了 = `apply` の `step.finished`、評価の完了 = `evaluate` の `step.finished`、一定時間ごとの保存は要らない、と書いた |
| LOW-11 評価の後に置く step の種類を足すと合格の条件が変わる | ADR §3 と §8 に「版を上げる」と書いた |
| LOW-12 v0.8.0 の再開は v0.7.0 の子孫の確かめにも依存する | ADR の影響に書き、完了時にロードマップの v0.8.0 の依存に v0.7.0 を足す（spec の完了条件、plan Step 11、T10） |
| LOW-13 開き直しの時間の最大が、終わり近くの回で決まる | 回ごとに、開き直しの時間とその時点のイベントの数を組にして記録する |
| LOW-14 承認を求める範囲に、HIGH-1・MED-1 の結論、ロードマップから広げたもの、受け入れる危険が無い | 範囲 2・3・7 に足した |
| LOW-15 完了条件の表の印の行に T5 が無い | 足した |

### spec-reviewer 4 回目（2026-12-18）: HIGH 0、MED 3、LOW 6

MED の 3 件は、合格の条件と再開の手順が「最後の」事前検査と評価だけを見ることから来る穴。つぎはぎをやめ、「1 つの attempt は 1 つの候補を 1 回だけ試す」という考え方から決め直した。

| 指摘 | 対応 |
|---|---|
| MED-1 間に事前検査を挟むと、不合格の後の評価のやり直しが通る。attempt の中の却下・不合格が数えられない | 合格の条件 1 を「作業の step（`cleanup`・`report` のほか）がすべて `succeeded`」にし、「不合格で閉じる条件」（作業の step に `failed` があれば `failed` だけ）を前提に足した。試験を足し、承認の範囲 2 に書いた |
| MED-2 評価だけのやり直し（`error`・`abandoned` の後）を許すと、候補が原因の `error` が数えられず、評価で動いた候補のコードが残した作業ツリーで評価し直し、`abandoned` の後は流れで起きない | 評価はちょうど 1 つで、その直前が `precheck`。やり直しは新しい attempt にする。step の状態は道具の判定のままで、候補が原因かどうかは attempt の理由で持つと書いた。同じ attempt の中のやり直しを許すなら版を上げる。却下した選択肢に足した |
| MED-3 再開の手順が、不合格が決まった attempt も `aborted`（数えない）にする | 再開の手順に「作業の step に `failed` があれば `failed`」を足した（不合格は止まった時刻によらず数える）。生成器の段 (a)、試験、承認の範囲 3 も直した |
| LOW-1 `step.abandoned` は段 (a) だけが出すので、プロセスの中の列に出ない。14 の種類の試験の置き場所が spec と tasks で違う | 段 (a) を列の途中でも呼べると書いた。14 の種類の試験は生成器と同じ `test_state_model.py`（T2）にそろえた |
| LOW-2 `interrupted` は数えないので、候補のコードが制御側を止めると数えないやり直しが続く | ADR §3 と未決定事項、承認の範囲 2 に「続けて `interrupted` になったときに止める条件を v0.7.0 で決める」と書いた |
| LOW-3 承認の範囲に §5 の受け入れる危険とロードマップの変更が無い | 範囲 3 に電源断と Windows のディレクトリの `fsync` を、範囲 10 にロードマップの v0.8.0 の依存の変更を足した |
| LOW-4 範囲 5 が「変えると版が上がる」と §8 より広い。範囲 1 に「表の形を変える」が無い | 範囲 5 を「必須の項目を足す・変える・消す、上限を下げる」に、範囲 1 に「表の形を変える」を足した |
| LOW-5 同じ中身の成果物は名前が同じなので、`after_artifact_placed` で止めても参照されない成果物が増えないことがある | 差し込み口で止める回の成果物は、中身に乱数を入れると書いた |
| LOW-6 T9 に種類ごとの数と、参照されない成果物・書きかけの数が無い | T9 に足した |

### spec-reviewer 5 回目（2026-12-18）: HIGH 0、MED 2、LOW 5

v0.5.0〜v0.8.0 で実際に起きる並び（正しい変更、壊れたパッチ、却下、判定できない、評価の fail と error、何もしない、時間切れ、重複配送、途中で落ちる 4 通り）が、決め直した規則どおりに閉じることが確かめられた。

| 指摘 | 対応 |
|---|---|
| MED-1 合格の条件を満たした attempt を、`aborted`・`failed` で閉じられる（止め方によってコミットが 2 つになる） | 「合格で閉じる条件」（合格の条件を満たす attempt は `passed` だけ）を前提に足した。試験を足し、承認の範囲 2 に書いた |
| MED-2 再開の手順が、止まる前に記録した `error` の step を持つ attempt を必ず `interrupted` にする | 「照らし合わせより前に記録された `error` があれば、止まらなかったときと同じく原因から `failed` か `aborted`（`environment`）」を足した。生成器の段 (a)、試験、承認の範囲 3 も直した |
| LOW-1 事前検査と評価の間に step を置くと合格できなくなるのに、版を上げるきっかけの例に無い | 例に足し、評価の前の用意と確かめは `precheck` より前に置くと書いた |
| LOW-2 作業ツリーを attempt ごとに作ることが、v0.5.0 の未決定を先取りしている | ADR の未決定事項に、使い回すなら task の単位の作用の種類を足すこと、理由との関係を v0.5.0 で決めることを書いた |
| LOW-3 `passed` の attempt の後に、新しい attempt を始められる | `attempt.started`・`task.escalated` の前提に「最後の attempt が `passed` でない」を足し、再開の手順に `task.passed` を書くことを足した |
| LOW-4 Validated の「その `commit` の step」が 1 つに決まらない | 条件 3 を「`commit` の step がちょうど 1 つ」にした（tasks.md のチェックもその 1 つのコミットに入れる） |
| LOW-5 言葉の食い違い（「中断」、「後片づけ・報告」、「失敗した」、`candidate_error` の範囲） | 「`failed`・`error`・`abandoned`」「後片づけ（`cleanup`・`report`）」「`succeeded` 以外で終わった」に直し、`candidate_error` を「評価器と事前検査の `error`」に広げた |
| 完了時のロードマップの更新は、版の表と v0.8.0 の節の両方 | plan Step 11 と T10 に書いた |

### spec-reviewer 6 回目（2026-12-19）: HIGH 0、MED 2、LOW 6

5 回目の対応（閉じ方の条件が同時に満たせないこと、再開の分かれと前提の表が合うこと、`passed` の後に書けるのは `task.passed` だけ）は確かめられた。
MED の 2 件は、閉じる時点の条件だけで守ろうとしたことから来る穴。step を始めるときの前提（作業の順の前提）で守る形に決め直し、合格の条件を「`commit` の step が `succeeded`」の 1 つにした。

| 指摘 | 対応 |
|---|---|
| MED-1 コミットの後に作業の step を始めると、合格で閉じる条件から逃げられる。評価より前のコミットを数えない | `step.started` の前提に作業の順の前提（作業の step が `succeeded` 以外で終われば後は後片づけだけ、`evaluate` は 1 つだけで直前が通過した `precheck`、`commit` は通過した `evaluate` の直後だけ、`evaluate`・`commit` の後は後片づけだけ）を足した。`commit` は多くても 1 つで、合格の条件は「`commit` が `succeeded`」になった。試験を前提ごとに書き直した |
| MED-2 再開の「照らし合わせより前に記録された `error`」が記録から見分けられず、再開の途中でもう一度止まると結果が変わる | 照らし合わせで `step.finished` を使うのは、止まらなかったときと同じ材料で確かめられたときだけにし、確かめられなければ `abandoned`（開いたままの `precheck`・`evaluate` は `abandoned`）。そのうえで閉じ方を記録だけから決める（`error` は出どころを問わない）。step の間で止まった場合も `interrupted` の括弧書きに入れた |
| LOW-1 「tasks.md のチェックもその 1 つのコミットに入れる」が v0.6.0 を先取りし、ロードマップと食い違い得る | 「入れ方は v0.6.0 で決める」に変え、選択肢（評価の前に付けておく、別のコミットにする（版を上げる））を書いた |
| LOW-2 制御側が途中で止めた step（`manual`・`limit`）の閉じ方が無い | `abandoned` を、終わりを確かめられなかった step と制御側が途中で止めた step に使う、と書いた。`timeout` は `worker` の `failed` |
| LOW-3 `timeout` を `aborted` の側へ移すときに要ること | `worker` の step を `error` で閉じ、`AbortReason` に `timeout` を足し、`FailReason` の `timeout` は消さずに使わなくする（消すなら版を上げる）と書いた |
| LOW-4 plan と tasks のテストの一覧に、5 回目で足したテストが無い | plan Step 2 と T2 に足した |
| LOW-5 承認の範囲に、作業ツリーを attempt ごとに作る前提が無い | 範囲 2 に書いた（使い回すなら v0.5.0 で決め直す） |
| LOW-6 attempt が無いときの「最後の attempt」、spec の空行 | 「attempt が無いときは `passed` でないとみなす」を ADR と spec に書いた。空行を直した |
| （自分で見つけたもの）再開のときに続けてコミットしないことは、再開を記録するイベントが無いので前提では守れない | ADR に「流れの決まりで守る（再開の手順は後片づけから始めるので、その後は前提 3 で `commit` を始められない）」と書いた |

### spec-reviewer 7 回目（2026-12-19）: HIGH 0、MED 1、LOW 7

6 回目の対応（作業の順の前提で当たる規則が一つに決まること、ADR-002 の 9 シナリオ、`commit` のまわりの 4 通りの止まり方、評価の後・コミットの前に止まった attempt）は確かめられた。
MED の 1 件は、「コミットがある ⇔ `commit` の step が `succeeded`」を状態機械では守れないことから来る穴。流れの決まりとして ADR に書いた。

| 指摘 | 対応 |
|---|---|
| MED-1 コミットがあるのに `commit` の step を `succeeded` 以外で閉じる道（Ctrl+C・`limit`、再開のときに git が答えない、参照が動いた後の `failed`）が残り、次の attempt がもう一度コミットし得る | ADR §3 に「`commit` の step の閉じ方」を足した（どの道で閉じるときも閉じる前にコミットがあるかを確かめる。あれば `succeeded`、中身が意図と違えば step の中で取り消してから `failed`。`succeeded` 以外はコミットが無いと確かめたときだけ。制御側は `commit` を途中で止めない。確かめられなければ開いたままにして止まり、run は `running` のまま残る。`intent` に親と tree を入れる）。前提の表の `step.abandoned`、却下した選択肢、未決定事項、spec の承認の範囲 2・3、状態機械の節、生成器の段 (a)・(b) もそろえた |
| LOW-1 「記録だけで決まる」が v0.6.0 への制約として書かれていない | 原因は step の `summary` と成果物だけから 1 つの関数で決め、止まらなかったときと再開のときで同じ関数を使う。環境を調べた結果は `summary` の任意の項目に残す（ADR §3、承認の範囲 2） |
| LOW-2 「評価の前の確かめは `precheck` より前」が縛りすぎで、計測の直前の確かめが弱くなる | 外に作用する用意だけを `precheck` より前の作業の step に置き、読むだけの確かめは `evaluate` の step の中で行う（止めたら `evaluate` の `error`）と書き分けた |
| LOW-3 承認の範囲 2 の「`evaluate`・`commit` の後は後片づけだけ」が規則 4 と食い違う。規則 3 に「その attempt の中で」が無い | 範囲 2 を「`evaluate` の後は `commit` と後片づけだけ、`commit` の後は後片づけだけ」にし、規則 3 に「その attempt の中で」を足した（ADR・spec） |
| LOW-4 生成器の段 (b) の「`step.abandoned` の後に `aborted`」が閉じ方の前提と合わない場合がある | 閉じ方の前提のとおり（`commit` が `succeeded` なら `passed`、作業の step に `failed` があれば `failed`、ほかは `aborted`）と書き、`commit` は途中で止めないと書いた |
| LOW-5 状態機械の試験の抜け、拒否の試験でどの規則を見るか | `precheck`（`succeeded`）→ `cleanup` → `evaluate`、`apply`（`abandoned`）→ `apply`、作業の step が `abandoned` の attempt を `failed`・`aborted` で閉じる試験を足した。前提は 1 → 4 → 2 → 3 の順に確かめ、最初に当たった前提を `TransitionError` の `rule` に入れて試験で確かめる（spec・plan・tasks） |
| LOW-6 `commit`・`worker` の `failed` に当てる `FailReason` の値が無い。§9 の「版は上げない」の範囲 | 値は v0.6.0 で足す（版は上げない）と書いた。§9 を「任意の項目として足すなら版は上げない。必須にするなら上げる」にした |
| LOW-7 字の誤り（「止まったものは 再開の手順が」） | 直した |

### spec-reviewer 8 回目（2026-12-19）: HIGH 0、MED 2、LOW 13（報告の見出しは LOW 12 だが、項目は LOW-1〜LOW-13）

7 回目の対応（`commit` の step の閉じ方が 3 つの道を塞ぐこと、開いたまま止まったとき run が `running` のまま残ることと前提の表が矛盾しないこと、生成器と閉じ方の前提）は確かめられた。

| 指摘 | 対応 |
|---|---|
| MED-1 作業の順の前提の試験の期待値が、確かめの順（1 → 4 → 2 → 3）と合わない（`evaluate`（`error`）→ `evaluate` は `order-1`、`evaluate`（`succeeded`）→ `evaluate` は `order-4`、`evaluate`（`failed`）→ `commit` は `order-1`）。前提 2 の「まだ `evaluate` が無く」は最初に当たる前提にならない | spec の試験を、最初に当たる前提ごとの一覧（`order-1`〜`order-4`、`open-step`）に書き直した。前提 2 の「まだ `evaluate` が無く」は 4 と重なるので消し、「2 つ目の `evaluate` は 4 で、2 つ目の `commit` は 1 か 3 で始められない」と書いた（ADR・spec） |
| MED-2 `commit` の中身が意図と違うとき、原因によらず `failed`（数える）にしている | 取り消したと確かめてから、原因に応じて `failed` か `error`（書き手の子孫や利用者のフックが書き換えたときなど）で閉じる、とした（ADR §3、承認の範囲 3） |
| LOW-1 前提 2 に「その attempt の中で」が無い | 足した。前の attempt を `precheck` の後に閉じ、次の attempt を `evaluate` から始める試験（`order-2`）を足した |
| LOW-2 期待する tree をどの step で作るかが無い | `commit` より前の step（`apply` か `evaluate`）が作って `summary` に記録したものを使う、と書いた。ロードマップ v0.6.0 の「評価した作業ツリーと記録するコミットの中身を一致させる」と結び付けた |
| LOW-3 `commit` を開いたまま自分で止まるとき、固まった git が残る | git に時間の上限を付け、超えたら git を止めて止まったと確かめてからコミットがあるかを確かめる、と書いた。§6 と影響の節の子孫の確かめを「書き手が止まった後（止められたときも、自分で止まったときも）」に広げ、git を足した |
| LOW-4 確かめが永久にできないときの抜け道と、承認の範囲 | 未決定事項（v0.6.0）に照らし合わせの結果の分け方と人が直して再開する手順を足した。承認の範囲 3 に「run は `running` のまま残り、git が答えるまで新しい run を始められない」を足した |
| LOW-5 ディスクの空きの不足は `environment` ではなく `limit`（ADR-004 の `T_abort`） | 原因の関数は `failed`（`candidate_error`）・`aborted`（`environment`）・`aborted`（`limit`）のどれかを返す、とそろえた（ADR §3、承認の範囲 2・3、生成器の段 (a)、試験） |
| LOW-6 読むだけの確かめで止めたときと「step の結果の意味」 | `evaluate` の行に「読むだけの確かめで止めたときも `error`（`verdict` は `error`）。確かめは step の中で待ってやり直してよい」を足した。spec の `evaluate` の `summary` にも書いた |
| LOW-7 生成器と再開の試験に、取り消した `commit` の形が無い。(b) に後片づけが無い | 段 (a) と再開の並びの試験に「取り消して `step.finished`（`failed`・`error`）」を足した。段 (b) を「`step.abandoned` の後、後片づけの step の後に」にした |
| LOW-8 `error` のある attempt を制御側が止めるときの閉じ方 | 原因の関数は制御側が止めるときも使う、制御側が止めた attempt は再開のときと同じ分かれで閉じ、どれでもなければ `aborted`（`manual`・`limit`）、と書いた。段 (b) もそろえた |
| LOW-9 作業の順の前提のほかの拒否が同じ `rule` を共有している | `open-step`・`close-commit`・`close-failed`・`close-passed` を決め、閉じ方の前提はこの順に確かめる、表の前提を作業の順の前提より先に確かめる、と書いた。閉じ方の試験に `rule` を足した |
| LOW-10 ADR が頼る項目（`intent` の親と tree、コミットの ID）が v0.4.0 では無制限で、v0.6.0 で必須にすると版が上がる | §9 に「v0.6.0 で必須にするなら版を上げる（それより前に本当の run は無いので、置き場を作り直す）」と書いた。§8 の古い dele で開けない例を「種類・値・項目」にした |
| LOW-11 dele の版が変わった後の再開で「同じ関数」が成り立たない | 未決定事項（v0.6.0）に足した（版が違えば再開しないか、`run.resumed` に任意の `dele_version` を足すか） |
| LOW-12 attempt の外の作用の例に ADR-004 の掃除が無い | 「run 全体の報告（v0.6.0）や ADR-004 のタスク開始前の掃除（v0.7.0）」にした |
| LOW-13 tasks.md のチェックの入れ方の選択肢 | 「`commit` の step の中で付けて期待する tree に含める（版は上げない）」を足し、「評価の前に付けておく」に事前検査との関係を書き添えた |

### spec-reviewer 9 回目（2026-12-19）: HIGH 0、MED 0、LOW 12

8 回目の対応（試験の期待値と確かめの順、閉じ方の `rule` の順、`commit` の取り消し・git の時間の上限・期待する tree、原因の関数と制御側が止めた attempt の閉じ方、§8・§9）は確かめられた。HIGH・MED は無くなった。

| 指摘 | 対応 |
|---|---|
| LOW-1 「2 つ目の `evaluate` は 4 で拒む」が試験の期待値（`evaluate`（`error`）→ `evaluate` は `order-1`）と合わない。前提 4 の「3 の `commit`」が「3 を満たす `commit`」とも読める | 「1 か 4 で」（spec は「前の `evaluate` が `succeeded` なら 4、ほかなら 1」）にした。前提 4 を「後片づけの step と `commit`（始められるかは 3 で決める）」にした（ADR・spec） |
| LOW-2 前提 3 の「その attempt の中で」の試験が無い | 「前の attempt を `evaluate` の後に `aborted` で閉じ、次の attempt を `commit` から始める → `order-3`」を足した |
| LOW-3 期待する tree を取る所の規則が、tasks.md のチェックを `commit` の中で付ける選択肢と合わない | 「前の step の `summary` に記録した tree（tasks.md のチェックを `commit` の中で付けるなら、それに決まった変更を足したもの）」にした |
| LOW-4 「`evaluate` が評価した作業ツリーから作る」の例が、ロードマップ v0.5.0 の「Worker のパッチを使う」と食い違い得る | その例を消して `apply` の例だけにし、「コミットは期待する tree から作り、評価の後の作業ツリーからは作らない」と書いた |
| LOW-5 取り消しの後・`step.finished` の前に止まると、再開の結果が変わる | 「結果は変わらない」の主張を「step を閉じた後の分かれは」に限った（ADR・spec）。未決定事項に穴と案（取り消す前に印の参照を残す。v0.6.0）を書いた |
| LOW-6 `precheck`・`evaluate` のほかの step の `error` にも `candidate_error` を返せる書き方 | `candidate_error` を返せるのは `precheck`・`evaluate` の `error` だけ、ほかの step の `error` は `aborted`（`environment`・`limit`）だけ、と書いた。生成器の段 (a)・(b) の選び方もそろえた |
| LOW-7 版の違う記録の再開の選択肢が、プロセスが落ちた後の再開を扱えていない | 効くのは落ちた後の再開だと書き、選択肢を「書き手が書き始めるイベント（`run.resumed`、置くなら `run.recovered`）に任意の `dele_version` を足すか、`run.started` の版と比べて違えば再開しないか」にした |
| LOW-8 git の「止まったと確かめる」は、v0.7.0 のジョブオブジェクトの前には確かでない | v0.7.0 より前は止まったと確かめられなければ「確かめられない」として開いたままにする（子孫の危険は受け入れる）、Ctrl+C が git に届き得ることも閉じる前の確かめで扱う、と書いた |
| LOW-9 再開の並びの試験に、取り消して `error` で閉じる形が無い | 足した（`cleanup` の後に `aborted`（`environment` か `limit`）） |
| LOW-10 承認の範囲に、8 回目で足した決定（`intent` の親と tree、制御側が止めた attempt の閉じ方）が無い | 範囲 3 と範囲 9 に足した |
| LOW-11 表の前提に当たったときの `rule` が種類の名前だけで粗い | 表の前提に当たったときはどの前提かをメッセージに書き、試験はメッセージも確かめる、と書いた |
| LOW-12 tasks.md の 8 回目の見出しの件数（LOW 12 だが表は 13 行） | 見出しを LOW 13 に直し、報告の見出しとの違いを書き添えた |

### spec-reviewer 10 回目（2026-12-19）: HIGH 0、MED 0、LOW 7

9 回目の 12 件の対応は、どれも正しく入っていた（前提 4 と試験の一覧の 16 件、`candidate_error` の範囲、期待する tree とロードマップ v0.5.0・v0.6.0、承認の範囲）。LOW のうち 4 件は 9 回目の直しの文言から出た食い違い。

| 指摘 | 対応 |
|---|---|
| LOW-1 原因の関数が返す値を 3 つに限ると、v0.7.0 で `timeout` を `aborted` の側へ移す道と食い違う | 移すときは原因の関数が返す値に `aborted`（`timeout`）を足す（値を足すので版は上げない）と書いた |
| LOW-2 「評価した作業ツリーと記録するコミットの中身を一致させる」を期待する tree そのもので確かめる書き方が、tasks.md の分と `fav/tmp/**` の分の違いと合わない。§9 に tree を記録する前の step の `summary` の項目が無い | 評価の前の作業ツリーと、期待する tree から決まった変更を除いたものを比べる、とした。§9 と承認の範囲 9 に「tree を記録する前の step の `summary` の項目」を足した |
| LOW-3 tasks.md のチェックを「評価の前に付けておく」選択肢が、ロードマップ v0.6.0 と ADR-001 の字面と合わない | 「読み替えも要る」と書き添えた（決めるのは v0.6.0 のまま） |
| LOW-4 「git（とフックが起こした子孫）が止まったと確かめられなければ開いたまま」が 2 通りに読める | 「git の根のプロセスが終わったと確かめられなければ開いたまま。フックが起こした子孫は v0.7.0 より前は確かめられないので、残る危険を受け入れる」にした |
| LOW-5 承認の範囲 3 の「受け入れる危険」に、子孫が残ること・取り消しの後に止まる穴が無い。spec の境界の子孫の列が古い | 範囲 3 に 2 つを足した。境界の節を「書き手が止まった後（止められたときも、自分で止まったときも）」「cargo・Worker・git」にした |
| LOW-6 承認の範囲が §5 の永続化の順序、§7 の当て直しは形だけ、§4 の ID の作り方を指していない。範囲 5 の上限の扱いが ADR §8 に無い | 範囲 3・4・8 に一言ずつ足した。ADR §8 に「上限を上げるのは上げない、下げるのは上げる」を足した |
| LOW-7 段 (b) に `failed` の attempt の `FailReason` の選び方が無い。再開の並びの試験の「`failed` か」が曖昧 | 段 (b) に ADR §3 の例に沿って選ぶこと（例の無い step は `candidate_error` のほかから乱数で選ぶ。組は v0.6.0 で決める）、`candidate_error` は `error` のときだけ、と書いた。試験を `failed`（`candidate_error`）にした |

### spec-reviewer 11 回目（2026-12-19。10 回目の直しだけを確かめる）: HIGH 0、MED 0、LOW 9

10 回目の 7 件の対応は、どれも入っていた。LOW はすべて文言の細部（6 件は 10 回目の直しの文言から出たもの）。
9〜11 回目と HIGH・MED が 0 で、直すたびに文言の細部が出る形になったので、レビューはここで止めた（11 回目の直しは文言だけで、もう一度のレビューはしていない）。

| 指摘 | 対応 |
|---|---|
| LOW-1 承認の範囲 1 の「版を上げるのは…だけ」に「上限を下げるとき」が無く、範囲 5・ADR §8 と食い違う | 範囲 1 に「中身の上限を下げるとき」を足した |
| LOW-2 古い dele で開けない例に、上げた上限を超える中身が無い | ADR §8 と spec の境界の節を「種類・値・項目や、上げた上限を超える中身」にした |
| LOW-3 「期待する tree から決まった変更（tasks.md のチェックなど）を除いたもの」が、評価の前に付けておく選択肢と合わない。「など」が広い | 「`commit` の step の中で足した決まった変更（上の tasks.md のチェック）を除いたもの（つまり前の step が記録した tree）」にした |
| LOW-4 比べる確かめを、どの step の中で行うかが無い | 「読むだけの確かめの 1 つとして `evaluate` の step の中で行う」と足した |
| LOW-5 承認の範囲 2 に、`aborted`（`timeout`）を足す道が無い | 書き添えた（版は上げない） |
| LOW-6 生成器の段 (a) に `FailReason` の選び方が無い | 「(b) と同じ選び方で、`candidate_error` は選ばない」と足した |
| LOW-7 読み替えが要る文書に ADR-003 §1 が無い。括弧の中の言い方が原文と違う | 「ロードマップ v0.6.0、ADR-001、ADR-003 §1（tasks.md のチェックは評価器の結果を受けて状態機械が付ける）」にした |
| LOW-8 「止まり損ねた git が後でコミットを済ませる道を残さない」が言い切りすぎ | 「git の根のプロセスが」に限った |
| LOW-9 「tree を記録する前の step」が 2 通りに読める | 「tree を記録する、`commit` より前の step（例: `apply`）」にした（ADR §9、承認の範囲 9） |
