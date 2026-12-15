# DELE v0.2.1 Plan — 評価器の直し（v0.2.0 のコードレビューから）

spec: [spec.md](spec.md)

---

## 実装順序

依存の少ない部品（読み取り、判定、基準、G8 の比較）から直し、ゲート、評価の流れ、CLI の順に積む。
各 Step で、直すのと同じ変更でテストを足し、その Step のテストを通してから次に進む。

### Step 1: `parsing.py`、`model.py`、`baseline.py`（spec の 6、決めること 3）

- `_TEST_BINARY_HEADER`: 括弧の中を `(?: \((.+)\))?$` にする（貪欲に、行末の `)` まで）。ソースのパス（`\S+`）は変えない
- `verdict_of`: `fail` → `fail`、`error` か `skipped` → `error`、それ以外 → `pass`。モジュールの docstring の規則も直す
- `baseline.py`: `_NOT_KNOWN_FAILURE` に `G1` を足す（理由のコメント: G5・G6 の前提）
- テスト: `test_parsing.py`（括弧と空白のパス）、`test_model.py`（新規。判定の 3 例）、`test_baseline.py`（`G1` で `ConfigError`）

### Step 2: `workspace.py` の `compare`（決めること 4）

- `classify` が `generated` か `known_issue` を返しても、評価の後のエントリがあり、状態が `??`・`!!` でなく、
  2 文字目（作業ツリーの側）が `M` か空白でなければ `unexpected` にする。`classify` そのもの（パスだけで決める関数）は変えない
- テスト: `test_workspace.py`（` D`・`MD`・` T`・` A` を `unexpected`、` M`・`MM`・`AM`・`M `・`??`・`!!`・変更が無くなったものを既知に）

### Step 3: `gates.py` と偽のツール（決めること 1・5）

（T11 で変えたところがある。Step 10 と spec の決めること 1・5 を参照）

- `g1_build`: ビルドの前に `session.fav_exe` を消す。`unlink()` が成功 → `stale_fav_removed: true`、`FileNotFoundError` → `false`、
  ほかの `OSError` → `error`（理由に `<target>` に置き換えたパスと OS の文言）でビルドしない。`details` に `stale_fav_removed`
- G5・G6: `fav_available()` が偽なら `fail`、理由は「G1 が合格したのに fav の実行ファイルがありません: <パス>」。
  `fav_available()` は `Tools.fav` を指定したときは常に真なので、ここに来るのは G1 でビルドした fav を使うときだけ
- G3: 判定の順序を、起動の誤り → `run` の終了コード → 見出しが 0 個（`error`。要約の行の有無で文言を分ける）→ 失敗の件数 →
  見出しと要約の行の数（要約の行が 0 行も含めて `fail`）→ `--list` → テスト名、にする
- `Session.base_env` に `CARGO_TERM_QUIET=false` を足す（`CARGO_TERM_COLOR=never` の隣）
- 偽のツール: `cargo build` の振る舞いに `no_exe`（真なら fav の実行ファイルを作らない）
- テスト: `test_evaluate.py` の (1)・(2)（`fav_exe_bytes` の確かめを除く）、(5)、(6)、(10)、(14)

### Step 4: `run.py`（spec の 2、9、11、決めること 1・2）

（T11 で変えたところがある。Step 10 と spec の直すこと 12 を参照）

- 前のスナップショット（G8 を評価するとき）を、`candidate_git.head()` より前に取る。コメントはそのまま
- G8: `_hygiene_gate` の呼び出しを、`_run_gate` と同じく `Exception` で囲み、G8 の `error`（「評価器の例外: <型>: <文言>」）にする
- `fav_exe_bytes`: G1 の結果が `pass` のときだけ `file_size(session.fav_exe)`、ほかは `None`
- `_test_binary_bytes`: 実行ファイルの名前が 1 つ以上あれば
  `{"total": 合計（見つかったのが 0 個なら None）, "files": 見つかった数, "missing": 見つからない数}`
- 指標: クリーンビルド、再ビルド、ゲートの後の指標を、それぞれ `Exception` を受け止める補助関数を通して計測する。例外ならその指標を `None` にし、
  `metrics["errors"]` に「<指標の名前>: <型>: <文言>」を足す（`KeyboardInterrupt` は受け止めない）。`metrics["errors"]` は最初に空の配列で作る
- `write_result`: `result.json.tmp` に書いて `os.replace`。`BaseException` で一時ファイルを消して（`missing_ok=True`、`OSError` は抑える）送出し直す
- テスト: `test_evaluate.py` の (1)・(2) の `fav_exe_bytes`、(3)、(4)、(7)、(8)、(9)、(11)、(12)、(13)。`test_run.py`（新規）の (1)〜(4)

### Step 5: `cli.py`（決めること 2）

（T11 で変えたところがある。Step 10 と spec の決めること 2 を参照）

- `_eval` を (A) と (B) の 2 つの `try` に分ける
  - (A): 文脈、`prepare`、`evaluate`、`write_result`。`prepare` が返したら `out_dir` を覚える。
    `ConfigError` → 2、`KeyboardInterrupt` → 130（`out_dir` があり、そこに result.json があれば「書き終えています」、なければ「書いていません」）、
    `Exception` → 3（理由とトレースバックを標準エラーに）
  - (B): 要約か JSON の文字列を作って表示し、`sys.stdout.flush()` まで行う。`KeyboardInterrupt` → 130（「書き終えています」）、
    `Exception` → 標準出力のファイル記述子を `os.devnull` に向け直し（`fileno()` が無い・向け直せないときは何もしない）、
    「要約を表示できません」と書いて判定どおりの終了コード
  - 標準エラーへのメッセージは、書き込みの失敗（`OSError`、`ValueError`）を抑える補助関数で書く
- モジュールの docstring の終了コードの説明に、3 に「評価器の想定外の例外」を足す
- テスト: `test_cli.py` の (1)〜(7)。(1) は環境の情報を取る関数（`run._environment`）を差し替えて例外を起こす。
  (2)〜(4) は `os.replace` を、置き換え先が result.json のときだけ介入する関数に差し替える（(4) は本物を呼んでから `KeyboardInterrupt`）。
  (5) は `cli.format_summary` を差し替える。(6) は `os.pipe()` の読み口を閉じ、書き口を `io.TextIOWrapper` で包んで `sys.stdout` にする。
  (7) は書き込みで `OSError` を出す標準エラーに差し替える

### Step 6: バージョンと `loop/` の文書

- `loop/pyproject.toml` の `version` を 0.2.1、`uv lock --offline` で `uv.lock` の `dele` の版だけを更新する（ほかの行が変わらないことを `git diff` で確かめる）
- `test_cli.py` のバージョンの期待値（`--version` と `config show` の 2 箇所）を 0.2.1 に
- `loop/README.md`（終了コード 3 の範囲、G5・G6 で fav が無いとき）、`loop/CHANGELOG.md` に `[0.2.1]`

### Step 7: 型チェックとテスト

```bash
cd loop
uv sync --locked
uv run dele --version
uv run basedpyright
uv run pytest
uv run python -X warn_default_encoding -m pytest
```

### Step 8: 完了確認の評価（spec の検証コマンド）

1. C: の空き、両方の Ollama の `/api/ps`、`which openssl` を確かめる
2. 1 回目: 空の target から評価（クリーンビルドと再ビルドの計測は 0 回）。結果を spec の完了条件と照らす
3. 2 回目: worktree を同じパスで作り直し、target を使い回して評価。`stale_fav_removed: true`、G5・G6 が `pass`、合否が 1 回目と同じ
4. 評価が終わってから、`parens_target_check.py` を `$W\parens` で実行し（終了コード 0）、出力を `data/2026-12-15-parens-target-check.txt` に残す
5. 1 回目の result.json を、`paths` とユーザー名を伏せて `data/2026-12-15-evaluator-v021.json` に置く

### Step 9: 文書（完了時）

- 計測記録（`2026-12-10-evaluator-baseline.md`）に §6「v0.2.1 の評価し直し」（1 回目と 2 回目の結果、`stale_fav_removed`、0.66 秒の手作業の確認、括弧の確認）
- ロードマップの v0.2.1 の状態を「完了（日付。v0.2.0 の読み替えは人の承認待ち）」に
- DELE の README の現在地と計測記録の表

### 最終確認（T10）

- 検証コマンド（spec）を実行し、`loop/` と `docs/dele/` 以外に差分が無いことを確かめる
- tasks.md を COMPLETE にし、code-reviewer でレビューする。評価にかかわる変更をしたら評価し直す

### Step 10: code-reviewer の指摘の対応（T11。2026-12-16）

1. spec の直すこと 12、決めること 1・2・5 の追記のとおりに直し、§テストの追加分を足す（`replace_result_with` は `tests/support.py` に移す）。
   直す前の実装に戻すと新しいテストが失敗することを、指摘ごとに確かめる（対照実験）
2. `parens_target_check.py` の端末の設定を評価器と同じ値に固定する
3. 型チェックとテスト（Step 7 と同じ）
4. spec、plan、tasks を直したので spec-reviewer を通す。指摘を直したら 1〜3 をやり直す
   （spec-reviewer の 3 回目の指摘で、端末の設定を `gates.py` の `CARGO_TERM_ENV` にまとめて `CARGO_TERM_PROGRESS_WHEN=never` を足し、
   `parens_target_check.py` をクレートの `.cargo/config.toml` の `[term]` を打ち消す形に変えた）
5. 評価の前の確認（Step 8 の 1 と同じ: C: の空き、両方の Ollama の `/api/ps`、`openssl`）
6. 括弧の確認: `parens_target_check.py` を `$W\parens-2` で実行し（終了コード 0）、出力を `data/2026-12-16-parens-target-check-term-config.txt` に残す。
   打ち消しを 1 つずつ外したスクリプトの写し（作業用の場所に置く）で、どれも終了コード 1 になることを確かめる。評価の最中には実行しない
7. 3 回目の評価: worktree を同じパスで作り直し、target を使い回し、新しい `--out`（`$W\out-3`）で、環境に `CARGO_TERM_VERBOSE=true`、`CARGO_TERM_QUIET=true`、
   `CARGO_TERM_PROGRESS_WHEN=always` を入れて評価する。結果を spec の完了条件と照らし、伏せた result.json を `data/2026-12-16-evaluator-v021-run3.json` に置く
8. 計測記録の §6、`loop/README.md`・`loop/CHANGELOG.md`、ロードマップと DELE の README の状態、tasks の記録とレビュー記録を更新し、
   検証コマンド（`loop/` と `docs/dele/` 以外に差分が無い）を実行し直し、tasks.md を COMPLETE に戻す
9. T11 の差分（`cli.py`、`gates.py`、`run.py`、テスト、`parens_target_check.py`）を code-reviewer に見せ直す。評価にかかわる変更をしたら評価し直す
   （再レビューの指摘を直したら 3 をやり直し、spec などを直したら spec-reviewer を通す。再レビューの直しは表示と終了の処理だけだったので評価し直さなかった）
10. 作業用の場所を消し、`git worktree list` が 1 行だけであることを確かめる（コードレビューが終わってから。評価し直すときに target を作り直さずに済むように）
