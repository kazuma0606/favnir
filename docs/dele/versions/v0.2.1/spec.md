# DELE v0.2.1 — 評価器の直し（v0.2.0 のコードレビューから）

**前提**: DELE v0.2.0 完了（`a488ea9`。完了条件の読み替えは人の承認待ち）
**対象マイルストーン**: DELE v1.0.0 — Walking Skeleton
**依存関係**: v0.2.0
**ブランチ**: `exp/dele`
**ロードマップ**: [roadmap-dele-v0.1-v1.0.md](../../roadmap/roadmap-dele-v0.1-v1.0.md) の v0.2.1

---

## 背景

v0.2.0 の完了の直前の code-reviewer（HIGH 0、MED 1、LOW 9）は、どれも完了確認の評価（空の target からの評価）の結果には影響しないので、
評価器のコードは直さずに送り先を決めた（[v0.2.0 の tasks](../v0.2.0/tasks.md) のレビュー記録）。そのうち v0.3.0 に送ったものを、
ユーザーの判断で v0.3.0（事前検査）とは別に、先に v0.2.1 として直す。候補を自動で評価する v0.6.0 より前に要るものと、
評価器の誤りを `fail` や `pass` に見せてしまうものなので、事前検査を積む前に片づける。

v0.2.0 の完了条件の読み替え（G4、G8、評価器の固定を v0.6.0 に送ること、`unverified_gates`）は人の承認待ちのまま。
v0.2.1 の完了確認の期待値（G4 が `known_failure`、G8 が `pass`）は、その読み替えを前提にする（§完了条件）。

---

## 直すこと

| # | v0.2.0 のコードレビューの指摘 | 直し方 |
|---|---|---|
| 1 | **MED**: G5・G6 が、共有の target に前の評価で残った古い `fav.exe` で合格し得る（候補が `[[bin]]` の名前、`required-features`、`[build] target` を変えて、G1 が `<target>/fav/debug/fav.exe` を作らなくなった場合。`fav_exe_bytes` も古い値になる） | 決めること 1 |
| 2 | `test_binary_bytes` が、テストのバイナリが 1 つも見つからないと `null` になり、件数が消える | 見出しから実行ファイルの名前が 1 つ以上取れれば、必ず `{"total", "files", "missing"}` を記録する。見つかったものが 0 個なら `total` は `null`。名前が 1 つも取れない（`Doc-tests` の見出しだけなど）ときは、v0.2.0 と同じく `null` |
| 3 | 評価器の想定外の例外（ログを開けない、result.json を書けない）が終了コード 1（`fail`）になり、`error`（3）と区別できない | 決めること 2 |
| 4 | result.json を書く間の `Ctrl+C` | 決めること 2 |
| 5 | 前提のゲートが `known_failure` だと、後のゲートの `skipped` が判定 `pass` に紛れる（いまの基準では起きない） | 決めること 3 |
| 6 | G3 の読み取り: `--target-dir` に括弧があると、テストのバイナリの見出しを数えない（偽の不合格） | 見出しの括弧の中を、行末の `)` までとして読む（`--target-dir` の括弧と空白を許す） |
| 7 | G3 の読み取り: 見出しがあって要約の行が 0 行のときに `error` になる | 決めること 5 |
| 8 | G8 の既知の生成ファイル（`fav/tmp/**`）と既知の問題（WASM の `Cargo.lock`）が、追跡中のファイルの削除まで許す | 決めること 4 |
| 9 | 前のスナップショットを取る順序とコメントがずれている（候補の `HEAD` を読む git が先に走る。読むだけなので害は無い） | 前のスナップショットを、候補の `HEAD` を読むより前に取る（コメントどおり「ほかの何よりも先に」） |
| 10 | 振る舞いのテストが無い | G3 の `--list` の失敗、G5・G6 で fav が無いとき、G8 の前のスナップショットの失敗、共通の git ディレクトリの `hooks/` と `config` の書き換え（§テスト） |
| 11 | （v0.2.1 の spec-reviewer の指摘）G8 の比較の中や、指標の計測の中で想定外の例外が出ると、ほかのゲートの結果ごと失われる（G8 は `_run_gate` の例外の扱いの外にあり、指標は例外を受け止めていない） | G8 は、ほかのゲートと同じく G8 の `error` にして結果を残す。指標は、指標ごとに例外を受け止めてその指標を `null` にし、誤りを `metrics.errors` に残す（`metrics.py` の「測れなくても判定には影響させない」に合わせる） |
| 12 | （v0.2.1 の code-reviewer の指摘）直すこと 11 の漏れ: 前のスナップショットは `GitError`・`OSError` しか受け止めない。開始時の指標（`target_bytes_start`・`free_bytes_start`）は受け止めていない。G8 の例外の結果に `covered` が無い。クリーンビルドの計測の誤りが `clean_build_seconds` の名前だけで、`clean_build_target_bytes` が黙って `null` になる | 前のスナップショットの例外は種類によらず G8 の `error`（`GitError`・`OSError` 以外は理由に「評価器の例外: <型>: <文言>」）。開始時の指標も指標ごとに受け止める（`target_bytes_start` を測れなければ `target_fresh` も `null`）。G8 の例外の結果にも `details.covered` を残す。クリーンビルドの計測の誤りには、両方の指標の名前（`clean_build_seconds, clean_build_target_bytes`）を書く |

同じ code-reviewer の「テスト」の行の前半（信頼境界のプロセス内の試験の一部はほぼ自明、`taskkill` の絶対パスの試験は実装をなぞるだけ）は、
2026-12-10 のユーザーの判断（既存のテストは消さない）に従い、手を入れない。

送り先を変えないもの（v0.2.1 では扱わない）:

- G8 が、同じ大きさで書き換えて mtime を戻した、追跡中で変更の無かったファイルを見落とす → v0.6.0（v0.2.0 の spec §6 の限界）
- 環境変数を消す一覧の漏れ → v0.7.0（許す一覧の方式に移る）
- `.bat`・`.cmd` に解決されたツールへの引数が cmd.exe を通る → v0.7.0

---

## 決めること 1: 古い `fav.exe`

- G1 の `cargo build --locked` の前に、`<target>/fav/debug/fav.exe`（Windows 以外は `fav`）を消す。
  - 読み取り専用の属性で消せなければ（前の候補が付け得る）、書き込みを許してから一度だけ消し直す（`remove_tree` と同じ扱い。v0.2.1 の code-reviewer の指摘）。
  - それでも消せなければ（削除を許さない共有モードで別のプロセスが開いている、ディレクトリになっている、など）G1 を `error` にし、ビルドしない（評価器の環境の問題）。
    Windows でも、ほかのハードリンクが残る名前は実行中でも消せる（cargo の `debug/fav.exe` は普通 `deps/` の実行ファイルのハードリンク）。
    2026-12-16 にこの機械（Windows 11）で確かめた（`ping.exe` の写しとそのハードリンク）: 別の名前で実行中のハードリンクも、ほかの名前が残る実行中の名前も消せる。
    名前が 1 つだけの実行中のファイルと読み取り専用の属性は WinError 5、`FILE_SHARE_DELETE` を付けずに開かれていると（Python の `open` がそう）WinError 32 で消せない
    （名前が 1 つだけの実行中のファイルは、v0.2.1 の code-reviewer の再レビューで分かり、確かめた。消し直しても消せないので G1 は `error`）。
    理由には、`<target>` に置き換えたパスと OS の文言を書く。
  - G1 の `details` に、消したかどうか（`stale_fav_removed`: `true` か `false`）を残す。target を使い回す評価で、実際に消してから作り直したことを結果で確かめられるように。
  - 2026-12-15 に本物の cargo で確かめた（favnir の `fav/target`、手作業）: 何も変えずに `fav.exe` だけを消して `cargo build --locked` を実行すると、
    cargo はビルドし直さずに（0.66 秒）`deps/` の実行ファイルから `fav.exe` を同じ中身で作り直す。消しても再ビルドの時間は増えない。
- G1 が `pass` なのに fav の実行ファイルが無ければ、G5・G6 を `fail` にする（v0.2.0 は `error`）。
  CI も `./target/debug/fav` を実行する手順で落ちるので、候補の問題として扱う。
  理由には「G1 が合格したのに fav の実行ファイルがありません」とパス（`<target>` に置き換えたもの）を書く。
  G5・G6 は G1 が `pass` のときだけ実行されるので、ここに来るのは G1 が合格した後に限る。
- テストで fav を差し替えたとき（`Tools.fav` を指定したとき）は、G5・G6 はそれを使い、実行ファイルの有無を見ない（v0.2.0 と同じ）。G1 の前に消すのは、差し替えの有無によらない。
- `fav_exe_bytes` は、G1 を評価して `pass` だったときだけ記録する。それ以外（G1 を選んでいない、G1 が `pass` でない）は `null`。
  v0.2.0 は G1 の結果によらず `<target>/fav/debug/fav.exe` の大きさを記録したので、`--gate G3` だけの評価でも前の評価の値が入った。
- クリーンビルドの計測（使い捨ての target）と再ビルドの計測は変えない。

## 決めること 2: 想定外の例外と `Ctrl+C`

`dele eval` の処理を、(A) 評価して result.json を書き終えるまでと、(B) 書き終えた後の表示に分けて扱う。

| いつ | 何が起きた | 終了コード | 標準エラーに書くこと |
|---|---|---|---|
| (A) | `ConfigError` | 2 | `dele: エラー: <理由>`（v0.2.0 と同じ） |
| (A) | ほかの例外（ゲートの外の処理、result.json を書けない、など） | 3 | `dele: エラー: 評価器の想定外の例外です（判定できません）: <型>: <文言>` とトレースバック |
| (A) | `Ctrl+C` | 130 | この評価が書いた result.json（`run_id` が同じ）が無ければ `dele: 中断しました（実行中のプロセスは止めました。結果は書いていません）`（v0.2.0 と同じ）、あれば下と同じ |
| (B) | `Ctrl+C` | 130 | `dele: 中断しました（結果は <out>/result.json に書き終えています）` |
| (B) | ほかの例外（標準出力が閉じている、など） | 判定どおり（0・1・3） | `dele: 要約を表示できません（結果は <out>/result.json に書き終えています）: <型>: <文言>` |

- (A) の想定外の例外では result.json は書かない（書けなかった）。ただし候補のコードは評価中に `<out>` に書け得るので、終了コード 3 や 130 のときにも
  候補が置いた result.json が残り得る。v0.6.0 のループは、result.json があるかどうかだけで判断しない（照合の方法は v0.6.0 で決める。ロードマップの v0.6.0 の持ち越し）。
  (B) の例外では result.json は完全な形で残っているので、表示の失敗で判定を変えない。
- (B) は、要約（または JSON）を書いたうえで `sys.stdout.flush()` まで行う。パイプにつながった標準出力はためてから書くので、
  短い要約では書き込みの失敗が `print` ではなく flush で起きる。flush を (B) の中で行わないと、失敗が Python の終了の時の flush まで遅れ、
  終了コードが 120 になる。(B) で失敗したら、標準出力のファイル記述子を `os.devnull` に向け直し（Python の文書の SIGPIPE の注記と同じ方法）、
  終了の時の flush が残りのデータで再び失敗しないようにする。向け直せない標準出力（テストで差し替えたものなど）なら何もしない。
- 標準エラーへの書き込み（上の表のメッセージ）が失敗しても、その例外は抑え、表のとおりの終了コードで終わる。
  抑えるのは例外の種類によらず、書いている最中の 2 度目の `Ctrl+C` も含む。標準エラーが無い（`sys.stderr` が `None`。`pythonw` など）ときは何も書かない
  （`print(file=None)` は標準出力に書いてしまう）。（v0.2.1 の code-reviewer の指摘）
  書けなかったとき（`Ctrl+C` を除く）は、標準出力と同じく標準エラーのファイル記述子を `os.devnull` に向け直す。標準エラーも行単位でためるので、
  書けなかったデータが終了の時の flush で再び失敗し、終了コードが 120 になるため（v0.2.1 の code-reviewer の再レビュー。本物のパイプで再現した）。
- ゲートの関数の中の例外は、v0.2.0 と同じくゲートの `error` にして評価を続ける（`_run_gate`）。G8 の比較の中の例外も同じ扱いにし、
  指標の計測の中の例外は、その指標を `null` にして `metrics.errors` に残す（直すこと 11）。
  (A) の「ほかの例外」は、それ以外の場所（評価器や環境の情報の取得、結果の組み立て、結果を書く処理など）のもの。
- result.json は、同じディレクトリの一時ファイル（`result.json.tmp`）に書いてから `os.replace` で置き換える。
  `<out>/result.json` は、完全なものがあるか、無いかのどちらかになる。途中で例外や `Ctrl+C` が来たら一時ファイルを消す
  （消すときの誤りは抑える。`os.replace` の直後の `Ctrl+C` で一時ファイルが既に無くても、元の `KeyboardInterrupt` を隠さない）。
- (A) の `Ctrl+C` のメッセージを分けるときは、評価が結果を作り終えた後に限ってディスクの `<out>/result.json` を読み、
  その `run_id` がこの評価のものと同じときだけ「書き終えています」にする。ファイルがあるだけでは決めない
  （`--out` は `prepare` で「存在しないか空」と確かめるが、候補のコードは評価中にそこへ書け得る。v0.2.1 の code-reviewer の指摘）。
  結果を作り終える前の `Ctrl+C` と、確かめられないもの（無い、64 MiB を超える（先頭から 64 MiB と 1 バイトまでしか読まない）、読めない、JSON でない、オブジェクトでない、深すぎる入れ子、読む間の 2 度目の `Ctrl+C`）は
  「書いていません」。`run_id` はクリーンビルドの計測の間に target のディレクトリの名前として候補から見え得るので、この照合が防ぐのは偶然の一致までで、
  悪意のある候補には効かない（v0.2.1 の spec-reviewer の指摘。v0.6.0 で、ループが渡す一回限りの値で照合する）。
  (B) の `Ctrl+C` は、`write_result` が返した後なので読み直さずに「書き終えています」にする。
- 終了コードの一覧（0・1・2・3・130）は変えない。

## 決めること 3: `skipped` を判定 `pass` に紛れさせない

- `baseline.toml` の `known_failures` に `G1` を書けなくする（読み込みで `ConfigError`。G8 と同じ扱い）。G5・G6 の前提なので。
- 判定の規則に 1 つ足す: どれかが `fail` なら `fail`。そうでなく、どれかが `error` **か `skipped`** なら `error`。それ以外は `pass`。
  G1 を既知の失敗にできなければ、`skipped` は G1 が `fail` か `error` のときだけ起きる（前者は判定が既に `fail`、後者は既に `error`）ので、結果は変わらない。
  前提のゲートの状態の扱いを将来変えたときに、確かめていないゲートが `pass` に紛れないための決まり。
- `unverified_gates` は変えない（`known_failure` のゲートだけ）。

## 決めること 4: G8 で既知として扱う変更の範囲

`generated` と `known_issues` に当たるパスの変更でも、**評価の後の状態**が次の表で「既知」のときだけ、既知として扱う。それ以外は `unexpected`。
状態の 2 文字は `git status --porcelain=v1` の `XY`（X が index の側、Y が作業ツリーの側）。

| 評価の後の状態 | 意味 | 扱い |
|---|---|---|
| `??` | 追跡していないファイル | 既知 |
| `!!` | 無視されたファイル | 既知 |
| （`git status` に出ない） | 変更が無くなった（追跡していないファイルが消えた、追跡中のファイルが元に戻った） | 既知 |
| Y が `M`（` M`、`MM`、`AM` など） | 作業ツリーのファイルの中身が変わった | 既知（2026-12-09 の `gen_order_test.csv`、WASM の `Cargo.lock` は ` M`） |
| Y が空白（`M `、`A ` など） | 作業ツリーは index と同じ | 既知 |
| Y がそれ以外 | 追跡中のファイルが消えた（` D`、`MD`、`AD`）、種類が変わった（` T`）、intent-to-add（` A`）、未マージ（`AA`、`UA`、`DD`、`UD`、`UU` など） | `unexpected` |

- X（index の側）は見ない。評価中の index の変更は、v0.2.0 から `worktree/index` のハッシュで検出している（G8 の `git_meta_changed`）。
  X も見ると、評価の前から index に変更が入っていた候補（`MM`、`AM`）で偽の不合格が起き得る。
- 同じパスが 2 行で出たとき（`git rm --cached` の後の `D ` と `??` など）は、後の行の状態を使う（v0.2.0 と同じ。index の変更は上のとおり別に検出する）。
- 追跡中のテストの入力（`fav/tmp/hello.fav` など。消えると `bootstrap_c2_artifact_roundtrip` が落ちる）を評価中に消すと、G8 が `fail` になる。
- 評価の前の状態は見ない（評価の前に既に変更されていたパスでも、評価の後の状態で決める）。
- 分類（`kind`）の値は v0.2.0 と同じ 3 つ（`generated`、`known_issue`、`unexpected`）。

## 決めること 5: G3 の見出しと要約の行

`cargo test --no-fail-fast` の出力の、テストのバイナリの見出し（`Running`、`Doc-tests`）の数と、libtest の要約の行の数で次のように決める
（起動の誤りと、終了コードが 0 でないときの扱いは v0.2.0 と同じで、これより先に決まる）。

| 見出し | 要約の行 | 状態 | 理由 |
|---|---|---|---|
| 0 個 | 0 行 | `error` | 出力を読めない（v0.2.0 と同じ） |
| 0 個 | 1 行以上 | `error`（v0.2.0 は `fail`） | 見出しを読めていない。項目 6 と同じく読み取りの誤りで起きる |
| 1 個以上 | 0 行 | `fail`（v0.2.0 は `error`） | テストのバイナリが要約の行を出さずに終わった（テストの中の `process::exit(0)` など）。候補の問題 |
| 1 個以上 | 1 行以上で数が違う | `fail`（v0.2.0 と同じ） | 同上 |

失敗したテストの件数による `fail` は、見出しが 0 個かどうかを確かめた後、数を比べる前（v0.2.0 と同じ順序）。

3 行目（見出しはあるのに要約の行が 0 行）も、libtest の出力の形が変わるなど読み取りの誤りで起こり得る。それでも `fail` にするのは、
ツールチェーンや出力の形が変わったときは、基準コミットの評価で全ゲートの結果が変わって気づけるのに対し、候補がテストの中で
`process::exit(0)` を呼ぶ形は、ほかのゲートでは気づけないため（ロードマップの決めたこと）。

見出しを読める形で確実に出させるため、cargo に渡す環境変数に `CARGO_TERM_QUIET=false`、`CARGO_TERM_VERBOSE=false`、`CARGO_TERM_PROGRESS_WHEN=never` を足す
（`CARGO_TERM_COLOR=never` と同じ扱い。値は `gates.py` の `CARGO_TERM_ENV` にまとめ、`parens_target_check.py` もそれを読み込む）。
候補の `.cargo/config.toml` の `[term] quiet = true` や、利用者の環境の `CARGO_TERM_QUIET` で見出しが消えると、2 行目の `error` になるため。
`[term] verbose = true` や `CARGO_TERM_VERBOSE` では、見出しが ``Running `<実行ファイルのパス>` ``（コマンドの形）に変わり、
target のパスに空白や括弧があると数えられずに偽の `fail` になるため（v0.2.1 の code-reviewer の指摘。2026-12-16 に `parens_target_check.py` で再現した）。
`[term] progress = { when = "always" }` では、端末につながっていなくても `\r` で区切った進捗の表示が出力に混ざるため（v0.2.1 の spec-reviewer の指摘。
2026-12-16 に本物の cargo で確かめた。小さなクレートでは見出しの数は崩れなかったが、出力の形を変えるので同じ扱いにする）。
cargo では、環境変数が設定ファイルより優先される。

---

## 結果の形の変わるところ

スキーマの名前（`dele.eval/1`）は変えない（読み手はまだ無く、項目の追加と値の意味の小さな変更だけなので）。

| 項目 | v0.2.0 | v0.2.1 |
|---|---|---|
| G5・G6 の状態（G1 が `pass` なのに fav が無い） | `error` | `fail` |
| G1 の `details` | `{}` | `{"stale_fav_removed": true か false}`（消せなかったときは `error` と理由だけで、`details` は `{}`） |
| G3 の状態 | 決めること 5 の表の各行の括弧書き（「v0.2.0 は …」） | 決めること 5 の表の「状態」 |
| G8 の状態（比較の中の例外） | 評価全体が終了コード 1 で終わる | G8 の `error` |
| 指標の計測の中の例外 | 評価全体が終了コード 1 で終わる | その指標が `null`。`metrics.errors`（新しい項目。文字列の配列で、誤りが無ければ空）に「<指標の名前>: <型>: <文言>」。1 つの計測で複数の指標を測るものは、名前を「, 」でつなぐ（`clean_build_seconds, clean_build_target_bytes`） |
| `metrics.fav_exe_bytes` | G1 の結果によらず、ファイルの大きさ | G1 が `pass` のときだけ。ほかは `null` |
| `metrics.test_binary_bytes` | 1 つも見つからないと `null` | 実行ファイルの名前が取れれば `{"total", "files", "missing"}`（見つかったのが 0 個なら `total` が `null`） |
| cargo に渡す環境変数 | `CARGO_TERM_COLOR=never` | 加えて `CARGO_TERM_QUIET=false`、`CARGO_TERM_VERBOSE=false`、`CARGO_TERM_PROGRESS_WHEN=never` |
| `metrics.target_bytes_start`・`free_bytes_start`・`target_fresh` | 測れないと評価全体が終了コード 1 で終わる | 測れなければ `null`（`target_bytes_start` を測れなければ `target_fresh` も `null`）。誤りは `metrics.errors` に |
| G8 の `details.covered`（G8 の比較の中の例外） | — | ほかのときと同じく残す |
| 判定 | `skipped` は判定に影響しない | `skipped` があって `fail` が無ければ `error` |
| G8 の `kind` | パスのパターンだけで決める | パターンに当たっても、評価の後の状態が決めること 4 の表で「既知」でなければ `unexpected` |

---

## テスト

偽のツールの `cargo build` に、fav の実行ファイルを作らない振る舞い（`no_exe`）を足す。
偽のツールの `tools()` は常に偽の fav を設定するので、G1 でビルドした fav を使う評価は `dataclasses.replace(tools, fav=None)` で作る。

| ファイル | 足すテスト |
|---|---|
| `test_evaluate.py` | (1) target に古い fav の実行ファイルを置き、G1 が fav を作らない候補を、fav を差し替えずに評価すると、古いファイルが消え、G1 が `pass`（`stale_fav_removed` が `true`）、G5・G6 が `fail`（理由が「G1 が合格したのに fav の実行ファイルがありません」で、パスが `<target>` に置き換わる）、fav は起動しない、`fav_exe_bytes` が `null`。(2) fav の実行ファイルの場所にディレクトリがあって消せないと、G1 が `error`（理由に `<target>`、`details` が `{}`）で、cargo の `build` を起動せず、`fav_exe_bytes` が `null`。(3) `--gate G3` だけの評価では、古い fav があっても `fav_exe_bytes` が `null`。(4) 全部合格の評価で `fav_exe_bytes` が記録され、`stale_fav_removed` が `false`（1 回目）と `true`（target を使い回した 2 回目）。(5) G3 の `--list` が終了コード 1 だと G3 が `fail`。(6) G3 の決めること 5 の表の 4 行（見出しも要約の行も無い → `error`、見出しが無く要約の行がある → `error`、見出しがあって要約の行が無い → `fail`、数が違う → `fail`。最後の行は v0.2.0 のテストがある）。(7) `test_binary_bytes` で、テストのバイナリが見つからないとき件数が残る（`total` が `null`、`files` が 0、`missing` が 1）。(8) G8 の前のスナップショットを取れないと G8 が `error`（ほかのゲートは評価する）。(9) 評価中に共通の git ディレクトリの `config` に 1 行足す（元の中身を残し、git が読める形のまま）・`hooks/` にファイルを足すと G8 が `fail`（`git_meta_changed` が `common/config`、`common/hooks/<名前>`）。(10) 評価中に追跡中の `fav/tmp/` のファイルを消すと G8 が `fail`。(11) 前のスナップショットが、候補に対するほかのどの git より先に取られる（`dele.evaluator.workspace.run_git` を、argv を記録してから本物を呼ぶ関数に差し替え、最初の呼び出しが `status` であることを確かめる）。(12) G8 の比較の中で例外が出ると G8 が `error` で、ほかのゲートの結果は残る。(13) 指標の計測の中で例外が出ると（G3 のログを読む関数を差し替える）、その指標が `null`、`metrics.errors` に指標の名前、ゲートの状態と判定は変わらない。全部合格の評価では `metrics.errors` が空。(14) cargo に `CARGO_TERM_QUIET=false`、`CARGO_TERM_VERBOSE=false`、`CARGO_TERM_PROGRESS_WHEN=never` が渡る（利用者の環境に `true`・`true`・`always` があっても）。以下は code-reviewer の指摘による: (15) 古い fav の実行ファイルが読み取り専用でも消え、G1 が `pass`（`stale_fav_removed` が `true`）。(1) の「fav は起動しない」は G5・G6 の `steps` が空であることで確かめる。(16) 開始時の target の容量と空き容量を測れないと、その指標と `target_fresh` が `null`、`metrics.errors` に指標の名前、判定は `pass`。(17) クリーンビルドの計測で例外が出ると、両方の指標が `null` で、`metrics.errors` に両方の名前。以下は spec-reviewer の 3 回目の指摘による: (18) 古い fav の実行ファイルを削除を許さない共有モードで開いたまま（読み取り専用でもある）評価すると、G1 が `error`（理由に `<target>`）で、cargo の `build` を起動しない（Windows だけ。ほかの OS では skip）。(19) 空き容量だけを測れないとき、`target_fresh` は真偽値のまま。(8) は `GitError` のほか、想定外の例外（`RuntimeError`）でも G8 が `error`。(12) は `details.covered` も確かめる |
| `test_workspace.py` | `compare` が、既知のパターンに当たるパスで、評価の後の状態が ` D`・`MD`・` T`・` A` なら `unexpected`、` M`・`MM`・`AM`・`M `・`??`・`!!`・変更が無くなったものなら既知にする（X を見ないことを両方向から確かめる） |
| `test_parsing.py` | 見出しの括弧の中に括弧と空白があるパス（`C:\x (1)\target\...\fav-0123.exe`）を数え、実行ファイルの名前を取り出す |
| `test_baseline.py` | `known_failures` に `G1` があると `ConfigError` |
| `test_model.py`（新規） | 判定の規則: `skipped` と `pass` だけなら `error`、`skipped` と `fail` なら `fail`、`known_failure` と `pass` なら `pass` |
| `test_run.py`（新規） | `write_result`: (1) 成功すると result.json があり、一時ファイルが残らない。(2) `os.replace` が `OSError` を出すと、一時ファイルが消えて result.json も無く、例外がそのまま出る。(3) `os.replace` が `KeyboardInterrupt` を出しても同じ。(4) 本物の `os.replace` の後に `KeyboardInterrupt` が出ると、`KeyboardInterrupt` がそのまま出て（後片付けの誤りで隠れない）、result.json は完全な JSON で残り、一時ファイルは無い。`os.replace` の差し替えは、置き換え先が result.json のときだけ介入する |
| `test_cli.py` | (1) 評価の中のゲートの外の処理（環境の情報の取得）で例外が出ると、終了コード 3、標準エラーに理由とトレースバック、result.json が無い。(2) `os.replace` が `OSError` を出して result.json を書けないと、終了コード 3、result.json も一時ファイルも無い。(3) `os.replace` が `KeyboardInterrupt` を出すと、終了コード 130、メッセージが「結果は書いていません」、result.json も一時ファイルも無い。(4) 本物の `os.replace` の後に `KeyboardInterrupt` が出ると（(A) の後半）、終了コード 130、メッセージが「書き終えています」。(5) 要約を作る間の `Ctrl+C` で終了コード 130、result.json は完全な JSON、メッセージが「書き終えています」。(6) 標準出力を、読み口を閉じた本物のパイプにすると（`--json` と要約の両方）、終了コードが判定どおり（0）、メッセージが「要約を表示できません」で、その後の標準出力の flush（終了の時の flush にあたる）が失敗しない。(7) 標準エラーへの書き込みが失敗しても、終了コードは表のとおり。(8) バージョンの期待値を 0.2.1 に（`--version` と `config show` の 2 箇所）。以下は code-reviewer の指摘による: (9) 評価が結果を作り終えた後、候補の役が `<out>/result.json` を置き、`os.replace` の前に `KeyboardInterrupt` が出ると、メッセージが「結果は書いていません」（置くものは、別の `run_id`、壊れた JSON、`[]`、深い入れ子の 4 通り）。(10) 標準エラーが `None` のときと、標準エラーへの書き込みが `KeyboardInterrupt` を出すとき、評価中の `Ctrl+C` の終了コードが 130 のままで、標準出力に何も書かない。以下は code-reviewer の再レビューによる: (11) 標準出力と標準エラーの両方を、読み口を閉じた本物のパイプにすると（標準エラーは行単位でためる）、終了コードが判定どおり（0）で、その後の両方の flush が失敗しない。(12) 本物のプロセス（`python -m dele eval`）の標準エラーを、読み口を閉じたパイプにして設定の誤りを起こすと、終了コードが 2（終了の時の flush まで通す）。(13) 上限を小さく差し替えると、この評価が書いた result.json でも、中断のメッセージが「書いていません」。`os.replace` の差し替え（`replace_result_with`）は、置き換え先が result.json のときだけ介入し、`test_cli.py` と `test_run.py` で共有する（`tests/support.py`） |

---

## 完了条件

v0.2.1 の完了確認の期待値（G4 が `known_failure`、G8 が `pass`）は、v0.2.0 の完了条件の読み替え（人の承認待ち）を前提にする。
承認されるまでは、tasks.md を COMPLETE にしたうえで、ロードマップと README に「完了（v0.2.0 の読み替えは人の承認待ち）」と書く（v0.2.0 と同じ形）。
読み替えが退けられたら、v0.2.0 の spec の手順（G4 を実行する形などに書き直して評価し直す）に従い、v0.2.1 の完了確認もそれに合わせてやり直す。

- [ ] 上の 12 項目を直し、§テストのテストを足す
- [ ] 基準コミット（`9f319ac`）の linked worktree を、空の target から `dele eval` で評価し（クリーンビルドと再ビルドの計測は 0 回）、v0.2.0 と同じ結果になる
  - G1、G2、G3、G5、G6、G7 が `pass`、G4 が `known_failure`、G8 が `pass`（変更は既知の生成ファイルと既知の問題だけ。すべて ` M`）。判定 `pass`、`complete` が `true`、終了コード 0
  - テスト名 4,643 件（不足 0、追加 0）、合格 5,242、失敗 0、無視 95、テストのバイナリ 5 個と要約の行 5 行。G5 の既定経路の E0024 が 13 件
  - G1 の `stale_fav_removed` が `false`、`fav_exe_bytes` と `test_binary_bytes`（4 ファイル、`missing` 0）が記録される
- [ ] 同じ target を使い回し、worktree を同じパスで作り直してもう一度評価し、同じ合否になる。G1 の `stale_fav_removed` が `true` で、G5・G6 が `pass`（G1 が消した `fav.exe` を cargo が作り直した）。
  worktree を作り直すとファイルの更新時刻が変わるので、2 回目の G1 は fav のクレートをビルドし直す。「消してもビルドし直さない」ことは、この 2 回目ではなく、決めること 1 の手作業の確認で確かめた
- [ ] code-reviewer と spec-reviewer の指摘（直すこと 12、決めること 1・2・5 の追記）を直した後、評価器が cargo に渡す環境が変わるので、同じ target を使い回し、
  worktree を同じパスで作り直して 3 回目の評価をする（利用者の環境に `CARGO_TERM_VERBOSE=true`、`CARGO_TERM_QUIET=true`、`CARGO_TERM_PROGRESS_WHEN=always` を入れる）。期待値:
  - 合否は 1 回目と同じ（G4 が `known_failure`、ほかが `pass`、判定 `pass`、`complete`、終了コード 0）。`stale_fav_removed` が `true`
  - テスト名 4,643 件（不足 0、追加 0）、合格 5,242・失敗 0・無視 95、テストのバイナリ 5 個と要約の行 5 行、E0024 が 13 件、`test_binary_bytes` が 4 ファイル（`missing` 0）
  - `metrics.errors` が空。G8 の変更は 3 件とも ` M`
  - その条件で実行した証拠: result.json の `environment.build_env_vars` に 3 つの名前が出る（評価器が受け取った環境の名前）。G3 のログに ``Running ` `` で始まる行と `\r` が無い
  - 利用者の環境の値が評価器の値で上書きされることは単体テスト (14) で確かめ済みで、候補の設定ファイルに勝つことは括弧の確認で確かめる。3 回目の評価の主な価値は、
    直した後の評価器で基準コミットの結果が変わらないこと（回帰の確認）
- [ ] 括弧と空白を含む `--target-dir` での G3 の見出しの読み取りを、本物の cargo の出力で確かめる（`docs/dele/measurements/scripts/parens_target_check.py`。
  lib、bin、結合テスト、ドキュメントテストを持つ小さなクレートで `cargo test` を実行し、見出しの数が要約の行の数と同じで、取り出した実行ファイルの名前が `deps/` に実在する）。評価の最中には実行しない。
  code-reviewer と spec-reviewer の指摘の後は、クレートの `.cargo/config.toml` に `[term] verbose = true`、`quiet = true`、`progress = { when = "always", width = 80 }` を書き、
  cargo には評価器の `CARGO_TERM_ENV` をそのまま渡して実行し、終了コード 0（加えて、出力に `\r` が無い）。打ち消しを 1 つずつ外したスクリプトの写しでは、
  どれも終了コード 1 になる（確かめが空回りしないこと）
- [ ] `uv run basedpyright` の終了コードが 0
- [ ] `uv run pytest` と `uv run python -X warn_default_encoding -m pytest` が、失敗 0 件、skip 0 件（Windows）
- [ ] `uv sync --locked` が通る。実行時の依存は 0 件のまま。`uv run dele --version` が `dele 0.2.1`
- [ ] `loop/` と `docs/dele/` 以外に差分が無い（`.claude/settings.local.json` を除く）
- [ ] 評価し直しの結果を計測記録（`2026-12-10-evaluator-baseline.md` の §6）に書く。1 回目の結果の JSON（`paths` とユーザー名を伏せたもの）を
  `docs/dele/measurements/data/2026-12-15-evaluator-v021.json`、括弧の確認の出力を `docs/dele/measurements/data/2026-12-15-parens-target-check.txt` に置く。
  §6 には、2 回目の評価の G1・G5・G6 と `stale_fav_removed`、決めること 1 の手作業の確認（0.66 秒）も書く。
  3 回目の評価の結果（伏せた result.json を `docs/dele/measurements/data/2026-12-16-evaluator-v021-run3.json`）と、設定ファイルを置いた括弧の確認の出力
  （`docs/dele/measurements/data/2026-12-16-parens-target-check-term-config.txt`）、打ち消しを外した対照の結果も §6 に書く。
  `2026-12-15-parens-target-check.txt` は、端末の設定を固定する前のスクリプトの出力だと §6 に注記する
- [ ] 完了時の文書の更新: ロードマップの v0.2.1 の状態を「完了（日付。v0.2.0 の読み替えは人の承認待ち）」に、DELE の README の現在地と計測記録の表を更新する。
  `loop/README.md` と `loop/CHANGELOG.md` に 0.2.1 の変更を書く

計画の段階で済ませたもの（完了条件ではない）: ロードマップの v0.2.1 の行と節、v0.3.0 の持ち越しの移動、v0.3.0 の扱いのユーザーの判断（ロードマップ、README、
ADR-003 の改訂の行・未決定事項・G8 の行、v0.2.0 の spec と tasks への追記）、`parens_target_check.py` を書いたこと（実行は完了確認で、評価の後に行う）。

完了確認の結果が v0.2.0 と食い違ったときは、v0.2.0 の spec の完了条件の手順（差分を出す → 環境か評価器かを分ける → 記録して、評価器の誤りなら直して評価し直す）で扱う。
人の判断なしに `baseline.toml`、基準のテスト名の一覧、ゲートの条件を変えない。

---

## 検証コマンド

```bash
BASE=9f319ac677a9ea53a168f9972d7a78571986d230      # favnir v110.0.1（v0.2.0 と同じ）
cd loop
uv sync --locked
uv run dele --version                                # dele 0.2.1
uv run basedpyright
uv run pytest
uv run python -X warn_default_encoding -m pytest
cd ..
git status --porcelain --untracked-files=all -- . ":(exclude)loop" ":(exclude)docs/dele" ":(exclude).claude/settings.local.json"
git diff --exit-code --stat "$BASE" -- . ":(exclude)loop" ":(exclude)docs/dele" ":(exclude).claude/settings.local.json"
```

完了確認の評価（Git Bash。カレントディレクトリはリポジトリのルート。v0.2.0 の検証コマンドの注記と同じく、`openssl` が `PATH` にあること、worktree を `core.autocrlf=false` で作ること）:

```bash
W="$(cygpath -w "$LOCALAPPDATA/dele-v021")"
which openssl
git -c core.autocrlf=false worktree add --detach "$W\wt" 9f319ac677a9ea53a168f9972d7a78571986d230
uv run --locked --project loop dele eval --candidate "$W\wt" --target-dir "$W\target" --out "$W\out-1"
# 2 回目: worktree を同じパスで作り直し（1 回目で書き換わった fav/tmp と Cargo.lock を戻す）、target を使い回す
git worktree remove --force "$W\wt"
git -c core.autocrlf=false worktree add --detach "$W\wt" 9f319ac677a9ea53a168f9972d7a78571986d230
uv run --locked --project loop dele eval --candidate "$W\wt" --target-dir "$W\target" --out "$W\out-2"
# 括弧と空白を含む target での読み取り（評価が終わってから。クレートと target は $W の下に作る）。終了コードが 0 であることを確かめる
PYTHONIOENCODING=utf-8 uv run --locked --project loop python docs/dele/measurements/scripts/parens_target_check.py "$W\parens" \
  > docs/dele/measurements/data/2026-12-15-parens-target-check.txt; echo "exit=$?"
# --- code-reviewer と spec-reviewer の指摘の後（2026-12-16）---
# 括弧の確認（設定ファイルの [term] を評価器の値で打ち消す形）。評価の最中には実行しない
PYTHONIOENCODING=utf-8 uv run --locked --project loop python docs/dele/measurements/scripts/parens_target_check.py "$W\parens-2" \
  > docs/dele/measurements/data/2026-12-16-parens-target-check-term-config.txt; echo "exit=$?"
# 3 回目: worktree を同じパスで作り直し、target を使い回し、利用者の環境に逆の端末の設定を入れる
git worktree remove --force "$W\wt"
git -c core.autocrlf=false worktree add --detach "$W\wt" 9f319ac677a9ea53a168f9972d7a78571986d230
CARGO_TERM_VERBOSE=true CARGO_TERM_QUIET=true CARGO_TERM_PROGRESS_WHEN=always \
  uv run --locked --project loop dele eval --candidate "$W\wt" --target-dir "$W\target" --out "$W\out-3"; echo "exit=$?"
grep -c '^ *Running `' "$W\out-3/logs/04-G3-test.log"      # 0（\r の有無は §6 の記録で確かめる）
# 片づけ（コードレビューが終わってから）
git worktree remove --force "$W\wt"
rm -rf "$W"
git worktree list                                    # 1 行だけ
```

`parens_target_check.py` は、渡されたディレクトリの下に小さなクレート（lib、bin、`tests/` の結合テスト、ドキュメントテスト）を書き、
`<dir>\p (1)\target` を `CARGO_TARGET_DIR` にして `cargo test --offline --no-fail-fast` を実行し、出力を `dele.evaluator.parsing` の
`cargo_test_binaries` と `cargo_test_totals` で読む。見出しの数（4 個: lib、bin、結合テスト、ドキュメントテスト）と要約の行の数が同じで、
取り出した実行ファイルの名前（3 個）が `<target>\debug\deps\` に実在し、`Running` の見出し（3 個）がどれも `p (1)` を含めば終了コード 0
（cargo が相対パスで見出しを出した場合に、確かめが空回りしないように）。結果を 1 行ずつ表示する（パスは `<dir>` に置き換える）。
対照として、v0.2.0 の見出しの正規表現で数えた数（1 個になる）も表示する。引数が無ければ使い方を表示して終了コード 2。
2026-12-16 からは、クレートに `.cargo/config.toml`（`[term]` の `verbose`・`quiet`・`progress`）も書き、cargo には `dele.evaluator.gates.CARGO_TERM_ENV` を渡し、
設定ファイルの中身と渡した値を表示し、出力に `\r` が無いことも条件にする。

---

## 着手前の注意

- 評価の前に、両方の Ollama（11435 と WSL の 11434）がモデルを読み込んでいないことを `/api/ps` で確かめる（読むだけ）
- 評価の間は、同じマシンで別の `cargo test` を走らせない。G4 は実行しない（`known_failure`）
- 1 回目は約 10 分、ディスクは約 8.8 GB（v0.2.0 の 3 回目の、クリーンビルドの計測を除いた分）。C: の空きは 30 GB 以上（ADR-004）
- 2 回目は、worktree を作り直したことで fav のクレートと、それに依存するもの（テスト、WASM）がビルドし直しになるので、約 5〜8 分の見込み
- 評価の結果に完了条件と違うところがあれば、テストが落ちたときに限り、worktree を作り直してもう 1 回だけ評価し直し、両方を記録する（v0.2.0 と同じ）
- リポジトリに置く JSON と記録では、ユーザー名を含む絶対パスを伏せる

---

## スコープ外

- 事前検査（v0.3.0）。v0.3.0 の扱いについてのユーザーの判断（`bootstrap_*` の `#[ignore]` を外す変更と `build.rs` の追加・変更は人の判断ゲートへ、
  `rust-toolchain.toml` の追加・変更は却下）は、ロードマップ、README、ADR-003 の未決定事項、v0.2.0 の spec に記録するだけ。ADR-003 §3 の表に入れるのは v0.3.0
- 「送り先を変えないもの」の 3 つ
- result.json を置き換える前の fsync（電源断に備える。v0.2.1 の code-reviewer の指摘）→ v0.6.0（ループが result.json を読み始める版）
- v0.2.0 の完了条件の読み替えの承認（人の判断を待つ）
- 古い `fav.exe` を消せずに G1 が `error` になったとき、同じロックで G3 の `cargo test --no-run`（`fav/tests/integration.rs` が fav の bin を要るので、
  `debug/fav.exe` を置き直す）も失敗し、判定が `fail` になり得る（v0.2.1 の code-reviewer の再レビュー。推測で、起きる条件はまれ）→ v0.7.0
  （ジョブオブジェクトで評価の子プロセスを片づける版。ロードマップの v0.7.0 の持ち越し）。背景の「評価器の誤りを `fail` に見せてしまうもの」の種類だが、
  外のプロセスがロックしたときだけ起き、根本の原因（残った子プロセス）はジョブオブジェクトで扱うので、v0.2.1 では直さない
- POSIX で `<out>/result.json` が FIFO だと、中断のときの `_written_by` が開くところで止まる（2 度目の `Ctrl+C` で抜けられる）。評価は Windows だけなので扱わない

---

## 変更するファイル

| ファイル | 変更 |
|---|---|
| `loop/src/dele/evaluator/gates.py` | G1 の前に fav を消す（`stale_fav_removed`、読み取り専用なら消し直す）、G5・G6 で fav が無ければ `fail`、G3 の見出しと要約の行の判定、cargo に渡す端末の設定（`CARGO_TERM_ENV`） |
| `loop/src/dele/evaluator/run.py` | 前のスナップショットの順序と例外、G8 の例外（`covered`）、開始時の指標、`fav_exe_bytes`、`test_binary_bytes`、result.json を一時ファイルから置き換える |
| `loop/src/dele/evaluator/model.py` | 判定の規則（`skipped`） |
| `loop/src/dele/evaluator/parsing.py` | 見出しの正規表現 |
| `loop/src/dele/evaluator/workspace.py` | `compare` で、評価の後の状態を見る |
| `loop/src/dele/evaluator/baseline.py` | `G1` を既知の失敗にできなくする |
| `loop/src/dele/cli.py` | 決めること 2 |
| `loop/pyproject.toml`、`loop/uv.lock` | バージョン 0.2.1 |
| `loop/tests/`（`support.py`、`fakes/fake_tool.py`、`test_evaluate.py`、`test_workspace.py`、`test_parsing.py`、`test_baseline.py`、`test_model.py`、`test_run.py`、`test_cli.py`） | §テスト |
| `loop/README.md`、`loop/CHANGELOG.md` | 終了コード 3 の範囲、G5・G6 で fav が無いとき、0.2.1 の変更 |
| `docs/dele/versions/v0.2.1/` | spec、plan、tasks |
| `docs/dele/measurements/2026-12-10-evaluator-baseline.md`、`docs/dele/measurements/data/`、`docs/dele/measurements/scripts/parens_target_check.py` | 評価し直しの記録、結果の JSON、括弧の確認（端末の設定は評価器と同じ値に固定する） |
| `docs/dele/roadmap/roadmap-dele-v0.1-v1.0.md`、`docs/dele/README.md` | v0.2.1、v0.3.0 の扱いのユーザーの判断、完了時の状態 |
| `docs/dele/adr/003-evaluator-trust-boundary.md` | 未決定事項（`bootstrap_*` の `#[ignore]`）にユーザーの判断を注記、§4 の G8 の行に既知の範囲（v0.2.1） |
| `docs/dele/versions/v0.2.0/spec.md`、`docs/dele/versions/v0.2.0/tasks.md` | v0.2.1 に移したこと、ユーザーの判断の注記 |
