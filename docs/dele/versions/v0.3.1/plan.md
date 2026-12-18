# DELE v0.3.1 Plan — 事前検査の「人の判断ゲートへ」を、自動の通過と却下に分ける

Date: 2026-12-17

spec の決めること 1〜7 を、事前検査（`loop/src/dele/precheck/`）と、評価器の G3 の確かめ 7 の理由の文で実装する。

## 実装順序

### Step 1: `model.py`（決めること 1・6）

- `Decision` を `REJECT`・`NOTE` に、`Verdict` を `PASS`・`REJECT` にする。`SCHEMA` を `dele.precheck/2` にする
- `RULES` を P1〜P7、T1、T2、R1〜R8（却下）、N1〜N5（印）にする（H1〜H8 を消す）
- `verdict_of`: 却下が 1 件でもあれば `REJECT`、無ければ `PASS`。`sort_findings`: 却下 → 印の順
- モジュールの docstring を新しい判定の規則にする

### Step 2: `cargo.py`（決めること 2・3・4・5）

- 依存（決めること 3）:
  - `_dependency` で `path` を読むとき、外（決めること 4 の判定）なら取得元のキーを `path-outside` にする（中なら `path`）
  - `read_lock(data: bytes) -> Lock`: `Lock.names` は `[[package]]` のうち `source` が crates.io のものの `name`、`Lock.packages` は読んだ `package` の数、
    `Lock.header_lines` は前後の空白を除いて `[[package]]` だけの行の数（評価器の `count_packages` と同じ数え方）。読めなければ `ManifestError`
    （上の階層のキーが `version`・`package`・`metadata`・`patch` のほかにあるときも）
  - `_load_toml`: tomllib の `ValueError`・`RecursionError` も `ManifestError` にし、読んだ後に再帰しない書き方で入れ子の深さ（64 段に達したら読めない。63 段まで）と整数の範囲（64 ビット）を確かめる
  - `compare_manifests(base, candidate, lock_names)`:
    - パッケージ名ごとに、候補の側に取得元の組が空（レジストリの既定）の依存があり、基準の側に無ければ、`lock_names` にあれば N3、無ければ R2
    - 候補の側の取得元の組のうち基準に無いものを、**足した依存でも**すべて見る。ただし**空の組は除く**（レジストリの既定は上の判定だけ）。
      `git`・`branch`・`tag`・`rev`・`registry`・`registry-index`・`path-outside` のどれかがあれば R3、無ければ（中の `path`、`workspace`）N3
    - 互換の区分の変更は N3、`optional` の変更は N2。どちらも基準の側にもあるパッケージ名だけに当てる（足した依存は上の 2 つで必ず記録される）。
      互換の区分は基準の側に版の指定があるときだけ（`path` だけの依存に版を足しても記録しない）
- ターゲットの表と profile（決めること 4）:
  - `parse_manifest` で、ターゲットの表から `test`・`harness`・`required-features`・`edition` を除いたものを `per_path` の表の名前のキーに入れ、
    除いた (表の名前, ターゲット, キー, 値の JSON) の集合を `targets.sensitive` に入れる（空なら入れない）。ターゲットの表の要素が表でなければ `ManifestError`
  - `package.rust-version`・`workspace.package.rust-version`・`package.edition`・`workspace.package.edition`（R7）を `per_path` に入れる
  - `[profile]` をたどり、`debug-assertions`・`overflow-checks` の (場所, キー, 値の JSON) の集合を `profile.checks` に入れる（空なら入れない）
  - 外を指すパス: 依存の `path`、ターゲットの `path`、`package.build`（文字列）、`package.workspace`、`workspace.members`・`exclude`・`default-members` の各要素のうち外のものを
    (場所, 値) の集合として `paths.outside` に入れる（依存の `path` は取得元の比べ方で R3 にするので、ここではターゲットと package と workspace の分）。
    外の判定は `Cargo.toml` のディレクトリと結合して正規化した、リポジトリのルートからの相対パスで行う（書かれた値が `/`・`\` で始まるか `:` を含むものも外）
  - `compare_manifests` の項目ごとの規則: `features` → N2、`package.build` → N4、`patch`・`replace` → R3、`lints`・`workspace.lints`・`package.auto*`・
    `workspace.default-members`・`package.rust-version`・`workspace.package.rust-version`・`package.edition`・`workspace.package.edition`・`targets.sensitive`・`profile.checks` → R7、
    `[workspace]` の表の有無（`workspace.table`）と `package.workspace` → R7、`.rs` で終わらないターゲットの `path`（`paths.non_rust`。足したものだけ）→ R7、
    `paths.outside` → 候補にだけある要素があれば R3（基準にだけある要素は何も記録しない）、
    それ以外（ターゲットの表、`workspace.members`・`exclude`）→ N5。値は集合のほかは `_canonical`（TOML の形）で比べる（`nan`、`true` と `1`。コードレビュー 2 回目の LOW-5）
  - 追加・削除された `Cargo.toml`（基準と候補の片方にだけある）→ R7。そのうえで空と比べる（候補の側を読めなければ R6 だけ）
- 読めない `Cargo.toml`: 候補の側は R6、基準の側は `PrecheckError`（決めること 5）
- 設定ファイル（決めること 2）: `compare_cargo_config(path, base: tuple[str, bytes] | None, candidate: tuple[str, bytes] | None, cpu_count: int) -> Finding | None`
  （ディレクトリの効く方の (パス, 中身) を受け取る。効くファイルの名前が基準と候補で違えば R1 の文に書く）。TOML として読み、`build.jobs`（と空になった `[build]`）を除いて比べる。
  残りが違えば R1、`build.jobs` だけ違えば値の範囲（上限は `cpu_count` と基準の `build.jobs` の大きい方）で N1 か R1、どちらも同じなら `None`。
  内容の文には、N1 では上限を、値の範囲の外の R1 では上限と論理 CPU の数を書く。候補の側を読めなければ R6、基準の側は `PrecheckError`

### Step 3: `rules.py` と `rust.py`

- `rules.py`: `build.rs` と `package.build` が指すファイル → N4、`.gitattributes`・`.gitmodules` → R5、`clippy.toml`・`.clippy.toml`・`fav.toml`・`.favfmt` → R8。
  設定ファイルのパスの規則（H1）は消し、`cargo_config_dir(path) -> str | None`（`.cargo/config.toml`・`.cargo/config` なら、その `.cargo/` のパスを casefold したもの）を足す
- `rust.py`: `compare_tests` の H5 を R4 にし、内容に「メモリの上限を付ける v0.7.0 まで却下」を足す。文字列のリテラルの正規表現を所有の量指定子（`*+`）にする（後戻りに備えた状態を 1 文字ごとに積まない。コードレビュー 2 回目の LOW-1）

### Step 4: `run.py`、`cli.py`、`gates.py`（決めること 2・3・5・6・7）

- `PrecheckContext` に `cpu_count: int` を足し、`default_precheck_context` で `os.process_cpu_count() or os.cpu_count() or 1` を入れる。
  結果（`PrecheckResult`）と JSON にも `cpu_count` を入れる
- `run_precheck`:
  - 基準の木の `Cargo.lock` をすべて `read_lock` で読み、`names` の和を作る（読めなければ `PrecheckError`）
  - 追加・変更された候補の `Cargo.lock` を同じ読み方で読み、読めなければ R6、`header_lines` と `packages` が違えば R6（cargo の書く形でない）。
    基準のどの `Cargo.lock` にも無い crates.io のパッケージ名があれば、その `Cargo.lock` に N3（版は比べない）。削除された `Cargo.lock` は N3
  - 変更されたパスのうち `cargo_config_dir` に当たるものをディレクトリごとにまとめ、基準と候補のそれぞれで効く方（`config` があればそれ、無ければ `config.toml`）の中身を読んで
    （効く方は、変更されたパスだけでなく基準の木全体と作業ツリー全体から、大文字と小文字を区別せずに探す。効かない方だけの変更を見分けるため）
    `compare_cargo_config` で比べる。見つけたものは、そのディレクトリの変更されたファイルのうちパスの順で最初のものに付ける
  - 大きすぎる `.rs` と合計の超過を R6 に
  - 読む候補の側の `Cargo.toml` と追加・変更された `Cargo.lock` の合計が `MAX_TOML_TOTAL_BYTES`（64 MiB）を超えれば、超えたところのファイルに R6 を付け、
    `Cargo.lock` と `Cargo.toml` は読まない（コードレビュー 2 回目の LOW-3。1 つで 32 MiB を超えるものは数えない）
- `_EXIT_CODES` から 4 を消し、`_VERDICT_TEXT`・`_DECISION_TEXT` を「通過」「却下」「印」にする。印があって通過したときは、判定の行を「事前検査: pass（通過、印 N 件）」にする
- `cli.py`: docstring の終了コードから 4 を消し、`precheck` の説明（「人の判断ゲートへ（4）」）と `--json` の説明（`dele.precheck/2`）を直す
- `gates.py`: G3 の確かめ 7 の理由の文を決めること 7 の形にする

### Step 5: テスト（spec §テスト）

- `test_precheck.py`、`test_precheck_cargo.py`、`test_precheck_rust.py`、`test_precheck_tree.py`、`test_evaluate.py`、`test_cli.py` の期待を新しい規則に合わせ、spec のテストを足す
- 事前検査の全体のテストの文脈には、決めた CPU の数（基準の `jobs = 8` より大きい値）を渡す
- `test_precheck.py` の `PRECHECK_REPO` に、crates.io の `source` のパッケージを持つ `Cargo.lock` を足す（`tests/support.py` の `Cargo.lock` は評価器の指標 `crates` のテストが件数を見ているので変えない）

### Step 6: バージョンと `loop/` の文書

- `loop/pyproject.toml` を 0.3.1、`uv lock`、`loop/README.md`（評価器の節の G3 の文、事前検査の節の判定・終了コード・spec へのリンク）、
  `loop/CHANGELOG.md`（`[0.3.1]` を足し、`[0.3.0]` の Notes に決着を書き添える）

### Step 7: 型チェックとテスト

- `cd loop && uv run --locked basedpyright`、`uv run --locked pytest -q`、`uv run --locked python -X warn_default_encoding -m pytest -q`、`uv sync --locked`、`uv run dele --version`
- 古い説明の文が残っていないことを確かめる: `rg -n "H[1-8]\b|human|人の判断|precheck/1" loop/src loop/README.md` が、当たってよいもの（v0.3.0 の spec の決めることを指す文、`baseline.toml` の取り直しの記録）だけ

### Step 8: 実物の対照（spec の完了条件）

- `precheck_real_controls.py` の 13 件の期待を新しい規則に合わせ、14〜28 の 15 件を足す（24 は複数のファイルを足して消すので、1 つの対照で複数のファイルを変え・消せるようにする）。
  使う論理 CPU の数を出力し、64 以上なら何も変えずに止める。対照 23 は、今ある `[profile.dev]` の表の中に足す（末尾に表を足すと表が重なって R6 になる）
- `9f319ac` の linked worktree を作り、変更なし、実物の対照 28 件、C1〜C3 の変更での事前検査を実行する。worktree の中のファイルは git ではなくバイト列で戻す
  （全体の設定が `core.autocrlf=true` なので、`git checkout` で戻すと CRLF になる）
- 出力を `docs/dele/measurements/data/2026-12-17-precheck-real-controls-v031.txt` に置く（ユーザー名を含む絶対パスを伏せる）

### Step 9: 文書（完了時。spec §文書の更新）

- ADR-003（§3 の書き出し・表・列の説明・既知の限界、§4 の G3 の行、§7、未決定事項（規定回数の行を含む）、改訂の行）
- ロードマップ（版の表の v0.3.1 を「完了」、v0.3.1 の節、2026-12-17 のユーザーの判断、v0.4.0・v0.6.0・v0.7.0 の持ち越し、v0.7.0 の停止条件の読み替え、
  未決定事項（v0.3.0 の規則の拡張の承認、`Cargo.lock` の変更、G2 を弱める手段、favnir のロードマップを直すこと の 4 行。行番号でなく中身で探す）、冒頭の改訂の行）。
  版の表の v0.3.1 の行（計画中）と改訂の行は着手の時（T0）に足しておく
- DELE の README（現在地、次の作業、ユーザーの判断）
- v0.3.0 の tasks.md（Status、T12 の承認の項目、記録の表）
- 計測記録 `2026-12-16-precheck.md` の §9

### 最終確認と tasks.md の更新

- 差分の確かめ（`git diff --name-only 67968c5`、`git status --short --untracked-files=all`）
- tasks.md を COMPLETE にし、T0〜T9 の全チェックボックスを `[x]` にする。記録の表を埋める
- code-reviewer のレビュー、指摘の対応、コミット、片づけ、完了報告
