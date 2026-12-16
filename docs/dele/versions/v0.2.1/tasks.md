# DELE v0.2.1 Tasks — 評価器の直し（v0.2.0 のコードレビューから）

Date: 2026-12-15
Status: COMPLETE（2026-12-16。code-reviewer の指摘の対応（T11）を含む。完了確認の期待値は v0.2.0 の完了条件の読み替えを前提にし、その読み替えは 2026-12-16 に人が承認）

---

## T0: 事前確認

- [x] HEAD が `a488ea9`（v0.2.0）。`git status` の変更が、`.claude/settings.local.json` と、計画の段階で作った・更新した文書
  （`docs/dele/versions/v0.2.1/`、ロードマップ、`docs/dele/README.md`、ADR-003、v0.2.0 の spec と tasks、`docs/dele/measurements/scripts/parens_target_check.py`）だけ
- [x] `uv --version` が 0.10.4 以上、Python 3.14、`wasm-pack` と `wasm32-unknown-unknown` がある、C: の空きが 30 GB 以上、`git worktree list` が 1 行だけ
- [x] spec-reviewer の指摘を spec・plan・tasks に反映する

## T1: `parsing.py`、`model.py`、`baseline.py`（plan Step 1）

- [x] テストのバイナリの見出しの括弧の中を、行末の `)` までとして読む
- [x] 判定の規則に `skipped` を足す（`fail` が無ければ `error`）
- [x] `G1` を既知の失敗にできなくする
- [x] `test_parsing.py`、`test_model.py`（新規）、`test_baseline.py` にテストを足す

## T2: `workspace.py` の `compare`（plan Step 2）

- [x] 既知のパターンに当たるパスでも、評価の後の状態が決めること 4 の表で「既知」でなければ `unexpected`
- [x] `test_workspace.py` にテストを足す

## T3: `gates.py` と偽のツール（plan Step 3）

- [x] G1 の前に fav の実行ファイルを消す（`stale_fav_removed`。消せなければ `error` でビルドしない）
- [x] G5・G6: fav の実行ファイルが無ければ `fail`
- [x] G3: 決めること 5 の表
- [x] cargo に渡す環境変数に `CARGO_TERM_QUIET=false`
- [x] 偽のツールの `cargo build` に `no_exe`
- [x] `test_evaluate.py` に spec §テストの (1)・(2)（`fav_exe_bytes` を除く）、(5)、(6)、(10)、(14) を足す

## T4: `run.py`（plan Step 4）

- [x] 前のスナップショットを、候補の `HEAD` を読むより前に取る
- [x] G8 の比較の中の例外を G8 の `error` にする
- [x] `fav_exe_bytes` を G1 が `pass` のときだけ記録する
- [x] `test_binary_bytes` が、見つからないものがあっても件数を残す
- [x] 指標ごとに例外を受け止め、その指標を `null` にして `metrics.errors` に残す
- [x] result.json を一時ファイルに書いてから置き換える
- [x] `test_evaluate.py` に spec §テストの (1)・(2) の `fav_exe_bytes`、(3)、(4)、(7)、(8)、(9)、(11)、(12)、(13) を、`test_run.py`（新規）に (1)〜(4) を足す

## T5: `cli.py`（plan Step 5）

（T11 で変えたところがある。T11 を参照）

- [x] (A) の想定外の例外で終了コード 3（理由とトレースバックを標準エラーに。result.json は書かない）
- [x] (A)・(B) の `Ctrl+C` で終了コード 130（result.json の有無でメッセージを分ける。有無は `prepare` の後に限って見る）
- [x] (B) で `sys.stdout.flush()` まで行い、ほかの例外では標準出力を `os.devnull` に向け直して、判定どおりの終了コードと「要約を表示できません」
- [x] 標準エラーへの書き込みの失敗を抑える
- [x] `test_cli.py` に spec §テストの (1)〜(7) を足す

## T6: バージョンと `loop/` の文書（plan Step 6）

- [x] `pyproject.toml` と `uv.lock` を 0.2.1 に（`uv.lock` は `dele` の版の行だけが変わる）
- [x] `test_cli.py` のバージョンの期待値（2 箇所）を 0.2.1 に
- [x] `loop/README.md` と `loop/CHANGELOG.md`

## T7: 型チェックとテスト（plan Step 7）

- [x] `uv sync --locked` が通る。実行時の依存 0 件
- [x] `uv run dele --version` が `dele 0.2.1`
- [x] `uv run basedpyright` が 0 件
- [x] `uv run pytest` と `uv run python -X warn_default_encoding -m pytest` が、失敗 0 件、skip 0 件

## T8: 完了確認の評価（plan Step 8）

- [x] 評価の前の確認（C: の空き、両方の Ollama の `/api/ps`、`openssl`）
- [x] 1 回目（空の target）が spec の完了条件どおり
- [x] 2 回目（target を使い回す）が spec の完了条件どおり（`stale_fav_removed: true`、G5・G6 が `pass`）
- [x] `parens_target_check.py`（計画の段階で書いたもの）を見直し、評価が終わってから実行して終了コード 0。出力を `data/2026-12-15-parens-target-check.txt` に残す
- [x] 1 回目の結果の JSON（伏せたもの）を `data/2026-12-15-evaluator-v021.json` に置く

## T9: 文書（plan Step 9。完了時）

- [x] 計測記録の §6（1 回目と 2 回目、`stale_fav_removed`、0.66 秒の手作業の確認、括弧の確認）
- [x] ロードマップの v0.2.1 の状態を「完了（日付。v0.2.0 の読み替えは人の承認待ち）」に
- [x] DELE の README の現在地と計測記録の表

## T10: 最終確認と tasks.md の更新

- [x] spec の検証コマンドを実行し、`loop/` と `docs/dele/` 以外に差分が無い
- [x] tasks.md を COMPLETE にする（記録の表とレビュー記録を埋める）
- [x] code-reviewer でレビューし、指摘と対応を下の表に記録する。評価にかかわる変更をしたら、評価し直す（T11）

## T11: code-reviewer の指摘の対応（plan Step 10。2026-12-16）

- [x] MED-1: cargo に `CARGO_TERM_VERBOSE=false` を渡す（`gates.py` の `CARGO_TERM_ENV`）。テストは `test_cargo_terminal_output_is_neither_quiet_nor_verbose`
- [x] LOW-1: `_warn` が例外の種類によらず抑え、2 度目の `Ctrl+C` も抑え、標準エラーが `None` なら何も書かない
- [x] LOW-2: 読み取り専用の古い fav は、書き込みを許してから一度だけ消し直す（`_remove_stale_fav`）。spec の「別のプロセスが開いている」の書き方を直す
- [x] LOW-3: (A) の `Ctrl+C` で「書き終えています」と言うのは、`<out>/result.json` の `run_id` がこの評価のものと同じときだけ
- [x] LOW-4: 開始時の指標（`target_bytes_start`、`free_bytes_start`）を受け止める（`target_fresh` も `null` に）
- [x] LOW-5: 前のスナップショットの例外を種類によらず G8 の `error` にする
- [x] LOW-6: G8 の例外の結果に `covered`。クリーンビルドの計測の誤りに両方の指標の名前
- [x] LOW-8: G5・G6 の `steps` で「fav を起動していない」を確かめる、新しいテストの `Any` を具体的な型に、`replace_result_with` を `tests/support.py` にまとめる
- [x] LOW-9: `parens_target_check.py` の端末の設定を評価器と同じ値に固定する（spec-reviewer の 3 回目の指摘で、`CARGO_TERM_ENV` を読み込む形にした）
- [x] LOW-7（fsync）は v0.6.0 に送る（spec のスコープ外、ロードマップの v0.6.0 の持ち越し）
- [x] 対照実験: 直す前の実装に戻すと、新しいテストが失敗する（MED-1、LOW-1 の 2 つ、LOW-2〜5。LOW-6 は spec-reviewer の指摘で足した 2 つ）
- [x] spec、plan、tasks を直したので spec-reviewer を通す（3 回目。HIGH 0、MED 2、LOW 10。下のレビュー記録）
- [x] spec-reviewer の 3 回目の指摘を直す: 端末の設定を `CARGO_TERM_ENV` にまとめて `CARGO_TERM_PROGRESS_WHEN=never` を足す、
  `parens_target_check.py` をクレートの `.cargo/config.toml` の `[term]` を打ち消す形に、(B) の `Ctrl+C` は読み直さない、
  `_written_by` は確かめられなければ「書いていません」（大きさの上限 64 MiB）、`target_fresh` の判定を順序によらない形に、
  テスト (18)（共有モードで開いたまま）・(19)（空き容量だけ測れない）・CLI (9) の 4 通り。対照実験（LOW-6 の 2 つ、`_written_by`、進捗の表示、共有モード）で、どれも失敗する
- [x] 削除の振る舞いを確かめた（2026-12-16、`ping.exe` の写し）: ほかのハードリンクが残る名前は実行中でも消せる、名前が 1 つだけの実行中のファイルと読み取り専用は WinError 5、共有モードで開かれていると WinError 32（名前が 1 つだけの場合は、code-reviewer の再レビューの後に確かめて書き直した）
- [x] `uv run basedpyright` が 0 件、`uv run pytest` と `-X warn_default_encoding` 付きが失敗 0 件・skip 0 件（spec-reviewer の 3 回目の指摘を直した後）
- [x] 評価の前の確認（C: の空き、両方の Ollama の `/api/ps`、`openssl`）
- [x] 括弧の確認（設定ファイルの `[term]` を打ち消す形）が終了コード 0 で、出力を `data/2026-12-16-parens-target-check-term-config.txt` に残した。打ち消しを 1 つずつ外した写しでは、どれも終了コード 1
- [x] 3 回目の評価（target を使い回し、環境に `CARGO_TERM_VERBOSE=true`・`CARGO_TERM_QUIET=true`・`CARGO_TERM_PROGRESS_WHEN=always`）が spec の完了条件の期待値どおり。
  `build_env_vars` に 3 つの名前、G3 のログに ``Running ` `` で始まる行と `\r` が無い。伏せた result.json を `data/2026-12-16-evaluator-v021-run3.json` に置いた
- [x] 計測記録の §6（3 回目の評価、括弧の確認と対照、`2026-12-15-parens-target-check.txt` が固定する前のスクリプトの出力だという注記）と下の記録を更新する
- [x] `loop/README.md`・`loop/CHANGELOG.md`（T11 の分）、ロードマップと DELE の README の状態（完了の日付を 2026-12-16 に）を更新する
- [x] 検証コマンドを実行し直し、`loop/` と `docs/dele/` 以外に差分が無い
- [x] tasks.md を COMPLETE に戻し、T11 の差分を code-reviewer に見せ直し、指摘と対応を記録する。評価にかかわる変更をしたら評価し直す
  （再レビュー: HIGH 0、MED 1、LOW 3。直したのは `cli.py` の表示と終了の処理、`gates.py` の docstring、テスト、文書だけで、ゲート・指標・cargo に渡す環境は
  変わらないので、評価し直さない。レビュアーも評価し直しを求めなかった）
- [x] 再レビューの指摘を直した後、`uv run basedpyright` が 0 件、`uv run pytest` と `-X warn_default_encoding` 付きが失敗 0 件・skip 0 件。
  対照実験（`_warn` で標準エラーを向け直さない → (11)・(12) が失敗し、本物のプロセスは終了コード 120。上限なしで全部読む形にする → (13) が失敗）。
  直す前の形（stat で大きさを見てから全部読む）に戻しても (13) は通る。(13) が確かめるのは上限の分岐で、読む量の上限そのものはテストしていない
- [x] spec、tasks、ロードマップを直したので spec-reviewer を通す（4 回目。HIGH 0、MED 0、LOW 5。下のレビュー記録）。LOW を直した
- [x] 検証コマンドの差分の確かめ（`loop/` と `docs/dele/` 以外に差分が無い）をやり直す
- [x] 作業用の場所を消し、`git worktree list` が 1 行だけであることを確かめ、空きの数値を記録する（コードレビューが終わってから）

---

## 完了条件（spec と 1 対 1）

| spec の完了条件 | 確かめるタスク |
|---|---|
| 12 項目を直し、テストを足す | T1〜T5、T11 |
| 基準コミットの評価（1 回目、空の target） | T8 |
| 同じ target での 2 回目の評価 | T8 |
| code-reviewer の指摘の後の 3 回目の評価 | T11 |
| 括弧と空白を含む target での読み取り | T8、T11 |
| `uv run basedpyright` の終了コードが 0 | T7、T11 |
| `uv run pytest` と `-X warn_default_encoding` 付きが、失敗 0 件、skip 0 件 | T7、T11 |
| `uv sync --locked`、実行時の依存 0 件、`dele 0.2.1` | T6、T7 |
| `loop/` と `docs/dele/` 以外に差分が無い | T10、T11 |
| 計測記録、結果の JSON、括弧の確認の出力 | T8、T9、T11 |
| 完了時の文書の更新（ロードマップの状態、README、`loop/README.md`、`loop/CHANGELOG.md`） | T6、T9、T11 |

---

## 記録

（実装時に記入。ユーザー名を含む絶対パスは伏せる）

| 項目 | 値 |
|---|---|
| T0 の時点の HEAD と C: の空き | `a488ea9`、64 GB（2026-12-15）。Python 3.14.3、uv 0.10.4、wasm-pack 0.14.0、`wasm32-unknown-unknown` あり、`git worktree list` は 1 行 |
| 1 回目の評価の所要時間と結果 | 7.6 分、終了コード 0。G1〜G3・G5〜G8 が `pass`、G4 が `known_failure`、判定 `pass`、`complete`。テスト名 4,643 件（不足 0、追加 0）、合格 5,242・失敗 0・無視 95、バイナリ 5 個と要約の行 5 行、E0024 13 件。`stale_fav_removed: false`、`fav_exe_bytes` 141.9 MB、`test_binary_bytes` 510.1 MB（4 ファイル、`missing` 0）、`metrics.errors` は空。G8 の変更は 3 件とも ` M`。C: 67.97 → 59.26 GB |
| 2 回目の評価の所要時間と結果 | 2.1 分、終了コード 0。合否は 1 回目と同じ。`stale_fav_removed: true`、G1 は fav のクレートだけをビルドし直して 14.1 秒、G5・G6 は `pass`。target 8.30 → 9.66 GB |
| 括弧と空白を含む target での読み取り | 終了コード 0（見出し 4 個、要約の行 4 行、実行ファイル 3 個が `deps/` に実在、`Running` の見出し 3 個とも `p (1)` を含む）。v0.2.0 の正規表現では 1 個。`data/2026-12-15-parens-target-check.txt` |
| 3 回目の評価の所要時間と結果（code-reviewer の指摘の後） | 2.3 分、終了コード 0（2026-12-16。評価の前の C: 54 GB、11435 は応答なし、WSL の 11434 はモデル 0 件、`openssl` あり）。合否・件数は 1 回目と同じ（テスト名 4,643 件で不足 0・追加 0、合格 5,242・失敗 0・無視 95、バイナリ 5 個と要約の行 5 行、E0024 13 件）。`stale_fav_removed: true`、`metrics.errors` は空、`test_binary_bytes` 4 ファイル（`missing` 0）、G8 の変更は 3 件とも ` M`。`build_env_vars` が `CARGO_TERM_PROGRESS_WHEN`・`CARGO_TERM_QUIET`・`CARGO_TERM_VERBOSE`、G3 のログに ``Running ` `` で始まる行も `\r` も無い。`data/2026-12-16-evaluator-v021-run3.json` |
| 設定ファイルの `[term]` を打ち消す括弧の確認と対照 | 終了コード 0（見出し 4 個、要約の行 4 行、実行ファイル 3 個が実在、`p (1)` を含む見出し 3 個、`\r` 0 個）。`data/2026-12-16-parens-target-check-term-config.txt`。打ち消しを外した写し: `CARGO_TERM_VERBOSE` → 見出し 1 個、`CARGO_TERM_QUIET` → 0 個、`CARGO_TERM_PROGRESS_WHEN` → `\r` 5 個で、どれも終了コード 1 |
| 作業用の場所を消した後の C: の空き | 63.80 GB（2026-12-16。`%LOCALAPPDATA%\dele-v021` を消し、`git worktree list` は 1 行） |

---

## レビュー記録

### spec-reviewer（2026-12-15、実装の前。HIGH 0、MED 5、LOW 14）

| 指摘 | 内容 | 対応 |
|---|---|---|
| M1 | result.json を書いた後の例外の扱いが spec の約束と矛盾する。メッセージを分ける判定の方法も無い | 決めること 2 を (A) 書き終えるまで・(B) 表示の 2 つに分けて表にした。(B) のほかの例外は判定どおりの終了コード。result.json の有無は `prepare` の後に限ってディスクで見る |
| M2 | CLI のテスト (3) が `write_result` を差し替えるので、一時ファイルの後片付けを確かめられない | `os.replace` を差し替える形にし、`write_result` 単体のテスト（`test_run.py`）を足した。後片付けは `missing_ok=True` で `OSError` を抑える |
| M3 | T0 の「クリーン、HEAD が `a488ea9`」が通らない | T0 の除く対象に、計画の段階で更新した文書を足した |
| M4 | 完了時のロードマップと README の更新が、済んだ作業になっている | 完了条件と T9 を、v0.2.1 の状態を「完了」にすること、README の現在地と計測の表の更新にした。済んだものは「計画の段階で済ませた文書の更新」として分けた |
| M5 | v0.2.1 の完了確認が、承認待ちの読み替えの上に立つ | 完了条件の冒頭に、前提と、承認前の書き方・退けられたときの扱いを書いた |
| L1 | G3 の「見出し 0 個・要約の行 1 行以上」が決まっていない | 決めること 5 を足し、`error` にした（表の 4 行） |
| L2 | `test_binary_bytes` を記録する条件が spec と plan で違う | 「実行ファイルの名前が 1 つ以上」にそろえた |
| L3 | 「変わるのは想定外の例外が 3 になることだけ」が不正確 | 「終了コードの一覧は変えない」だけにした |
| L4 | index の側（1 文字目）も見ると偽の不合格が起き得る | 2 文字目（作業ツリーの側）だけで決める表にした。index の変更は `worktree/index` のハッシュで検出済み |
| L5 | Step 3 のテストが Step 4 の `fav_exe_bytes` に依存する | `fav_exe_bytes` の確かめと (3) を Step 4 に移した |
| L6 | G8 の比較の例外で評価の結果がすべて失われる | 直すこと 11 として足した（G8 の `error`。G3 のログを読めないときの `test_binary_bytes` は `null`） |
| L7 | テストの確かめ方を足す | (1)・(2) の確かめを足し、CLI (1) はゲートの後の指標の関数で例外を起こす形、(3) はメッセージも確かめる形にした。`fav=None` の作り方を §テストに書いた |
| L8 | 括弧の確かめ方に具体的なコマンドが無い | `parens_target_check.py`（lib、bin、結合テスト、ドキュメントテスト。名前が `deps/` に実在すること）と、`$W` の下で実行するコマンドを書いた |
| L9 | JSON のファイル名、§6 に残すもの、2 回目は再ビルドになること | ファイル名を決め、§6 に残すものを書いた。2 回目は再ビルドになるので「消しても再ビルドしない」は手作業の確認で確かめたと書き、所要時間の見込みを足した |
| L10 | v0.2.0 の tasks.md の追記が表を壊している | 追記を表の後ろに移した |
| L11 | ユーザーの判断が ADR-003 と v0.2.0 の spec に反映されていない。ADR-003 の G8 の行 | ADR-003 の未決定事項と G8 の行、v0.2.0 の spec（後のバージョン、人への提案 7）に注記した。「変更するファイル」に足した |
| L12 | code-reviewer の「テスト」の行の前半の扱い | 手を入れないことを spec に書いた（2026-12-10 のユーザーの判断） |
| L13 | T0 の確認項目、`dele --version` のタスク、plan の見出し、バージョンの期待値 2 箇所 | すべて直した |
| L14 | ロードマップの改訂の行と README のユーザー判断（任意） | 両方足した |

### spec-reviewer の再レビュー（2026-12-15、実装の前。HIGH 0、MED 3、LOW 8。「MED を直せば実装を始めてよい」）

| 指摘 | 内容 | 対応 |
|---|---|---|
| MED-1 | (B) の「標準出力が閉じている → 判定どおり」が守られない（パイプの書き込みの失敗は終了の時の flush で起き、終了コード 120。標準エラーへの書き込みの失敗は 1） | (B) で `sys.stdout.flush()` まで行い、失敗したら標準出力を `os.devnull` に向け直す。標準エラーへの書き込みの失敗は抑える。CLI のテスト (6)（読み口を閉じた本物のパイプ）と (7) を足した |
| MED-2 | (A) の後半（result.json を書いた後の `Ctrl+C`）と、`os.replace` の後の後片付けの経路のテストが無い | `test_run.py` (4) と CLI (4)（本物の `os.replace` の後に `KeyboardInterrupt`）を足した |
| MED-3 | `parens_target_check.py` が追跡外のファイルとして既にあり、T0 が通らない。T8 の「書き」 | T0 の一覧と spec の「計画の段階で済ませたもの」に足し、T8 を「見直して実行」にした |
| LOW-1 | 指標の計測の例外で評価の結果がすべて失われる（`metrics.py` の方針と逆） | 指標ごとに例外を受け止めて `null` にし、`metrics.errors` に残す形にした（直すこと 11）。CLI (1) は環境の情報の取得で例外を起こす形にした |
| LOW-2 | G3 のログを読めないときの `test_binary_bytes`、(7) の `files`、(2) の `details`、CLI (1) のトレースバック | (13) を足し、(7)・(2)・CLI (1) の確かめを足した |
| LOW-3 | 決めること 4 の「それ以外」の中身、同じパスが 2 行出るとき、X を見ないことの両方向の確かめ | 表に ` A` と未マージを書き、2 行出るときの扱いを足した。`test_workspace.py` に `MD`・` A`（`unexpected`）と `AM`（既知）を足した |
| LOW-4 | 決めること 5 の 3 行目の理由が 2 行目と対称でない。`[term] quiet` で見出しが消える | 3 行目を `fail` にする理由を書いた。cargo に `CARGO_TERM_QUIET=false` を渡す（テスト (14)） |
| LOW-5 | (11) の順序の確かめ方、(9) の `config` の書き換え方、`os.replace` の差し替えの範囲 | `run_git` を記録する関数に差し替える、元の中身に 1 行足す、置き換え先が result.json のときだけ介入する、と書いた |
| LOW-6 | `parens_target_check.py` が相対パスの見出しで空回りし得る。出力の保存先、引数の無いとき | `Running` の見出しが `p (1)` を含むことを条件に足し、v0.2.0 の正規表現の数を対照として表示する。引数が無ければ使い方を出して終了コード 2。検証コマンドに保存先と終了コードの確かめを書いた |
| LOW-7 | ADR-003 の改訂の行に 2026-12-15 が無い | 足した |
| LOW-8 | §結果の形の「v0.2.0 の欄」の文言。ロードマップに見出し 0 個の `error` が無い | 文言を表に合わせ、ロードマップに足した |

計画の段階で、`parens_target_check.py` をいまの評価器（直す前）で実行した: `Running` の見出しは 3 個とも `p (1)` を含み、要約の行は 4 行だが、
v0.2.0 の正規表現は見出しを 1 個（`Doc-tests`）しか数えず、`MISMATCH`（終了コード 1）。項目 6 の偽の不合格を、本物の cargo の出力で再現した。

### code-reviewer（2026-12-15、COMPLETE の後。HIGH 0、MED 1、LOW 9）

| 指摘 | 内容 | 対応 |
|---|---|---|
| MED-1 | `CARGO_TERM_VERBOSE` を打ち消していない。冗長モードでは見出しが ``Running `<path>` ``（コマンドの形）になり、target のパスに空白や括弧があると G3 が偽の不合格になる（`parens_target_check.py` に `CARGO_TERM_VERBOSE=true` を入れて終了コード 1 を再現） | cargo に `CARGO_TERM_VERBOSE=false` を渡す（決めること 5 に追記）。テストを `test_cargo_terminal_output_is_neither_quiet_nor_verbose` にした。3 回目の評価を、利用者の環境に `CARGO_TERM_VERBOSE=true`・`CARGO_TERM_QUIET=true` を入れて行う |
| LOW-1 | `_warn` が `OSError`・`ValueError` しか抑えない。`sys.stderr` が `None` だと `AttributeError` で終了コード 1、`_warn` の最中の 2 度目の `Ctrl+C` が漏れる | 例外の種類によらず抑え、`KeyboardInterrupt` も抑え、標準エラーが `None` なら何も書かない（決めること 2 に追記）。CLI (10) |
| LOW-2 | Windows では実行中のファイルやハードリンクは消せる。消せないのは読み取り専用の属性や、削除を許さない共有モードで開かれているとき。spec の「別のプロセスが開いている」は不正確 | 読み取り専用なら書き込みを許してから一度だけ消し直す（`remove_tree` と同じ扱い）。spec の書き方を直した（決めること 1）。`test_evaluate.py` (15) |
| LOW-3 | (A) の `Ctrl+C` のメッセージがファイルの有無だけで決まる。候補のコードが評価中に `<out>/result.json` を作り得る | `run_id` がこの評価のものと同じときだけ「書き終えています」（決めること 2 を書き直した）。CLI (9) |
| LOW-4 | `target_bytes_start`・`free_bytes_start` を受け止めていない | 指標ごとに受け止める。`target_bytes_start` を測れなければ `target_fresh` も `null`（直すこと 12）。`test_evaluate.py` (16) |
| LOW-5 | 前のスナップショットが `GitError`・`OSError` しか受け止めない | 種類によらず G8 の `error`（直すこと 12）。`test_evaluate.py` (8) に `RuntimeError` の場合を足した |
| LOW-6 | G8 の例外の結果に `covered` が無い。クリーンビルドの計測の誤りが `clean_build_seconds` の名前だけで、`clean_build_target_bytes` が黙って `null` | `covered` を残し、誤りには両方の名前を書く（直すこと 12）。`test_evaluate.py` (12)・(17) |
| LOW-7 | result.json を置き換える前に fsync しない（電源断で空のファイルが残り得る） | v0.6.0 に送る（ループが result.json を読み始める版。spec のスコープ外、ロードマップの v0.6.0 の持ち越し） |
| LOW-8 | `not any(call["tool"] == "fav")` は fav を差し替えないので常に真。新しいテストの `Any`。`replace_result_with` が 2 つのファイルに重複 | G5・G6 の `steps` が空であることで確かめる。`Any` を具体的な型にした（v0.2.0 からあるテストの `Any` はそのまま）。`replace_result_with` を `tests/support.py` にまとめた |
| LOW-9 | `parens_target_check.py` が `CARGO_TERM_QUIET`・`CARGO_TERM_VERBOSE` を固定しない | 評価器と同じ値に固定した |

対照実験（2026-12-16）: 直した箇所を 1 つずつ直す前に戻して新しいテストを実行すると、MED-1、LOW-1（標準エラーが `None`、2 度目の `Ctrl+C`）、LOW-2〜5 のどれも失敗した
（2 度目の `Ctrl+C` は `KeyboardInterrupt` が漏れて pytest ごと中断）。戻した後は通る。テストは 371 → 378 件（spec-reviewer の 3 回目の指摘の後は 383 件、code-reviewer の再レビューの後は 386 件）。

### spec-reviewer の 3 回目（2026-12-16、code-reviewer の指摘の対応の追記分。HIGH 0、MED 2、LOW 10。「MED を直してから 3 回目の評価に」）

| 指摘 | 内容 | 対応 |
|---|---|---|
| MED-1 | LOW-9 の対応でスクリプトが自分で `CARGO_TERM_VERBOSE=false` に上書きするので、「利用者の環境に `CARGO_TERM_VERBOSE=true` を入れた括弧の確認」は何も確かめない。評価器の値の写しで、候補の設定ファイルに勝つことも確かめていない | クレートに `.cargo/config.toml`（`[term]` の `verbose = true`・`quiet = true`・`progress`）を書き、cargo には評価器の `CARGO_TERM_ENV` をそのまま渡す形にした。設定ファイルの中身と渡した値を出力に書く。打ち消しを 1 つずつ外した写しでは 3 通りとも終了コード 1（見出し 1 個、0 個、`\r` 5 個）。データファイルは `2026-12-16-parens-target-check-term-config.txt` |
| MED-2 | 「終了コード 3 で result.json が無い」という v0.6.0 への約束が、候補が `<out>` に書け得ることと矛盾する。`run_id` はクリーンビルドの target の名前として候補から見え得る | 決めること 2 を「result.json があるかどうかだけで判断しない（v0.6.0 で決める）」に直し、`run_id` の照合が防ぐのは偶然の一致までと書いた。ロードマップの v0.6.0 の持ち越しに、一回限りの値での照合と終了コードと `verdict` の突き合わせを足した |
| LOW-1 | 決めること 2 の表の (A) の `Ctrl+C` の行、plan の Step 3〜5、T5 が直す前の書き方。`metrics.errors` の名前が複数になり得ること | 表を直し、plan と T5 に「T11 で変えた」と注記した。§結果の形に、名前を「, 」でつなぐことを書いた |
| LOW-2 | (B) の `Ctrl+C` で、spec は無条件に「書き終えています」だが、実装は読み直して照合する | 実装を spec に合わせ、(B) では `write_result` が返したパスで直接書く |
| LOW-3 | `_written_by` が `OSError`・`ValueError` しか受け止めず、深い入れ子（`RecursionError`）や読む間の 2 度目の `Ctrl+C` が漏れる | 例外の種類によらず「書いていません」にし、64 MiB を超えるファイルは読まない。CLI (9) を、別の `run_id`・壊れた JSON・`[]`・深い入れ子の 4 通りにした |
| LOW-4 | 3 回目の評価の期待値、実行した条件の証拠、検証コマンド、評価の前の確認 | 完了条件に期待値（件数、`stale_fav_removed`、`metrics.errors`、G8）と証拠（`build_env_vars`、G3 のログ）を書き、3 回目の評価の価値は回帰の確認だと書いた。検証コマンドと T11 に足した。伏せた result.json を `data/` に置く |
| LOW-5 | 完了条件の対応表と T11 の抜け（型チェックとテスト、差分の確かめ直し、文書の状態、データファイル、レビュー記録） | 対応表に T11 を足し、T11 に項目を足した。完了の日付は 2026-12-16 にする |
| LOW-6 | 対照実験に LOW-6 が無い | 実行した（`covered` を外す・名前を 1 つにすると、どちらもテストが失敗） |
| LOW-7 | 「消し直しても消せない」経路のテストが無い。(16) が行の順序に依存する | (18)（`FILE_SHARE_DELETE` を付けずに開いたまま。Windows だけ）と (19)（空き容量だけ測れない）を足し、`target_fresh` は直前の誤りの数で判定する形にした |
| LOW-8 | T11 の差分の再レビューが無い。片づけが先にある | plan の Step 10 に code-reviewer の再レビューを足し、片づけをその後にした |
| LOW-9 | `[term] progress = { when = "always" }` で `\r` の進捗の表示が混ざり得る（未確認） | 本物の cargo で確かめた（`\r` が 5 個混ざった。小さなクレートでは見出しの数は崩れなかった）。`CARGO_TERM_PROGRESS_WHEN=never` を渡し、`\r` が無いことを括弧の確認の条件にした |
| LOW-10 | 「Windows でも実行中のファイルやハードリンクは消せる」の確かめた記録が無い | 2026-12-16 に確かめて決めること 1 に書いた（`ping.exe` の写し: ほかのハードリンクが残る名前は実行中でも消せる、読み取り専用は WinError 5、共有モードで開かれていると WinError 32。名前が 1 つだけの実行中のファイルが WinError 5 で消せないことは、code-reviewer の再レビューで分かった）。シンボリックリンクをたどる件は `remove_tree` と同じ扱いのまま |

### code-reviewer の再レビュー（2026-12-16、T11 の差分。HIGH 0、MED 1、LOW 3。「評価し直しは求めない」）

| 指摘 | 内容 | 対応 |
|---|---|---|
| MED-1 | 標準エラーが読み口を閉じたパイプだと、`_warn` が抑えた失敗が終了の時の flush で再び起き、終了コードが 120 になる（標準出力で直したのと同じ種類。本物のプロセスで再現: 設定の誤りの 2 が 120 に、`2>&1 \| head -1` の形で判定の 0 が 120 に）。`StringIO` のテストは終了の時の flush を通らない | `_discard_stdout` を `_discard(stream)` にし、`_warn` が書けなかったら（`Ctrl+C` を除く）標準エラーも `os.devnull` に向け直す（決めること 2 に追記）。CLI (11)（両方が閉じたパイプ、標準エラーは行単位でためる）と (12)（本物のプロセスで終了コード 2）を足した。直す前に戻すと (12) は 120 |
| LOW-1 | 「実行中のファイルも消せる」は条件付き。名前が 1 つだけの実行中の exe は WinError 5 で消せない（前回の LOW-2 の書き方が不正確） | 確かめて（`ping.exe` の写し、名前 1 つで実行中 → PermissionError 5）、spec の決めること 1、`gates.py` の docstring、tasks の記録を書き直した。振る舞いは変えない（消し直しても消せず G1 が `error`） |
| LOW-2 | 古い `fav.exe` を消せずに G1 が `error` でも、同じロックで G3 の `cargo test --no-run` が失敗して判定が `fail` になり得る（推測。まれ） | spec のスコープ外に書き、ロードマップの v0.7.0（ジョブオブジェクトの版）の持ち越しにした |
| LOW-3 | `_written_by` の上限は stat で見てから全部読むので、読む量の上限になっていない（POSIX の特殊ファイル、間に大きくなるファイル）。上限の分岐のテストが無い | 先頭から上限＋1 バイトまでしか読まない形にした。CLI (13)（上限を小さく差し替えると「書いていません」）を足した。上限なしで全部読む形にすると (13) が失敗する（上限の判定だけを消しても、読み切れない JSON が壊れて同じ結果になる）。直す前の形（stat で見てから全部読む）では (13) は通るので、(13) は上限の分岐を守り、読む量の上限そのものは守らない |

### spec-reviewer の 4 回目（2026-12-16、code-reviewer の再レビューへの対応の追記分。HIGH 0、MED 0、LOW 5。「コミットに進んでよい」。評価し直しが要らないという判断に同意）

| 指摘 | 内容 | 対応 |
|---|---|---|
| LOW-1 | ロードマップの改訂の行に、v0.7.0 への持ち越しが無い | 足した |
| LOW-2 | 今回の spec-reviewer の項目とレビュー記録が無い。片づけが `[ ]` で C: の空きが空欄なのに Status が COMPLETE | T11 に項目とこの表を足した。片づけはコミットの前に行い、記録を埋める。差分の確かめのやり直しも T11 に足した |
| LOW-3 | 3 回目の評価が、再レビューで直す前の評価器によるものだと記録されていない | 計測記録の §6 に、直したところと評価し直さない理由を書いた |
| LOW-4 | (13) は直す前の形（stat で見てから全部読む）でも通る。記録の書き方が誤解を招く | T11 と再レビューの表を、(13) が守るのは上限の分岐だけだと書き直した |
| LOW-5 | v0.7.0 に送る理由が、背景（評価器の誤りを `fail` に見せるものは先に直す）とずれる。`deps/` の実行ファイルのロックも同じ種類。POSIX の FIFO | spec のスコープ外とロードマップに送ってよい理由を書き、v0.7.0 の項目を `debug/`・`deps/` のロックに広げた。FIFO はスコープ外に 1 行書いた |
