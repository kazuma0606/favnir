# DELE v0.3.0 Plan — 事前検査

spec: [spec.md](spec.md)

---

## 実装順序

事前検査（A）を、依存の無い部品（Rust の読み取り、`Cargo.toml` の読み取り、規則の照合）から積み、変更の求め方、全体、CLI の順に作る。
その後で評価器の追加（B）を、本物の一覧の形の確かめ、基準、読み取り、ゲートの順に作る。B の完了確認の評価は本物の cargo で時間がかかるので最後にまとめる。
各 Step で、作るのと同じ変更でテストを足し、その Step のテストを通してから次に進む。

### Step 1: `precheck/rust.py`（決めること 3）

- 字句: 正規表現を 1 つにまとめた走査で、空白、行コメント、ブロックコメントの始まり（入れ子は手で数える）、raw 文字列の始まり（`r`・`br`・`cr` と `#` の数。
  終わりの `"` と同じ数の `#` は `str.find` で探す）、文字列（`b`・`c` の接頭辞、`\` の後の任意の 1 文字）、文字のリテラル（`b'…'`、`'\…'`、`'x'`）、lifetime、
  識別子（raw 識別子を含む）、数、`::`、1 文字の記号を読む。閉じていないコメントと文字列は、ファイルの終わりまでを 1 つとする
  （2026-12-16 の試作: favnir の全 `.rs` で 0.74 秒、`driver.rs` で 0.24 秒）
- 属性の並び: `#` `[` から対応する `]` まで（`[` と `]` の深さを数える）を 1 つの属性とする。`#` `!` `[` は内側の属性として飛ばす
- 属性の並びの後、可視性（`pub` とその後の `(…)`）と修飾子を飛ばし、`fn` と識別子が続けば関数とする
- `RustTest(name, affects_result, surely_ignored)` を返す `rust_tests(text) -> list[RustTest]`（`affects_result` は T2 の合否を変える属性、`surely_ignored` は素の `#[ignore]`）
- 比べる関数 `compare_tests(base, candidate) -> list[Finding]`（どちらも `(path, RustTest)` の並び。T1、T2、H5）
- 結果の型と規則の ID の表を、先に `precheck/model.py` に作る（`Finding` を Step 1 から使うため。Step 3 で使う型もここに置く）
- テスト: `test_precheck_rust.py`

### Step 2: `precheck/cargo.py`（決めること 4）

- `parse_manifest(path, text) -> Manifest`（`tomllib`。依存の表を `Dependency(package, version, source, optional)` にまとめる。`path` の取得元はリポジトリのルートからの相対に直す。
  形の誤りは `ManifestError`）
- `compat_key(version: str | None) -> tuple[...]`
- `compare_manifests(base: Mapping[path, bytes], candidate: Mapping[path, bytes]) -> (findings, build_scripts)`:
  リポジトリ全体の依存の比べ方（H3、H2 の `optional`）、同じパスどうしの比べ方（`[features]`、`package.build`、`[patch]`・`[replace]`、ターゲットの表・`auto*`・`[lints]`・
  `[workspace]` の `members`・`default-members`・`exclude`・`package.workspace`）、ビルドスクリプトのパスの集合（基準と候補の和）。
  依存の `path` は文字列だけで直す（`posixpath.normpath`。ファイルシステムで解決しない）
- 読めないものは H7 の `Finding`（その `Cargo.toml` のほかの比べ方は飛ばす）
- テスト: `test_precheck_cargo.py`

### Step 3: `precheck/rules.py` と結果の型（決めること 2、5）

- 結果の型は `precheck/model.py`（Step 1 で先に作った）: `Decision`（`reject`・`human`）、`Verdict`（`pass`・`human`・`reject`）、`Finding(rule, path, detail)`（扱いは規則の ID から）、
  `ChangeKind`（`added`・`modified`・`deleted`）、規則の ID と扱いの表
- パスの規則（P1〜P6、H1、H4 の `build.rs`、H6）: 前置き（`loop/` など。`/` までを含めて比べる）、ルートの名前（`INVARIANTS.md`、`.mcp.json`、`docs/loop_engineering_design.md`）、
  すべての階層の名前（`rust-toolchain.toml` など）、すべての階層のディレクトリの名前（`.claude`、`.vscode`）、`.cargo` の下の名前。すべて `casefold` で比べる
- `verdict_of(findings)`（`model.py`）
- テスト: `test_precheck.py` の一部（パスの照合と境界）

### Step 4: `precheck/tree.py`（決めること 1）

- `base_tree(git, base) -> dict[path, BaseEntry(mode, oid, size)]`（`ls-tree -r -l -z --full-tree`。120000・160000、大文字と小文字だけ違うパス（ディレクトリを含む）、
  予約された名前は `PrecheckError`）
- `walk_worktree(root) -> (files: dict[path, size], irregular: list[path])`（`os.scandir`、リンクを辿らない。Windows では `st_file_attributes` の再解析ポイントも通常でないものにする。
  ルートの `.git` を除き、ほかの `.git`（`casefold`）は通常でないものとして記録する。名前が `ntpath.isreserved` に当たるもの（ディレクトリも。中に入らない）も
  通常でないものとして記録する。OS によらず判定し、`stat` より前に判定する（装置を開かないため））
- `changes(base, files) -> list[Change]`（大きさが同じときだけ、`blob <大きさ>\0` と中身から blob の ID を計算する）
- `base_blob(git, oid) -> bytes`（`cat-file blob`）
- テスト: `test_precheck_tree.py`

### Step 5: `precheck/run.py` と CLI（決めること 5）

- `evaluator/run.py` の候補の検証・カレントディレクトリとツールの確かめを、事前検査からも使える関数に切り出す（振る舞いは変えない）
- `PrecheckContext`（評価器、git、環境変数、プラットフォーム、カレントディレクトリ、ホーム。基準は持たない）、`PrecheckOptions(candidate, base)`、
  `prepare_precheck`、`run_precheck(request, context) -> PrecheckResult`、`format_precheck_summary`、`exit_code_of`
- 読む中身: 変更された `.rs` の両側（候補の側は 1 ファイル 32 MiB・合計 256 MiB まで。超えたら H7）、すべての `Cargo.toml` の両側（基準の側は `cat-file`）
- `cli.py`: `precheck` の解析器、`_precheck`（`_eval` の (A)・(B) と同じ形。`ConfigError` → 2、`PrecheckError`・`GitError`・`OSError`・想定外の例外 → 3、`KeyboardInterrupt` → 130）
- テスト: `test_precheck.py`（規則の表の各行と境界、終了コード、`--json`、誤り、`baseline.toml` を読まないこと）

### Step 6: 一覧の形の確かめ、`baseline.py`、`baseline.toml`、`parsing.py`（決めること 6〜9）

- 始めに: 作業用の場所に基準コミットの worktree を作り、評価器と同じ target の場所で `cargo test --locked --no-run`、`-- --list`、`-- --list --ignored` を実行して出力を保存する。
  5 つのテストのバイナリ（`Doc-tests` を含む）すべてで、見出しと最後の行が 1 対 1 に出ることを確かめる。違えば spec の決めること 6 を直して spec-reviewer にかけ直す。
  出力（パスを伏せたもの）は `docs/dele/measurements/data/` に置く
- `baseline.py`: `[baseline]` の `ignored_test_names`（空のファイルを許す）と `fav_test_names`（JSON。表で、値は配列（空でもよい）、要素は空でない文字列）。
  `known_failures` を表にし、`reason` と `review_at`（`X.Y.Z`）を必須に。`__version__` が `review_at` 以上なら `ConfigError`。古い形は `ConfigError`
- `parsing.py`: 一覧の最後の行（`N tests?, M benchmarks?`）の数と合計、名前の行の数（重複を数える `Counter`）、`fav_test_names(text, path) -> list[str]`、要約の行の数
- 作業用の空の一覧を作る（`docs/dele/measurements/data/_placeholder-ignored-test-names.txt` は空のファイル、`_placeholder-fav-test-names.json` は 5 つのファイルに空の配列。
  コミットしない）
- `baseline.toml`: 既知の失敗の表と、2 つのキー（この時点では作業用の空の一覧を指す。Step 10 で本物にする）
- テスト: `test_baseline.py`、`test_parsing.py`。`support.py` の `baseline_toml` を新しい形に。
  同梱の `baseline.toml` を読むテスト（`test_packaged_baseline_is_read_from_the_evaluator_checkout`）に、新しいキーの期待値（作業用の空の一覧の 0 件）を足す

### Step 7: `gates.py`、`run.py`、偽のツール（決めること 6、7、8、9）

- G3: 順序を変え、実行する前の確かめ（spec の表の 2〜7）。実行の対象の `bootstrap_*` は、`--list` の回数が `--list --ignored` の回数より多い名前。details と `<out>` のファイル
  （2 つの一覧の手順を実行したら、実行の前に止めても `test-names.txt` と `ignored-test-names.txt` を書く）
- G6: 各テストの手順の行を読み、読み取りの確かめ（要約の行がちょうど 1 行、行の数が `passed + failed`）と基準の欠け。手順が失敗しても `fav-test-names.json` を書く
- `known_failure`: details に `review_at`
- `run.py` の `_evaluator_info`: `watched` に 2 つの一覧、件数の項目
- 偽のツール: `cargo test --locked -- --list --ignored` のキー `test_list_ignored`。`--list` の出力に見出しと最後の行。`all_pass` の `.fav` のテストの出力に `PASS` の行
- テスト: `test_evaluate.py`

### Step 8: バージョンと `loop/` の文書

- `pyproject.toml` と `__init__.py` を 0.3.0、`uv lock`。`test_cli.py` の版の期待値
- `loop/README.md`: `dele precheck` の使い方と終了コード、`baseline.toml` の新しいキーと見直しの時期
- `loop/CHANGELOG.md`: `[0.3.0]`

### Step 9: 計測のスクリプト

- `precheck_real_controls.py <worktree> <base>`: spec の 13 件の変更を 1 つずつ加え、`dele precheck` と同じ関数で判定し、元のバイト列に戻して（足したファイルは消して）変更 0 件を確かめる。
  結果の表を標準出力に書き、すべて期待どおりなら終了コード 0、違えば 1
- `rust_tests_crosscheck.py <worktree> <eval の out>`: spec の決めること 9 の 3 つの照合。食い違いが無ければ 0、あれば 1 と一覧
- `memory_watchdog.ps1 -TargetDir <target> -LimitGB 16 -- <コマンド>`: コマンドを起動し、`<target>\fav\debug\deps\fav-*.exe` の private メモリを 0.5 秒ごとに見て、
  上限を超えたらコマンドのプロセスの木を `taskkill /T /F` で止める。終了コード、最大のメモリ、止めたかどうかを書く。止めたら終了コードは 0 でない。
  `powershell -File` で `--` の後の引数がコマンドに渡ることを、書いたらすぐ確かめる（渡らなければ引数の受け取り方を変える）。
  止められることの確かめ（Step 10 の 8）は、C2 と同じ起動の形で、上限 0.05 GB で基準の worktree の `dele eval --gate G3` を見張る。
  `-TargetDir` は `GetFullPath` で直してからプロセスのパスと照合する（`\` と `/` が混ざっても当たるように）

### Step 10: 完了確認（本物のリポジトリ）

1. 型チェックとテスト（通常と `-X warn_default_encoding`）、`uv sync --locked`、`dele --version`（作業用の空の一覧の状態で）
2. Step 6 の worktree で、変更なしの事前検査（所要時間）
3. `precheck_real_controls.py` で実物の対照 13 件
4. 基準の一覧を作る評価（作業用の空の一覧。`--gate G3 --gate G6`）。G3 が `fail` で `newly_ignored` が `ignored_listed` と同じことを確かめ、出力を `data/` に写し、`baseline.toml` を本物に向け、作業用の空の一覧を消す
5. 同梱の基準を読むテストの期待値を本物の件数に直し、型チェックと pytest（通常と `-X warn_default_encoding`）をやり直す（完了条件の型チェックとテストは、この最終の状態の結果で記録する）
6. `rust_tests_crosscheck.py` で照合し、結果を記録する
7. worktree を同じパスで作り直し、新しい基準で全ゲートを評価する。`evaluator.dirty` に出るのが `loop/` と本物の 2 つの一覧だけで、
   作業用の空の一覧が `git status --short --untracked-files=all` に出ないことを確かめる（コミットはコードレビューの後なので、`dirty` は空にならない）
8. メモリの見張りが止められることの確かめ（基準の worktree を、C2 と同じく見張りの下の `uv run … dele eval … --gate G3` で、上限 0.05 GB にして評価する。
   止まり、「止めた」と出て、終了コードが 0 でないこと）
9. 評価器の対照 C1〜C3（各回の前に worktree を同じパスで作り直す。7 と 8 でテストが `fav/tmp/**` を書き換え、8 では書きかけのファイルが残り得るため。
   変更を加え、先に事前検査、次に `--gate` で評価。C2 はメモリの見張りを付ける）
10. `loop/` と `docs/dele/` のほかに差分が無いことを確かめる

### Step 11: 文書（完了時）

- ADR-003: §3 の書き出し（「候補の diff」を作業ツリーと基準の木の比べ方に）と表を spec の決めること 2 で置き換える。
  spec の「人の承認を求める範囲」の 14 項目で広げた行には「人の承認待ち」と印を付ける。§4 の G3（無視されたテストの比較、実行する前の確かめ）と G6（`.fav` のテスト名）、
  既知の失敗の見直しの時期。未決定事項の該当する行を解決済みにする。改訂の行
- 計測記録（新規）: 一覧の形の確かめ、事前検査の所要時間と対照、基準の一覧の作り方と照合、全ゲートの評価、評価器の対照
- ロードマップの v0.3.0 を「完了（規則の拡張は人の承認待ち）」に、DELE の README の現在地と計測記録の表
- tasks.md を COMPLETE に（T0 を含む全チェックボックスを `[x]`、レビューの指摘と対応を記録）

### Step 12: レビューと完了報告

- code-reviewer（DELE の場所、`uv run python` を使うこと、favnir 用の確かめは対象外であることを伝える）
- 指摘を直したら、影響する完了確認をやり直し、tasks.md に記録する
- 完了報告で「人の承認を求める範囲」の承認を求め、favnir のロードマップ（v110.5.0、v110.7.0、v110.9.0）への影響を伝える

---

## 注意

- 事前検査は候補のコードを実行しない。テストでも、偽のツールではなく本物の git と一時的なリポジトリで確かめる
- `tomllib` は標準ライブラリ。実行時の依存は 0 件のまま
- 規則の照合とパスの扱いで、ローカルの絶対パスを結果に入れない（相対パスだけ）
- 評価器の対照 C2 で、もし G3 がテストを実行し始めたら（実行する前の確かめの誤り）、見張りが止める。止まったら評価器を直すまで先に進まない。
  見張りが止められることは、C2 の前に上限 0.05 GB で確かめておく（Step 10 の 8）
- Step 6 の始めの cargo の実行と評価の間に、同じマシンでほかの `cargo test` を走らせない
