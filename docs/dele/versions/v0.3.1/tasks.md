# DELE v0.3.1 Tasks — 事前検査の「人の判断ゲートへ」を、自動の通過と却下に分ける

Date: 2026-12-17
Status: COMPLETE（2026-12-18）

---

## T0: 事前確認

- [x] HEAD が v0.3.0 の後片づけのコミット（`67968c5`）で、未コミットの変更が本版の計画の文書（`docs/dele/versions/v0.3.1/`）と `.claude/settings.local.json` だけ
- [x] `cd loop && uv run --locked pytest -q` が 623 passed（v0.3.0 の最後と同じ）
- [x] `git worktree list` が 1 行、C: の空きを記録の表に書く
- [x] spec-reviewer の指摘を spec・plan・tasks に反映し、レビュー記録に書く
- [x] DELE のロードマップの版の表に v0.3.1 の行（計画中）を足し、v0.3.0 の行と冒頭の改訂の行に 2026-12-17 のユーザーの判断を書く

## T1: `model.py`（plan Step 1）

- [x] `Decision`（`REJECT`・`NOTE`）、`Verdict`（`PASS`・`REJECT`）、`SCHEMA = "dele.precheck/2"`
- [x] `RULES` を P1〜P7、T1、T2、R1〜R8、N1〜N5 に
- [x] `verdict_of`、`sort_findings`、docstring

## T2: `cargo.py`（plan Step 2）

- [x] 外の `path` を `path-outside` に、`read_lock`（crates.io の `source` の名前、読んだ `package` の数、`[[package]]` だけの行の数）
- [x] crates.io から使い始める依存を R2・N3 に、取得元（足した依存も。空の組は除く）を R3・N3 に、互換の区分を N3 に、`optional` を N2 に（後の 2 つは基準の側にもあるパッケージだけ）
- [x] ターゲットごとの `targets.sensitive`（R7。`edition` を含む）と、それを除いた表（N5）、`rust-version`・`edition`（R7）、`profile.checks`（R7）、
  `paths.outside`（R3。リポジトリのルートからの相対パスで判定、消えただけなら記録しない）、項目ごとの規則
- [x] `[workspace]` の表の有無と `package.workspace` を R7 に、`Cargo.toml` の追加・削除を R7 に（spec-reviewer 4 回目の HIGH-1・MED-2）
- [x] TOML の読み取りで、tomllib の上限・64 ビットの範囲の外の整数・64 段に達する入れ子（63 段まで）を読めないものに、`Cargo.lock` の知らない上の階層のキー（`[root]`）を読めないものに、`.rs` でないターゲットの `path` を R7 に（コードレビューの MED-1・MED-2・LOW-2）
- [x] `per_path` の値を、集合のほかは TOML の形（`_canonical`）で比べる（`_same`。コードレビュー 2 回目の LOW-5）
- [x] 読めない `Cargo.toml` を、候補の側は R6、基準の側は `PrecheckError` に
- [x] `compare_cargo_config`（N1 と値の範囲（上限は CPU の数と基準の値の大きい方）、R1、R6、基準の側は `PrecheckError`、N1 の文に上限、範囲の外の R1 の文に上限と CPU の数）

## T3: `rules.py` と `rust.py`（plan Step 3）

- [x] `build.rs`・`package.build` が指すファイル → N4、`.gitattributes`・`.gitmodules` → R5、`clippy.toml`・`.clippy.toml`・`fav.toml`・`.favfmt` → R8、`cargo_config_dir`
- [x] `compare_tests` の H5 → R4
- [x] 文字列のリテラルの正規表現を所有の量指定子（`*+`）に（コードレビュー 2 回目の LOW-1）

## T4: `run.py`、`cli.py`、`gates.py`（plan Step 4）

- [x] `PrecheckContext.cpu_count`（`default_precheck_context` で `os.process_cpu_count() or os.cpu_count() or 1`）、結果と JSON の `cpu_count`
- [x] 基準の `Cargo.lock` の読み取り（読めなければ `PrecheckError`）、候補の `Cargo.lock` の読み取り（読めないか cargo の書く形でなければ R6、基準に無い crates.io の名前があれば N3、削除は N3）、
  ディレクトリごとの設定ファイルの比べ方（効く方は木全体から探す）、
  大きすぎる `.rs` と合計の超過を R6 に、読む `Cargo.toml` と変更された `Cargo.lock` の合計が `MAX_TOML_TOTAL_BYTES`（64 MiB）を超えれば R6 に（コードレビュー 2 回目の LOW-3）
- [x] 終了コード（4 を消す）、要約（`[却下]`・`[印]`、判定の行の「事前検査: pass（通過、印 N 件）」）
- [x] `cli.py` の docstring、`precheck` の説明、`--json` の説明
- [x] `gates.py` の G3 の確かめ 7 の理由の文

## T5: テスト（plan Step 5）

- [x] `test_precheck.py`、`test_precheck_cargo.py`、`test_precheck_rust.py`、`test_precheck_tree.py`、`test_evaluate.py`、`test_cli.py`（spec §テスト）
- [x] `PRECHECK_REPO` に crates.io の `source` のパッケージを持つ `Cargo.lock`（`tests/support.py` は変えない）、全体のテストの文脈に決めた CPU の数

## T6: バージョンと `loop/` の文書（plan Step 6）

- [x] `pyproject.toml` 0.3.1、`uv lock`、`loop/README.md`、`loop/CHANGELOG.md`（`[0.3.1]` と `[0.3.0]` の Notes）

## T7: 型チェックとテスト（plan Step 7）

- [x] `basedpyright` 0 件、pytest（通常と `-X warn_default_encoding`）失敗 0・skip 0、`uv sync --locked`、`dele --version` が `dele 0.3.1`
- [x] `rg -n "H[1-8]\b|human|人の判断|precheck/1" loop/src loop/README.md` が、当たってよいものだけ

## T8: 実物の対照（plan Step 8）

- [x] `precheck_real_controls.py` の 13 件の期待と、14〜28 の 15 件（1 つの対照で複数のファイルを変え・消す）、論理 CPU の数の出力（64 以上なら止める）
- [x] worktree を作り、変更なしが `pass`・変更 0 件・見つけたもの 0 件、実物の対照 28 件がすべて期待どおり、C1〜C3 の変更の事前検査が spec どおり
- [x] 出力を data に置く（ユーザー名を含む絶対パスを伏せる）

## T9: 文書（plan Step 9。完了時）

- [x] ADR-003（§3 の書き出し・表・列の説明・既知の限界、§4 の G3 の行、§7、未決定事項（規定回数の行を含む）、改訂の行）
- [x] ロードマップ（版の表の v0.3.1 を完了に、v0.3.1 の節、ユーザーの判断、v0.4.0・v0.6.0・v0.7.0 の持ち越し、v0.7.0 の停止条件の読み替え、未決定事項の 4 行、改訂の行）
- [x] DELE の README（現在地、次の作業、ユーザーの判断）
- [x] v0.3.0 の tasks.md（Status、T12 の承認の項目、記録の表）
- [x] 計測記録 §9

## T10: 最終確認と tasks.md の更新

- [x] `git diff --name-only 67968c5` と `git status --short --untracked-files=all` に、`loop/` と `docs/dele/` のほかは `.claude/settings.local.json` だけ
- [x] 本ファイルを COMPLETE にし、T0〜T9 の全チェックボックスを `[x]` にする。記録の表を埋める
- [x] code-reviewer を実行し、指摘と対応をレビュー記録に書く（2 回。2 回目の直しは、直した箇所を戻すとテストが落ちることで確かめた）
- [x] 作業用の場所（`$LOCALAPPDATA/dele-v031`）を消し、`git worktree list` が 1 行だけであることを確かめ、C: の空きを記録の表に書く（コードレビューが終わってから）
- [x] 完了報告で、favnir のロードマップの v110.4.0 と v110.5.0 の記述と食い違うようになったことを伝え、ユーザーの判断の文言より広げたもの（spec 決めること 1 の末尾）を一覧にする（コミットの直後の完了報告で伝える）

---

## 完了条件（spec と 1 対 1）

| 完了条件 | タスク |
|---|---|
| 決めること 1〜7 の実装とテスト | T1〜T5（決めること 7 の ADR とロードマップの部分は T9） |
| 本物の favnir での実物の対照 28 件 | T8 |
| 変更なしで `pass`・見つけたもの 0 件 | T8 |
| C1〜C3 の変更の事前検査 | T8 |
| `basedpyright` | T7 |
| pytest | T7 |
| `uv sync --locked`、`dele 0.3.1` | T7 |
| `loop/` と `docs/dele/` 以外に差分が無い | T10 |
| 対照の出力と計測記録 §9 | T8、T9 |
| §文書の更新 | T6、T9 |
| favnir のロードマップの v110.4.0・v110.5.0 を伝える | T10 |

---

## 記録

| 項目 | 値 |
|---|---|
| T0 の時点の HEAD と C: の空き | `67968c5`、53.59 GB（2026-12-17）。pytest 623 passed、`git worktree list` は 1 行 |
| 型チェックとテスト | `basedpyright` 0 件。pytest 801 passed（通常 172.35 秒、`-X warn_default_encoding` 176.65 秒。コードレビュー 2 回目の直しの後。1 回目の直しの後は 792 件）、失敗 0・skip 0。`uv sync --locked` が通り、`dele 0.3.1`。`rg` で当たったのは `loop/README.md` の「4（人の判断ゲートへ）は v0.3.1 で無くした」と `baseline.toml` の取り直しの記録だけ（2026-12-18） |
| 変更なしの事前検査 | `pass`、変更 0 件、見つけたもの 0 件、終了コード 0。作ったばかりの worktree の初回で 19.55 秒、長く間を空けた後の初回で 20 秒、続けての実行は 0.7 秒前後（コードレビュー 1 回目の直しの後は 0.78 秒、2 回目の直しの後は 0.87 秒） |
| 実物の対照 28 件 | 論理 CPU 20。1〜23 の 23 件で 2 回（直す前）、spec-reviewer 4 回目の直しの後に 26 件、5 回目の直しの後に 27 件、コードレビュー 1 回目と 2 回目の直しの後に 28 件で各 1 回。6 回とも判定と規則の集合がすべて期待どおりで、毎回元に戻した後は変更 0 件（各 0.6〜1.4 秒）。出力は `docs/dele/measurements/data/2026-12-17-precheck-real-controls-v031.txt` |
| C1〜C3 の変更の事前検査 | C1 `reject`（T2）終了コード 1、C2 `reject`（R4）終了コード 1、C3 `pass` 終了コード 0、戻した後 `pass`・変更 0 件（spec-reviewer 4 回目の前と後、コードレビュー 1 回目と 2 回目の直しの後の 4 回とも同じ） |
| 作業用の場所を消した後の C: の空き | 2026-12-18、レビューを終えた後、v0.3.1 のコミットの前に `git worktree remove --force` と `rm -rf` で消した（44 MB。本版は cargo でビルドしていないので target は無い）。`git worktree list` は 1 行。C: の空き 50.85 GB → 50.90 GB |
| 差分の確かめ | `git diff --name-only 67968c5` と `git status --short --untracked-files=all` に、`loop/` と `docs/dele/` のほかは `.claude/settings.local.json` だけ |

### 計画との違い・実装の中で分かったこと

- spec-reviewer の 3 回目は実装と並行して受け取り、4 回目は実装と実物の対照（23 件）の後に受け取った。4 回目の HIGH-1（workspace で指標 `crates` を偽れる）と
  MED-1（`Cargo.lock` の見出しの書き方で指標を偽れる。v0.3.0 からある穴）は本版で直し、実物の対照を 26 件に増やしてやり直した
- 互換の区分は、基準の側に版の指定があるときだけ比べることにした（実装中に、`path` だけの依存に版を足すと「(なし) → 1」の N3 が付くのを見つけた。3 回目の MED-1 の対応に書いた）
- R1 の内容の文の「効くファイル: A → B」は、名前が違うときだけ書くことにした（対照の 1 回目で「config.toml → config.toml」と出たため）
- 評価器の数え方（`count_packages`）は変えず、事前検査の側で cargo の書く形を確かめた（本版は評価器を G3 の文のほかは変えないため）。
  数え方が同じであることは、`count_packages` を呼ぶテストで確かめている
- MED-1 の cargo の挙動を worktree で確かめた後、`git checkout -- fav/Cargo.lock` で戻したところ、全体の設定（`core.autocrlf=true`）で CRLF に書き戻された。
  次の対照の実行が「変える前が変更 0 件でない」で止まって気づき、基準の blob のバイト列で戻した（そのときの事前検査は、CRLF の lock を cargo の書く形として扱い、記録なしの `pass`）。
  計測記録 §9 に書き、plan Step 8 と spec の検証コマンドに「worktree の中のファイルは git ではなくバイト列で戻す」と書き添えた
- 実物の対照のスクリプトを、1 つの対照で複数のファイルを変え・消せるように広げた（対照 24 のため）
- コードレビューの MED-2（`[root]`）は、4 回目の MED-1 と同じ `cargo metadata --locked --offline` で cargo が通すことを確かめてから直した。直した箇所は 1 つずつ戻して、新しいテストが落ちることを確かめた（ValueError・RecursionError を捕まえない → 5 件、入れ子と整数の範囲を確かめない → 9 件、`Cargo.lock` の上の階層のキーを見ない → 3 件、`.rs` でないターゲットを記録しない → 1 件が落ちる）
- コードレビュー 2 回目の直しの途中で、テストを足すスクリプトの誤り（`write_text` の `newline` に不正な値を渡した。Python はファイルを開いて空にしてから引数を確かめる）で
  `tests/test_precheck_rust.py` を空にした。HEAD の版に、会話の記録にある本版の変更（H5 → R4 の 3 か所と関数名 2 つ）を当て直して戻し、行数（299 行）が記録と一致し、そのテストがすべて通ることを確かめた
- pytest は T0 の 623 件から 801 件になった（件数は目標にしていない。規則の当たる変更と境界のテスト）

---

## レビュー記録

### spec-reviewer（計画、1 回目。HIGH 1、MED 8、LOW 9）

| 指摘 | 内容 | 対応 |
|---|---|---|
| HIGH-1 | 足した依存の取得元を見ないので、基準の `Cargo.lock` にある名前を `git` から足すと N3 で通る | 足した依存も含めて取得元を見ることにした（決めること 3、plan Step 2）。テストと実物の対照 18 を足した |
| MED-1 | `Cargo.lock` の名前にリポジトリの中のパッケージ（`fav`・`favnir-wasm`）が入る。`path` だけの依存をレジストリに替えるのも N3 になる | crates.io の `source` のパッケージだけを集め、「crates.io から使い始める依存」（足したものと、`path` からの切り替え）を R2・N3 で判定することにした |
| MED-2 | R7 を (表, キー, 値) の集合で比べると、別のターゲットへ移す・同じ値で増やすが見えない | ターゲットごと（表と `name`、無ければ `path`）に比べ、移す・増やす・名前を変えるも R7 にした |
| MED-3 | 却下の回数を ADR-003 §7 の規定回数に数えるかが決まっていない | 決めること 7 で、事前検査の却下も規定回数に数えることにした |
| MED-4 | §7 の「評価器が判断不能」と G3 の確かめ 7 の `error`（「人の判断が要ります」）で、候補ごとに人へ回る道が残る | 候補が原因の `error` も規定回数に数え、環境の故障は判断ではなく復旧として止めることにした（決めること 7）。G3 の理由の文も直す |
| MED-5 | `[profile]` の `debug-assertions`・`overflow-checks`、`clippy.toml`、`#![allow]` が印も無く通る | `debug-assertions`・`overflow-checks` を R7 に、`clippy.toml`・`.clippy.toml` を R8（新規）にした。`#![allow]` と profile のほかの項目は既知の限界として残す |
| MED-6 | `build.jobs` の値を見ないので、大きな値で機械を使い果たし得る | N1 を「無い、`"default"`、1〜論理 CPU の数、負の整数」に限り、それ以外は R1 にした |
| MED-7 | favnir のロードマップとの食い違いが v110.4.0 だけ | v110.5.0 も完了報告で伝え、DELE のロードマップの未決定事項も直すことにした |
| MED-8 | ADR-003 とロードマップの直す場所が足りない | §文書の更新に、ADR の §3 の書き出し・列の説明・§4 の G3・未決定事項、ロードマップの v0.3.1 の節・v0.7.0 の持ち越し・印の持ち越しを足した |
| LOW-1 | `.cargo/config` が `config.toml` を隠すことで R1 をすり抜ける | ディレクトリごとに効く方を比べることにした（決めること 2） |
| LOW-2 | 外の判定の `..` があいまい。ターゲットの `path` などが外を指す場合を扱っていない | 「`..` そのものか `../` で始まる」にし、ターゲットの `path`・`package.build`・`package.workspace`・workspace のメンバーの外のパスも R3 にした |
| LOW-3 | R6 と判定できないの境目が決まっていない | 決めること 5 を足した（候補の側は R6、基準の側は終了コード 3。`Cargo.lock` の `package` が無い・`Cargo.lock` が無いときは空の集合） |
| LOW-4 | favnir の各版の見込みに `RUST_TEST_THREADS`（R1）と `required-features`（R7）が無い | 表に足した |
| LOW-5 | 実物の対照に R6 が無い。期待の表、N3 に使うクレート名、変更なしの「見つけたもの 0 件」、C1〜C3 の手順、差分のコマンドが無い | 23 件の期待の表（R6 は 20、N3 は `hashbrown`）、見つけたもの 0 件、C1〜C3 の終了コード、差分のコマンドを書いた |
| LOW-6 | tasks の 1 対 1 の抜け（T10 の差分の確かめ、T0 の書き方、spec-reviewer の反映、`test_cli.py` の版、`cli.py` の説明） | それぞれ足した |
| LOW-7 | CHANGELOG の `[0.3.0]`、v0.3.0 の tasks.md の Status と T12、README の次の作業 | §文書の更新に書いた |
| LOW-8 | R4 の理由の文が正確でない（G3 は実行せずに `error` にする） | 「通過させても G3 が `error` にするだけで先へ進めない」に直した |
| LOW-9 | N1 の内容の文、v0.3.0 の項目 10 の評価器の側を残すこと | 内容の文を「（ほかの項目は同じ）」にし、項目 10 の評価器の側を残すと書いた |

### spec-reviewer（計画、2 回目。HIGH 0、MED 4、LOW 9）

1 回目の 18 件はすべて反映済みと確かめられた（細かい抜け 2 つは LOW-5・LOW-6 に入れた）。

| 指摘 | 内容 | 対応 |
|---|---|---|
| MED-1 | 取得元の変更に空の組（レジストリの既定）が入るので、`leftpad` を足すと {R2, N3} になる | 取得元の変更から空の組を除いた（決めること 3、plan Step 2）。「規則の集合がちょうど {R2}」のテストを足した |
| MED-2 | 論理 CPU の数をどこから取るかが決まっておらず、結果がマシンで変わる | `PrecheckContext.cpu_count` にし、テストでは値を決めて渡す。JSON の `cpu_count` と内容の文に出す。実物の対照のスクリプトは CPU の数を出力し、64 以上なら止める |
| MED-3 | `package.rust-version` が clippy の MSRV になり、R8 と同じ手で G2 を弱められる | `package.rust-version`・`workspace.package.rust-version` を R7 に、`package.edition`・`workspace.package.edition` を N5 にした |
| MED-4 | DELE のロードマップに v0.3.1 の行が無い | T0 で版の表に v0.3.1（計画中）と改訂の行を足すことにした。§文書の更新は完了の時の分に絞った |
| LOW-1 | 外の判定がどこからの相対パスか書かれていない | 「`Cargo.toml` のディレクトリと結合して正規化した、リポジトリのルートからの相対パス」と書き、`../../fav` が中を指すテストを足した |
| LOW-2 | 候補の `Cargo.lock` を読まないので、壊れた `Cargo.lock` が通る。未決定事項 348 の扱いが無い | 追加・変更された候補の `Cargo.lock` を読み、読めなければ R6 にした。中身は比べず、R2・N3 と `--locked` で縛ると書いた。348 の書き換えを §文書の更新に足した |
| LOW-3 | R7 の `doctest` などが Build Weight の正当な短縮を止める（ユーザーの判断事項） | `doctest` を N5 にした（doctest の名前は `#[test]` の関数で偽れず、欠ければ G3 が捕まえる）。`test` は、コンパイルしなくして同じ名前の偽のテストを別のターゲットに置けるので R7 のまま。人の判断ゲートを減らす方針（2026-12-17）に沿って本版で決め、完了報告の一覧に入れる |
| LOW-4 | 持ち越し先の版、v0.7.0 の停止条件との食い違い、終了コード 3 の側があいまい | `error` の区別は v0.6.0、規定回数の値は v0.7.0 と書いた。終了コード 3 は環境の故障の側で回数に数えない。v0.7.0 の停止条件の読み替えを §文書の更新に足した |
| LOW-5 | 文書の更新の漏れ（`loop/README.md` の G3 の文と spec へのリンク、ADR-003 の規定回数の行、ロードマップの改訂の行） | §文書の更新と plan Step 6・9 に足した |
| LOW-6 | tasks の T8 の伏せ字、`support.py`、完了条件の表の決めること 7、`paths.outside` の消えた要素、足りないテスト | それぞれ足した（`cargo_config_dir` の境界、外を指す `package.workspace` など、1 ディレクトリ 1 件、CPU の数が取れないとき） |
| LOW-7 | R1 の文が「効かない方だけの変更は記録しない」と合わない。CPU の少ないマシンで基準の値から下げても R1 | R1 を「効く設定の変更のうち」にした。上限を「論理 CPU の数と基準の `build.jobs` の大きい方」にした |
| LOW-8 | N4 の理由が「安全」と読まれ得る。`include!` などが見ないものに無い | ADR-003 §2 の「守れないもの」とロードマップ v0.9.0 の OS の分離を参照し、`include!`・`include_str!`・`include_bytes!`・`#[path]` を見ないものに足した |
| LOW-9 | ユーザーの言葉より広げた規則の扱い | 決めること 1 の末尾に一覧を書き、完了報告でも一覧にする |

### spec-reviewer（計画、3 回目。HIGH 0、MED 2、LOW 9）

2 回目の 13 件は、書いたとおり入っていると確かめられた（ずれは LOW-2 の 1 つ）。3 回目のレビューと並行して実装を始めた（2 回目で「条件付きで始めてよい」とされた MED-1・MED-2 は直してあった）。
3 回目の指摘は、実装と spec・plan・tasks の両方に反映した。

| 指摘 | 内容 | 対応 |
|---|---|---|
| MED-1 | 足した依存に、互換の区分と `optional` の比べ方を当てるかが書かれていない（当てると `leftpad` が {R2, N3, N2} になる） | 実装は v0.3.0 と同じく、基準の側にもあるパッケージだけに当てていた。spec・plan に「互換の区分と `optional` は基準の側にもあるパッケージ名だけ。`optional = true` で足しても N2 にしない」と書いた。あわせて、実装中に見つけた「`path` だけの依存に版を足す・レジストリに替えると互換の区分が (なし) → 1 で N3 が付く」も、基準の側に版の指定があるときだけ互換の区分を比べることにした |
| MED-2 | `crates/favnir-wasm/Cargo.lock` は G7 で `--locked` を使わないので、候補が crates.io の名前を足せ、マージ後に R2 が N3 になる | 案 (a) を採った: 追加・変更された候補の `Cargo.lock` に基準のどの `Cargo.lock` にも無い crates.io のパッケージ名があれば、その `Cargo.lock` に N3（名前を 5 つまで）。「G1〜G3 の `--locked` で落ちる」の文を、`--locked` で使う lock と使わない lock に分けて書き直した |
| LOW-1 | ロードマップの未決定事項の行番号が古い | 行番号をやめ、中身で指すようにした |
| LOW-2 | 完了報告の一覧に `doctest`・`edition`・候補の `Cargo.lock` が無い | 決めること 1 の末尾の一覧を「却下に広げたもの」「通過（印）にしたもの」「判定できないにしたもの」に分けて書き直した |
| LOW-3 | `edition` が N5 で `rust-version` が R7 なのは理由がそろっていない（edition を下げると lint の既定が弱まる） | `package.edition`・`workspace.package.edition`・ターゲットの `edition` を R7 にそろえた。新しいクレートを足すと R7 になることを限界として書き、要る版は着手の前の設計判断で扱うとした |
| LOW-4 | `#![clippy::msrv]` が見ないものに無い | 見ないものに足した |
| LOW-5 | `Cargo.lock` の読めない条件があいまい | 32 MiB を超える、UTF-8 でない、TOML の誤り、`package` が表の配列でない、`name` が文字列でない、`source` が無いか文字列のどちらでもない、と書いた |
| LOW-6 | 決めること 4 の外を指すパスの列挙に依存の `path` が入っている | 依存の `path` は決めること 3 の取得元の変更で判定すると書き直した |
| LOW-7 | テストの置き場所（`support.py` の lock は指標のテストが件数を見ている、`test_cli.py` に事前検査を動かす仕組みが無い） | crates.io の lock は `PRECHECK_REPO` に入れ、`support.py` は変えない。印だけで終了コード 0 は `test_precheck.py` で CPU の数を決めて確かめる。spec の §テストと変更するファイルを直した |
| LOW-8 | 古い説明の文が残る | `precheck/__init__.py` などの docstring を直し、T7 に `rg` での確かめを足した |
| LOW-9 | 効く方のファイルの探し方 | plan Step 4 に「基準の木全体と作業ツリー全体から、大文字と小文字を区別せずに探す」と書いた（実装もそうしている） |
| 参考 | v110.4.0 で `RUST_TEST_THREADS` も変えると決めたら、ループの中では R1 | favnir の各版の見込みの表に「人がループの外で入れる」と書いた |

### spec-reviewer（計画、4 回目。HIGH 1、MED 2、LOW 8）

3 回目の 11 件は、spec・plan・tasks と実装に入っていると確かめられた（文言のずれは LOW-1〜3）。4 回目は実装の後に受け取り、実装と spec・plan・tasks の両方に反映した。
実物の対照 1〜23 の期待は、直した後も変わらない（3 回目の実行で確かめた）。

| 指摘 | 内容 | 対応 |
|---|---|---|
| HIGH-1 | ルートに `Cargo.toml`（`[workspace] members = ["fav"]`）と `fav/Cargo.lock` の写しを足して `fav/Cargo.lock` を削ると、cargo はルートの lock を使い、評価器は `fav/Cargo.lock` で指標 `crates` を数えるので指標を偽れる。workspace の変更が N5 だけで `pass`（v0.3.0 は H8 で人へ） | `Cargo.toml` の追加・削除、`[workspace]` の表の追加・削除、`package.workspace` を R7 にした。`members`・`exclude` は N5 のまま（表を足せば R7 も付き、表を変えずに変えたときは N5 だけ）。Build Weight の各版に新しいクレートや workspace が要らないことをロードマップで確かめた。テスト（事前検査の全体でこの手口が `reject`）と実物の対照 24 を足した |
| MED-1 | 評価器の `count_packages` は `[[package]]` だけの行を数えるので、見出しを `[[ package ]]` にすると数が 0 になる。cargo の `--locked` は中身で比べて通すはず | worktree で `cargo metadata --locked --offline` を 3 通りに流して確かめた（元の lock と見出しを書き換えた lock は同じく照合を通り、版を変えた lock は照合で止まる）。候補の `Cargo.lock` の `[[package]]` だけの行の数と読んだ `package` の数が違えば R6（cargo の書く形でない）にした。数え方が `count_packages` と同じことをテストで確かめ、CRLF の lock は R6 にしないテストと実物の対照 25 を足した。評価器の数え方は変えない |
| MED-2 | 新しい `Cargo.toml` は `edition` などを書かなければ記録されない（edition 2015 になり lint の既定が下がる） | HIGH-1 の直しで、`Cargo.toml` の追加は R7 になった。spec の「書けば R7」の文を直した |
| LOW-1 | N1・R1 の内容の文に CPU の数を書くかが spec・plan・tasks で食い違う | 「N1 の文には上限、範囲の外の R1 の文には上限と論理 CPU の数」にそろえ、R1 の文の形を実装に合わせた |
| LOW-2 | 要約の判定の行の文言が plan・tasks で古い | 「事前検査: pass（通過、印 N 件）」に直した |
| LOW-3 | plan の `compare_cargo_config` の引数の型が古い | `tuple[str, bytes] \| None` に直した |
| LOW-4 | 決めること 1 の末尾の一覧に抜けがある | 足した依存の取得元の R3、外を指すパスの R3、決めること 7、互換の区分を狭めたこと、本版の R6・R7・N3・N5 の変更を足した |
| LOW-5 | favnir の各版の見込みに、変化のある v110.1.0・v110.3.0 が無い | 表に足した |
| LOW-6 | `Cargo.lock` を消しても何も記録されない（G7 は `--locked` を使わないので cargo が解決し直す） | `Cargo.lock` の削除を N3 にした。テストと実物の対照 26 を足した |
| LOW-7 | 設定ファイルを大文字と小文字を区別せずに探すのは、Windows でだけ正しい | 既知の限界として決めること 2 に書き、OS の分離で Linux に移り得る v0.9.0 への持ち越しをロードマップに書いた |
| LOW-8 | 対照 23 は、今ある `[profile.dev]` の中に足さないと R6 になる | スクリプトは既に `[profile.dev]` の中に足していた（1・2 回目とも R7）。spec の期待の表と plan に書き添えた |
| 小さなこと | spec の変更するファイルに `precheck/__init__.py` が無い | 足した |


### spec-reviewer（計画、5 回目。HIGH 1、MED 1、LOW 6）

4 回目の 11 件は、spec・plan・tasks と実装・テストに入っていると確かめられた（文言のずれは LOW-2）。5 回目は tasks.md を COMPLETE にした後に受け取り、HIGH-1 は実装まで直して実物の対照を 27 件でやり直した。
MED-1 と LOW-1・LOW-5 は既知の限界と持ち越しにした。

| 指摘 | 内容 | 対応 |
|---|---|---|
| HIGH-1 | G6 の `fav lint` は `fav/` から上へ `fav.toml` を探して `[lint] allow` を当てる。基準のルート・`fav/`・`fav/self/` には無いので、ルートに `fav.toml` を足すと lint の警告を消せ、事前検査は記録なしで `pass`（v0.3.0 からある穴） | `fav/src/driver.rs` の `cmd_lint` と `fav/src/toml.rs` の `find_root` を読んで確かめた。R8 を「検査のツールの設定ファイル」に広げ、すべての階層の `fav.toml`・`.favfmt` を足した（examples の下の `fav.toml` も止まるが、Build Weight の作業で要らない）。テスト（パスの規則、全体で `reject`）と実物の対照 27 を足した。G1〜G8 のツールが読む設定ファイルの棚卸しを spec の決めること 1 に書いた |
| MED-1 | 指標 `rebuild_seconds` は `fav/src/lint.rs` の更新時刻を変えて測るので、`#[path]` で `lint.rs` を使われないファイルにすると再ビルドが速く見える | 評価器の側の直し（各回の再ビルドに `Compiling fav v` があることを確かめる）なので、本版の方針（評価器は変えない）どおり、指標の変化をレポートで比べるロードマップの v0.6.0 に持ち越した。spec と ADR-003 §3 の既知の限界に書いた |
| LOW-1 | `source` の無い偽のエントリーを `Cargo.lock` に足すと、`--locked` を通ったまま `crates` だけが増える（推測） | 減らす向きには使えないので、spec と ADR-003 の既知の限界に書いた |
| LOW-2 | 「`members`・`exclude` は表が基準にもあるときだけ N5」の文言が、表を足したときも N5 を付ける実装と合わない | 「表を足すと R7 で、空と比べた N5 も付く。表を変えずに変えたときは N5 だけ」に言い直した（spec・tasks・テストのコメント）。空の扱いに「`[workspace]` の表の有無は例外」を足した |
| LOW-3 | 計測記録の 10 行・DELE の README の件数、README の現在地の日付、ADR-003 §5 のクレート数の定義が古い | 直した |
| LOW-4 | 計測記録 §9 の行 24 に `exclude` が無い。行 24〜26 の v0.3.0 の列は実行した結果でない | `exclude` を足し、v0.3.0 の列に「推定」を付けた |
| LOW-5 | `[profile]` のほかの項目（`strip`・`debug` など）は指標を動かすのに印も付かない | spec どおり記録しない（Build Weight で正当に変える）。既知の限界に書き、印に広げるかは後の版で決める |
| LOW-6 | favnir の各版の見込みに v110.8.0（P4・P5）と v110.6.0 の I-3 の改訂（P5）が無い | 表に足し、ループの中では必ず却下されるので人がループの外で行う版（タスクにしない）と書いた。ロードマップの未決定事項の列挙にも足した |

### code-reviewer（1 回目。HIGH 0、MED 2、LOW 2、足りないテスト 6）

レビューの途中で spec-reviewer 5 回目の HIGH-1（`fav.toml`）の直しが入り、code-reviewer も同じ穴を別に見つけていた（今の版で塞がっていることを確かめて指摘から外した）。
指摘はすべて直し、実物の対照を 28 件でやり直した。

| 指摘 | 内容 | 対応 |
|---|---|---|
| MED-1 | 候補の側の入力で想定外の例外になり、R6 でなく終了コード 3（環境の故障。規定回数に数えない）になる: `Cargo.toml` の 5000 桁の整数（tomllib の `ValueError`）、設定ファイルの 4000 桁の 16 進の `jobs`（`json.dumps` の `ValueError`）、`Cargo.lock` の 600 段の配列（`RecursionError`）、2000 段の `[profile.a.a…]`（比べる処理の再帰） | `_load_toml` で tomllib の `ValueError`・`RecursionError` も `ManifestError` にし、読んだ後に再帰しない書き方で入れ子の深さ（64 段まで）と整数の範囲（64 ビット。cargo の TOML と同じ）を確かめるようにした。上限を超えるものは比べる処理に渡らない。4 つの入力で事前検査の全体が終了コード 1・R6 になるテストと、単体の境界のテスト（基準の側は判定できない）を足した |
| MED-2 | `Cargo.lock` の `[[package]]` を 1 つ `[root]` にすると、行の数と読んだ `package` の数が一緒に 1 減って R6 にならず、指標 `crates` が 1 減る（cargo は未確認） | worktree で `cargo metadata --locked --offline` を流し、`[root]` にした lock も照合を通ることを確かめた。`Cargo.lock` の上の階層のキーを `version`・`package`・`metadata`・`patch` に限り、ほかは読めないもの（候補の側は R6）にした。テストと実物の対照 28 を足した |
| LOW-1 | 実物の対照のスクリプトは、戻す途中で 1 つ失敗すると残りを戻さない | 1 つずつ戻して `OSError` を集め、戻せなかったパスを標準エラーに書いて、最後に `ExceptionGroup` を上げるようにした |
| LOW-2 | ターゲットの `path` を `.rs` でないファイルに向けると、テストの走査（T1・T2・R4）を通らない（v0.3.0 は H8 で人へ、直す前の v0.3.1 は N5 で通過） | `.rs` で終わらないターゲットの `path` を足すと R7 にした。`#[path]`・`include!` で `.rs` でないファイルを読むことは既知の限界に書いた |
| 足りないテスト | 候補の側の読めない入力（MED-1）、`[root]`、U+2028・U+0085 の行の数え方、大文字の `.cargo/CONFIG` を事前検査の全体で、基準の `build.jobs` が `true`・0・負の数のときの上限、`Cargo.lock` の新しい名前の「ほか N 件」 | どれも足した |


### spec-reviewer（計画、6 回目。HIGH 0、MED 1、LOW 9）

5 回目の 8 件とコードレビュー 1 回目の 10 件は、spec・plan・tasks と実装・テストに入っていると確かめられた。6 回目は code-reviewer の 2 回目と並行して受け取った。

| 指摘 | 内容 | 対応 |
|---|---|---|
| MED-1 | ソースの `#![allow(warnings)]` などで G2 を無力にできる穴を「未決定」のまま置いていて、決める期限が無い | ロードマップの v0.9.0 の前提に「本物の LLM の Worker の前に、規則にする（ファイルごとの `allow`・`expect` の増加に印、クレートの先頭の lint の組を却下）か AI の監査で見るかを決める」を足し、未解決の項目も期限付きにした。spec の既知の限界と ADR-003 §3 の既知の限界にも書いた |
| LOW-1 | 入れ子の上限の文が「64 段を超える」だが、コードは 64 段に達したら読めない（63 段まで） | spec を「64 段に達するもの（ルートの表を数えず、63 段まで読める）」に、コードの文を「表や配列の入れ子が 64 段に達しています（63 段まで）」に直し、テストの照合も直した |
| LOW-2 | 決めること 3 の「読めないとは…のどれか」に、知らない上の階層のキーと整数・入れ子の上限が無い | 足し、候補の側は R6・基準の側は判定できないと書き添えた |
| LOW-3 | 決めること 1 の末尾の一覧に `.rs` でないターゲットの R7 と入れ子の R6 が無く、`members`・`exclude` の文が古い | 一覧に `.rs` でないターゲットの R7、64 ビットの外の整数と 64 段の入れ子の R6、`Cargo.lock` の知らない上の階層のキーの R6、`fav.toml`・`.favfmt` の R8 を足し、`members`・`exclude` を「N5（`[workspace]` の表を足したときは R7 も付く）」に直した |
| LOW-4 | ADR-003 とロードマップの改訂の行に 2026-12-18 の分が足りない。profile のほかの項目が指標を動かすことが ADR の既知の限界に無い | ADR-003 の改訂の行に 2026-12-18 の分を、ロードマップの改訂の行に `fav.toml`・コードレビューの直し・持ち越しを足した。ADR の既知の限界に profile のほかの項目が指標も動かすことを書いた |
| LOW-5 | 「候補の側の読めない入力」のテストが `Cargo.lock` と設定ファイルで一部の形だけ | `test_unreadable_lock` に 16 進の大きな整数・深い配列・深い表を、`test_unusual_unreadable_config` に深い表を足した。入れ子と整数の確かめを止めると、深い配列（tomllib が先に捕まえる）のほかは落ちることを確かめた |
| LOW-6 | 対照の出力と計測記録 §9 の「コミットした実装」は、コミットの前に書いた文 | 「コードレビュー 1 回目の直しの後。コミットする実装、2026-12-18 の作業ツリー」に直した（コードレビュー 2 回目でコードが変われば取り直す） |
| LOW-7 | テストの無くなった `[[bin]] fav` に `test = false` を付けたくなっても R7 で、favnir の v110.6.0 の着手の前に扱いを決めておく必要がある | spec の favnir の版の表の v110.6.0 の行に、着手の前の設計判断で扱い、人がループの外で入れると書いた |
| LOW-8 | G5・G6 を候補がビルドした `fav` で測ること、`[[bin]] fav` のスタブで `fav_exe_bytes` を偽れること（N5）、テストが偽の `test result:` の行を書けることが既知の限界に無い | spec と ADR-003 の既知の限界に書いた。`fav` の bin の N5 はロードマップの v0.6.0 の持ち越し（人向けの報告で目立たせる）に足した |
| LOW-9 | worktree より上のリポジトリの外の階層の `fav.toml`・`clippy.toml`・`rust-toolchain.toml`・workspace の `Cargo.toml` を見ていない | spec のツールの設定ファイルの棚卸しと ADR-003 の既知の限界に書き、評価の前に確かめることをロードマップの v0.7.0（評価の環境の事前確認）の持ち越しに足した |

### code-reviewer（2 回目。HIGH 0、MED 0、LOW 5、足りないテスト 1）

1 回目の 4 件は正しく直っていると確かめられた（直した箇所を 1 つずつメモリの上で戻すと、どれもテストで捕まる）。cargo の書く正当なファイル（`Cargo.lock` の版 1〜4、CRLF、基準の 2 つの lock）を誤って却下しないこと、
乱数の TOML 20,000 件と境界の入力 15 種で想定外の例外が出ないことも確かめられた。指摘はどれも v0.3.0 からあったもので、LOW-4 のほかは本版で直すか持ち越しを書いた。

| 指摘 | 内容 | 対応 |
|---|---|---|
| LOW-1 | 文字列のリテラルの正規表現が後戻りに備えて 1 文字ごとに状態を積み、1 文字あたり約 600 バイトを使う（32 MiB の `.rs` で約 19 GB。記憶の上限の下では `MemoryError` で終了コード 3） | 所有の量指定子（`*+`）にした（2 つの選択肢は重ならず、どちらも `"` を 1 文字目にしないので、マッチは変わらない）。1 MiB の閉じた・閉じていないリテラルで、`tracemalloc` の最大が 64 MiB より小さいことを確かめるテストを足した（戻すと落ちる） |
| LOW-2 | 候補の操作で終了コード 3 になる道が残る（候補の worktree で `git switch --orphan` → `HEAD` を解決できない、候補のファイルの読み取りの権限を外す） | `HEAD` は評価器も同じく `error` になり、読めないファイルはウイルス対策のロックなど環境の故障と区別できないので、事前検査だけでは直さなかった。spec の決めること 5 と ADR-003 §7 に既知の限界として書き、候補が原因の `error` の分け方を決めるロードマップの v0.7.0 の持ち越しに足した |
| LOW-3 | 読む `Cargo.toml` の合計に上限が無く、32 MiB までのファイルをたくさん足すと tomllib で判定に数十分かかる | 読む候補の側の `Cargo.toml` と追加・変更された `Cargo.lock` の合計が 64 MiB を超えたら、超えたところのファイルに R6 を付けて読まないようにした（`MAX_TOML_TOTAL_BYTES`。1 つで 32 MiB を超えるものは読まずに R6 なので数えない）。上限ちょうどは読み、超えると R6 が 1 件だけになるテストを足した（戻すと落ちる） |
| LOW-4 | 「64 段」の数え方が spec の中で食い違う | spec-reviewer 6 回目の LOW-1 と同じ。直してあった |
| LOW-5 | `Cargo.toml` の値を `==` で比べるので、変えていない `nan` を変更と記録し、`true` と `1` を同じとみなす | 集合のほかは `_canonical`（TOML の形）で比べるようにした（`_same`）。両方に `nan` があれば何も記録せず、`1` → `true` は R7 になるテストを足した（戻すと落ちる） |
| 足りないテスト | `.rs` でないターゲットの `path`（LOW-2 の 1 回目の直し）の単体テストが無い | 足すと R7 と N5、消えただけなら N5 だけ、`src/LIB.RS` は `.rs` として扱う、内容の文の形、を確かめるテストを足した |

### spec-reviewer（計画、7 回目。HIGH 0、MED 0、LOW 9）

6 回目の 10 件とコードレビュー 2 回目の 6 件は、文書とコードに入っていると確かめられた（pytest の 801 件も、足したテストを数えて記録と合うことを確かめた）。
指摘はどれも文書の追従漏れで、すべて直した（LOW-9 の `rust.py` はコメントを動かしただけ）。軽微なものだけになったので、レビューは本回で終える。
コードレビュー 2 回目の直し（`rust.py` の正規表現、`run.py` の `_toml_over_total`、`cargo.py` の `_same`）は code-reviewer に見せ直していない。
直した箇所を 1 つずつ戻すと新しいテストが落ちることを確かめ、7 回目の spec-reviewer も読んで問題が無いとしたので、code-reviewer は 2 回目で終えると決めた。

| 指摘 | 内容 | 対応 |
|---|---|---|
| LOW-1 | 計測記録 §9 の書き出しの実行回数が「直しの後に 1 回」のまま | 「コードレビューの直しの後に 2 回（1 回目と 2 回目の直しの後）」にした |
| LOW-2 | tasks の T2 と plan の Step 2 に「64 段を超える」「64 段まで」が残る | 「64 段に達する（63 段まで）」にそろえた（code-reviewer 1 回目の表は当時の記録として残した） |
| LOW-3 | spec 決めること 1 の末尾の「却下に広げたもの」に 64 MiB の合計の上限が無い | 足した（完了報告の一覧にも入れる） |
| LOW-4 | 合計の上限を超えたときに R6 だけになることが、「見つけたものは全部記録する」と合わない | spec 決めること 5 に、そのときは `Cargo.toml`・`Cargo.lock` から決まるほかの記録も付けない（却下は決まっている）と書いた |
| LOW-5 | tasks の T2〜T4 と spec の「変更するファイル」に、コードレビュー 2 回目の直しが無い | 足した |
| LOW-6 | ADR-003 とロードマップの改訂の行に、コードレビュー 2 回目の分が無い | 足した |
| LOW-7 | リポジトリの外の上の階層のファイルの並びが、ADR-003 とロードマップの v0.7.0 で違う | ADR-003 をロードマップの並び（`.cargo/config*`・`.clippy.toml`・`rust-toolchain` を含む）にそろえた |
| LOW-8 | ロードマップと計測記録 §9 の句点の抜け、ADR-003 の R6 の括弧の重なり | 直した |
| LOW-9 | `rust.py` の `_TOKEN` のコメントが `_IDENT` の上にある、spec のスコープ外の `#![allow]` に期限が無い | コメントを `_TOKEN` の上に動かし、スコープ外に「v0.9.0 の前に決める」と書いた |
