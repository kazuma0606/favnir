# DELE v0.2.0 — 評価器

**前提**: DELE v0.1.0 完了（`8cafe3e`）、ベースライン計測済み（[2026-12-09](../../measurements/2026-12-09-baseline.md)）、favnir v110.0.1（`9f319ac`。2026-12-11 に差し込み、基準コミットにした）
**対象マイルストーン**: DELE v1.0.0 — Walking Skeleton
**依存関係**: v0.1.0
**ブランチ**: `exp/dele`
**ロードマップ**: [roadmap-dele-v0.1-v1.0.md](../../roadmap/roadmap-dele-v0.1-v1.0.md) の v0.2.0

---

## 背景

ADR-003 は「完了を判断するのは決定的な評価器だけ」と決めた。必須ゲート G1〜G8 と指標は、
2026-12-09 のベースライン計測で使い捨てのスクリプト（[baseline_build.py](../../measurements/scripts/baseline_build.py)）として一度だけ動かした。
このバージョンでは、それをループが繰り返し使える部品（`dele.evaluator`）にする。

着手前の確認（2026-12-10）で、計画の前提を変えることが 2 つ分かった。

1. **G4（Bootstrap）は、ベースライン計測で何も実行していなかった。**
   `bootstrap_full_self_hosting` には `#[ignore]` が付いており、ADR-003 と INVARIANTS I-1 のコマンド
   `cargo test bootstrap_full_self_hosting` は、当たった 4 件をすべて飛ばして終了コード 0 になる（ログに `0 passed; 0 failed; 4 ignored`）。
   CI の `cargo test --locked` も `#[ignore]` のテストを実行しないので、少なくとも基準の時点では、I-1 は自動では確かめられていなかった。
2. **実行すると、安全な範囲では完了しない。**
   `-- --ignored` を付けて実行すると、Stage 1（`hello.fav` のコンパイル）は通るが、Stage 2（`compiler.fav` の自己コンパイル）でメモリを使い続ける。
   メモリが際限なく増えるのか、どこかで収まるのかは確かめていない（1 件の実行は 40 GB で止めた）。

   | 実行のしかた | 結果 |
   |---|---|
   | 当たる 4 件を並列（`-- --ignored`） | 約 105 秒で `memory allocation of 10061688 bytes failed`、`0xc0000409` で異常終了 |
   | 本命の 1 件だけ、1 スレッド（`--exact ... --test-threads=1`） | Stage 2 の途中、約 50 秒でメモリが 40 GB を超えた（監視で強制終了） |

   どちらも `599f477` と同じコード（`fav/` に差分なし）、既存の `fav/target` で実行した。マシンの RAM は 128 GB。
   1 件の実行は、進み具合を見るため `--nocapture` を付けた。確認に使った監視のスクリプトとログの要約は、
   [2026-12-10 の計測記録](../../measurements/2026-12-10-evaluator-baseline.md)と `docs/dele/measurements/scripts/watch_g4.ps1` に残す。

---

## 決めること 1: G4 は「既知の失敗」として扱い、実行しない

G4 のコマンドを、本命のテストを確実に 1 件だけ実行する形に直す。

```
cargo test --locked --bin fav -- --include-ignored --exact driver::self_tests::bootstrap_full_self_hosting --test-threads=1
```

- `--include-ignored` にする（`--ignored` は無視されたテストだけを実行するので、I-1 を直すときに `#[ignore]` を外すと 0 件になって偽の不合格になる）
- メモリを使い果たすことは `599f477`（v110.0.0）のコードで確かめた。基準を favnir v110.0.1（`9f319ac`）に移したが、
  v110.0.1 はブートストラップの経路に触れないので、そのまま当てはまると見なす（実行はしていない）
- 合格の条件は、終了コード 0、`test driver::self_tests::bootstrap_full_self_hosting ... ok` の行、要約の行がちょうど 1 行で「1 passed; 0 failed」の 3 つすべて
  （絞り込みに当たるテストが 0 件でも終了コードは 0 になるため）
- `--nocapture` は付けない（付けるとテストの出力が `... ok` の行に混ざる）

ただし、基準の時点ではこのテストがマシンのメモリを使い果たす。評価のたびに実行すると、同じマシンで動いている他のもの（エディタ、Ollama など）を巻き込む。
子プロセスのメモリに上限を付ける仕組み（Windows のジョブオブジェクト）は、資源の確認を扱う v0.7.0 で入れる。
それまでは、基準（`baseline.toml`、§5）に「既知の失敗」として書き、**実行せずに `known_failure` と記録する**。判定には影響させない。

- 判定が `pass` でも、G4 は確かめていない。結果の `unverified_gates` に `G4` を入れ、要約にも「未検証: G4（既知の失敗）」と出す。
- 既知の失敗を外す（G4 を必須に戻す）のは人。手順: (1) favnir 側でブートストラップを直す、(2) メモリの監視を付けて G4 のコマンドを手で実行して合格を確かめる、
  (3) `baseline.toml` の `known_failures` から G4 を消してコミットする、(4) 基準コミットを評価し直す。
- INVARIANTS.md の I-1 のコマンドと CI は、このバージョンでは変えない（`loop/` と `docs/dele/` の外。INVARIANTS.md は ADR-003 §3 の保護パス）。
  直し方は「人への提案」（後述）に書き、完了報告で人に伝える。
- ベースライン計測の記録（G4「合格 0.9 秒」）は消さずに、訂正の注記を足す。

## 決めること 2: 評価器と候補の位置関係（信頼境界）

ADR-003 §2 の「評価器は基準コミットに固定した別のチェックアウトから実行する」を、v0.2.0 では次の規則にする。

| 用語 | 意味 |
|---|---|
| 評価器のチェックアウト | `dele` を起動したチェックアウト。`dele` パッケージのファイルの位置から上にたどって `.git` を探して決める |
| 候補 | 評価する作業ツリー。`--candidate` で指定する |
| 守る対象 | 評価器のチェックアウトのルート、その git ディレクトリ、共通の git ディレクトリ |

1. **評価器のコードと基準は、評価器のチェックアウトから読む。** 候補の中の Python（`loop/` を含む）は読み込まない・実行しない。
   評価器が起動する子プロセスは `cargo`、`rustc`（バージョンの取得）、`fav`（候補からビルドしたもの）、`wasm-pack`、`git`、`taskkill`（Windows でプロセスツリーを止める）だけで、候補の中で `python` や `uv` は起動しない。
   基準のテスト名の一覧も、評価器のチェックアウトのものを使う（候補の中にある同じ名前のファイルは使わない）。
2. **候補は、評価器と同じリポジトリの linked worktree に限る**（`git worktree add` で作ったもの。v0.5.0 でループが作る形）。
   候補の `.git` は git を使わずに読み、次をすべて満たすことを確かめる。
   - `.git` が通常のファイルで、`gitdir: <パス>` の 1 行
   - そのパスが `<評価器の共通の git ディレクトリ>/worktrees/<名前>` のディレクトリ
   - そのディレクトリの `gitdir` ファイルが、候補の `.git` を指し返す
   - そのディレクトリの `commondir` が、評価器の共通の git ディレクトリを指す
3. **候補に対する git は、すべて `--git-dir`、`--work-tree`、環境変数 `GIT_COMMON_DIR` を明示し、`--no-optional-locks -c core.fsmonitor=false` を付けて実行する。**
   候補の `.git` ファイルは最初の検証でしか読まない。評価中に候補のコード（テストなど）が `.git` ファイルや `commondir` を書き換えても、git の実行先は変わらない。
   ただし git は実行のたびに git ディレクトリの中身（`HEAD`、`index`、`config`、`info/exclude` など）を読む。候補のコードはこれらも書き換えられる
   （`skip-worktree` や `info/exclude` で変更を隠す、など）。G8 では `.git` ファイルに加えて、主なメタデータのファイルのハッシュを前後で比べ、変わっていれば不合格にする（§6）。
4. **候補、`--out`、`--target-dir`、状態の置き場は、守る対象と重ならない**（どちらの向きにも）。
   v0.1.0 の状態の置き場の確認には、リポジトリのルートに加えて git ディレクトリと共通の git ディレクトリを加える。
   worktree のチェックアウトでは `.git` がファイルになり、本当の git ディレクトリがルートの外にあるため（ロードマップ v0.2.0 の宿題）。
   候補、`--out`、`--target-dir` どうしも重ならない。
5. **評価器のチェックアウトが見つからないときはエラーにする。** v0.1.0 では状態の置き場の重なりの確認を黙って飛ばしていた（v0.1.0 の spec「後のバージョンで扱う境界」）。
   評価器は基準を自分のチェックアウトから読むので、チェックアウトの外では動かせない。`config show` も同じ扱いにする。
6. **評価器のチェックアウトの状態を結果に残す。** コミットと、`loop/` と基準のテスト名の一覧に未コミットの変更があるか（`dirty`）。
   基準コミットへの固定そのもの（固定したチェックアウトを用意して、そこから起動すること）は、制御ループを作る v0.6.0 で行う。
7. **起動はコンソールスクリプト `dele` から行う**（`uv run --project <評価器>/loop dele ...` か、`<評価器>/loop/.venv` の `dele`）。
   `python -m dele` はカレントディレクトリを `sys.path` の先頭に入れるので、カレントが候補の中だと候補の `dele` を読み込める。
   これを対照実験で確かめ、README に書く。`PYTHONPATH` も同じ理由で設定しない（README に書く）。
8. **外部のツールは絶対パスで起動する。** Windows では、名前だけで起動するとプロセスのカレントディレクトリから実行ファイルを探す（`cwd=` を指定しても変わらない）。
   起動の前に `PATH` の絶対パスの項目だけから `cargo`、`rustc`、`wasm-pack`、`git` を探して絶対パスにする（空の項目と相対パスの項目は飛ばす）。
   `taskkill` は `%SystemRoot%\System32\taskkill.exe` で呼ぶ。カレントディレクトリが候補・`--target-dir`・`--out` の中にあるとき、
   またはツールがそれらの中にあるときはエラーにする。解決したツールのパスは結果に残す。
   `PATH` に見つからないツールは名前のまま残す。起動すると OS の探索に任され、見つからなければそのステップが `error` になる
   （Windows の探索はプロセスのカレントディレクトリも見るが、カレントディレクトリが候補などの中に無いことは確かめてある）。
9. **子プロセスに渡す環境変数を絞る。** 候補のコードに資格情報を渡さない（ADR-003 §2）。結果を変えてしまう変数も渡さない。
   消すもの: `AWS_*`、`GIT_*`（設定ファイルの場所を決める `GIT_CONFIG_GLOBAL`、`GIT_CONFIG_SYSTEM`、`GIT_CONFIG_NOSYSTEM` は残す）、`UV_*`、
   名前が `_TOKEN` か `_KEY` で終わるもの、`SECRET`・`PASSWORD`・`CREDENTIAL` を含むもの、`DATABASE_URL`、`PYTHONPATH`、`PYTHONHOME`、`PYTHONSTARTUP`、`VIRTUAL_ENV`。
   消した変数の名前を結果に残す。`DATABASE_URL` が無いとき、Postgres の結合テスト 3 件は先頭で戻って `ok` になる（基準と同じ扱い）。

守れないもの（v0.2.0 の範囲外）: 候補のコード（`build.rs`、手続きマクロ、テスト、`fav` 自体）は、評価中に評価器と同じユーザーの権限で動く。
評価器のファイル、`--out` の結果、その他の場所を書き換えられる。共通の git ディレクトリ（`config`、フックなど）への書き換えは、評価の後も人のチェックアウトに残る
（G8 で検出するのは §6 のメタデータのファイルだけで、`refs/` などは比べない。検出しても元に戻さない）。これを防ぐには OS の分離（別ユーザー、コンテナ、Windows Sandbox）が要る。
事前検査（v0.3.0）で `build.rs` の追加・変更の扱いを決め、OS の分離はループを無人で回す前に ADR で扱う。

## 決めること 3: ビルド生成物の置き場

- `--target-dir` を必須にし、cargo には `CARGO_TARGET_DIR` で渡す。候補の中に `target/` を作らない（ADR-004 §3「target は作業ツリーの外に 1 つ」）。
  - favnir 本体: `<target-dir>/fav`
  - WASM（G7）: `<target-dir>/wasm`。出力（`--out-dir`）は `<target-dir>/wasm-pkg`
  - クリーンビルドの計測: `<target-dir>/clean-<run_id>-<n>`（毎回新しく作り、計測の直後に消す）
- `<target-dir>` は既にあれば使い回す（2 回目からの評価を速くするため）。評価器は `<target-dir>` そのものは消さない。
- target をこの位置に置いたときの最長のパスは、共有の target で約 189 文字、クリーンビルドの計測で約 214 文字
  （既存の `fav/target` の中の最長の相対パスが 138 文字、`<target-dir>` が 46 文字、`\fav\` と `\clean-<run_id>-<n>\` の分を足した場合）で、Windows の 260 文字に届かない。
- ADR-004 §3 の「target は 1 つ」に対し、favnir 本体（`fav`）と WASM（`wasm`）の 2 つになる（WASM はターゲットとプロファイルが違い、共有しても再利用されないため）。

## 決めること 4: 結果の形と終了コード

- 結果は `<out>/result.json`（スキーマは §7）。各ステップのログは `<out>/logs/` に 1 ステップ 1 ファイル。
- `<out>` は存在しないか空のディレクトリに限る（前の結果と混ざらないように）。
- ゲートの状態は `pass`、`fail`、`error`、`skipped`、`known_failure` の 5 つ。

| 状態 | 意味 |
|---|---|
| `pass` | 合格 |
| `fail` | 不合格（候補の問題。終了コードの誤り、時間切れ、基準より悪化） |
| `error` | 評価できない（評価器や環境の問題。ツールが無い、出力を読めない、評価器の例外） |
| `skipped` | 前提のゲートが合格しなかったので実行しない（G5・G6 は G1 が前提） |
| `known_failure` | 基準で既知の失敗。実行しない（§5） |

- 判定（`verdict`）: どれかが `fail` なら `fail`。そうでなく、どれかが `error` なら `error`。それ以外は `pass`。
  `error` は ADR-003 §7 の「評価器が判断不能を返した」にあたる（v0.6.0 で人の判断ゲートに回す）。
- `complete`: G1〜G8 のすべてが `pass`、`fail`、`known_failure` のどれかになったとき `true`（一部のゲートだけを選んだときや、`error`・`skipped` があるときは `false`）。
- `unverified_gates`: `known_failure` のゲート。判定が `pass` でも、これらは確かめていない（ADR-003 §1 の「必須ゲートを全部通ったら完了」とは、この分だけずれる）。
- 終了コード: 0 = `pass`、1 = `fail`、2 = 使い方・設定・引数の誤り（v0.1.0 と同じ）、3 = `error`、130 = `Ctrl+C` で中断（結果は書かない）。

---

## 実装内容

### 1. ディレクトリ構成

```
loop/src/dele/
  errors.py              ConfigError（設定・引数の誤り。CLI は終了コード 2）
  paths.py               パスの検証と正規化、リポジトリと git ディレクトリの検出（config.py から移す）
  config.py              状態の置き場（守る対象に git ディレクトリを加える）
  cli.py                 eval サブコマンドを追加
  evaluator/
    __init__.py          公開する API
    baseline.toml        基準（§5）
    baseline.py          baseline.toml とテスト名の一覧の読み込み・検証
    model.py             ゲートの ID・状態、結果の型、JSON への変換
    process.py           子プロセスの実行（ログ、所要時間、時間切れでプロセスツリーごと止める）
    environ.py           子プロセスに渡す環境変数、ツールの場所（決めること 2 の 8・9）
    parsing.py           cargo と fav の出力の読み取り（純粋関数）
    workspace.py         評価器と候補の検証、候補に対する git、G8 のスナップショット
    gates.py             G1〜G8
    metrics.py           指標
    run.py               評価の全体の流れ（evaluate）
loop/tests/
  conftest.py            git のリポジトリと worktree を作る補助を追加
  fakes/                 偽の cargo、fav、wasm-pack（Python のスクリプト。シナリオの JSON で振る舞いを決める）
  test_paths.py ほか     §10
```

`config.py` のパスの補助関数（`_absolute`、`_normalize`、`_overlaps` など）は、評価器からも使うので `paths.py` に公開関数として移す。
`config.py` の振る舞いは、§9 の変更を除いて変えない（v0.1.0 のテストはそのまま通る。`.git` が無いリポジトリのルートを渡したときは、git ディレクトリなしとして扱う）。

### 2. コマンド

```
dele eval --candidate PATH --target-dir PATH --out PATH
          [--gate ID]... [--clean-builds N] [--rebuilds N] [--timeout SECONDS] [--json]
```

| オプション | 内容 |
|---|---|
| `--candidate` | 評価する作業ツリー（決めること 2 の 2） |
| `--target-dir` | ビルド生成物の置き場（決めること 3） |
| `--out` | 結果とログの置き場。存在しないか空のディレクトリ |
| `--gate` | 評価するゲート（`G1`〜`G8`、繰り返し可）。省略時はすべて。G5・G6 を選ぶと G1 も評価する |
| `--clean-builds` | クリーンビルドの計測の回数（既定 0。0 なら計測しない） |
| `--rebuilds` | 再ビルドの計測の回数（既定 0） |
| `--timeout` | 1 ステップの時間の上限（秒、既定 3600） |
| `--json` | 要約の代わりに result.json と同じ内容を標準出力に出す |

パスの規則（`--candidate`、`--target-dir`、`--out`）: v0.1.0 の `--state-dir` と同じ（空、制御文字、環境変数の形、末尾が空白か「.」の部品、
ドライブ相対・ルート相対はエラー。`~` はホームで展開し、相対パスはカレントが基準。Windows ではドライブ文字で始まるパスに限る）。
加えて決めること 2 の 4 の重なりを確かめる。`--target-dir` は既にあればディレクトリであること。

要約の出力（`--json` なし）は、1 ゲート 1 行で ID、状態、所要時間、短い説明。最後に判定と result.json のパス。

```
G1  pass           234.3 秒
G3  pass            67.2 秒  テスト名 4643 件（不足 0、追加 0）
G4  known_failure            既知の失敗（実行しない）: ...
判定: pass（G1〜G8 をすべて評価。未検証: G4（既知の失敗））
結果: <out>\result.json
```

### 3. ゲート

cwd は `fav` 系が `<candidate>/fav`、G7 が `<candidate>`。`fav` は `<target-dir>/fav/debug/fav.exe`（Windows 以外は `fav`）。

| ID | ステップ（コマンド） | 合格の条件 |
|---|---|---|
| G1 | `cargo build --locked` | 終了コード 0 |
| G2 | `cargo clippy --locked -- -D warnings` | 終了コード 0 |
| G3 | (1) `cargo test --locked --no-run`、(2) `cargo test --locked --no-fail-fast`、(3) `cargo test --locked -- --list` | 3 つとも終了コード 0。(2) の libtest の要約の行（`test result: ... filtered out`）の失敗の合計が 0。(2) のテストのバイナリの見出し（`Running`、`Doc-tests`）の数と要約の行の数が同じ。(3) の重複を除いたテスト名の集合が、基準の集合を含む |
| G4 | `cargo test --locked --bin fav -- --include-ignored --exact driver::self_tests::bootstrap_full_self_hosting --test-threads=1` | 終了コード 0、`test driver::self_tests::bootstrap_full_self_hosting ... ok` の行、要約の行が 1 行で「1 passed; 0 failed」。**基準で既知の失敗なので v0.2.0 では実行しない**（決めること 1） |
| G5 | (1) `fav check --legacy-check self/compiler.fav`、(2) `fav check self/checker.fav`、(3) `fav check self/cli.fav`、(4) `fav check self/compiler.fav`（既定経路） | (1)〜(3) は終了コード 0。(4) は下記 |
| G6 | `fav lint`（2 ファイル）、`fav fmt --check`（2 ファイル）、`fav test`（5 ファイル）。引数は CI と同じ（下記） | すべて終了コード 0 |
| G7 | `wasm-pack build crates/favnir-wasm --target web --out-dir <target-dir>/wasm-pkg --out-name favnir --release` | 終了コード 0 |
| G8 | 評価の前後で候補の作業ツリーと git のメタデータを比べる（§6） | 既知の生成ファイルと既知の問題のほかに変更が無く、`.git` ファイルと git のメタデータが変わっていない |

G5 の (4)（既定経路）の合格の条件。出力は、1 行目の `self/compiler.fav: no errors found`（第 1 段の検査）、続いて `error[E0024]` の診断、
最後に要約の行 `error: 13 type state mismatch(es) (E0024)` の形（2026-12-09 の記録）。

- 終了コードが 0 か 1（それ以外と時間切れは不合格）
- コードの無い `error` で始まる行（診断の見出し `error[Exxxx]` と要約の行 `error: N ... (Exxxx)` 以外）が無い
- 終了コード 1 なら、`error[Exxxx]` の行が 1 つ以上ある
- `error[Exxxx]` の行の件数が、エラーコードごとに基準の上限以下（基準にないコードの上限は 0）。減ったコードは改善として記録する
- 終了コード 1 なら、要約の行の件数がエラーコードごとに `error[Exxxx]` の行の件数と同じ（チェッカーが途中で止まって診断が減ったのを、改善と見誤らない）

G6 の引数（CI の `ci.yml` と同じ）:

```
fav lint --deny-warnings --allow W017 --allow W018 --allow W019 self/compiler.fav
fav lint --deny-warnings --allow W012 --allow W017 --allow W018 --allow W019 self/checker.fav
fav fmt --check self/compiler.fav
fav fmt --check self/checker.fav
fav test self/checker.fav      （compiler、codegen、lexer、parser も同じ）
```

- ゲートの順序は G1 → G2 → G3 → G4 → G5 → G6 → G7 → G8。G8 は同じ実行で評価したゲートすべての前後を比べる。
- G5・G6 を選ぶと G1 も評価する。G1 が `pass` でなければ G5・G6 は `skipped`。
- 1 つのゲートが落ちても、残りのゲートは評価する（どこが壊れたかを全部見せるため）。
- G3 の (2) に `--no-fail-fast` を付ける（CI には無い）。付けないと最初に落ちたテストのバイナリで止まり、失敗の件数が分からない。合否は変わらない。
- G3 では、無視されたテスト（`#[ignore]`、基準で 95 件）の数を記録する。無視されたテストはどのゲートでも実行されない。
  `--list` は無視されたテストも数えるので、候補がテストに `#[ignore]` を足しても G3 は合格する。無視されたテストの名前の集合を基準と比べるのは v0.3.0（後述）。
- G3 の (2) の見出しと要約の行の数を比べるのは、テストの中で `std::process::exit(0)` を呼ぶと、そのバイナリが要約の行を出さずに終了コード 0 で終わるため。
  結合テストが漏らす `fav test` の要約の行（`... 0 filtered; finished in ...`、`filtered out` が無い）は数えない。
- ステップの時間切れは `fail`（`timed_out: true` を記録）。ツールが見つからないなど、起動できないときは `error`。
- 出力を読めないとき（G3 で終了コード 0 なのに `test result:` 行が無い、など）は `error`。
- ゲートの評価中に評価器の中で例外が起きたら、そのゲートを `error` にして（例外の型と文言を記録）次に進む。

### 4. 指標

| 名前 | 単位 | 測り方 |
|---|---|---|
| `clean_build_seconds` | 秒 | 新しい `<target-dir>/clean-<run_id>-<n>` で `cargo build --locked`。`--clean-builds` の回数だけ測り、中央値と各回の値。測るたびに消す |
| `clean_build_target_bytes` | バイト | 上のビルドの直後の容量（各回） |
| `rebuild_seconds` | 秒 | `<candidate>/fav/src/lint.rs` の更新時刻を今にしてから `cargo build --locked`。`--rebuilds` の回数。G1 が `pass` のときだけ |
| `test_seconds` | 秒 | G3 の (2) の所要時間 |
| `target_bytes` | バイト | 全ゲートの後の `<target-dir>/fav` の容量と、`debug/deps`、`debug/build`、`debug/incremental` の内訳 |
| `wasm_target_bytes` | バイト | `<target-dir>/wasm` の容量 |
| `crates` | 件 | `<candidate>/fav/Cargo.lock` の `[[package]]` の数 |
| `fav_exe_bytes` | バイト | `<target-dir>/fav/debug/fav.exe` |
| `test_binary_bytes` | バイト | G3 の (2) で実行したテストのバイナリ（見出しの括弧の中の名前で `<target-dir>/fav/debug/deps/` から探す）の大きさの合計と個数 |
| `target_bytes_start` / `target_fresh` | バイト / 真偽 | 評価を始めたときの `<target-dir>/fav` の容量と、それが空（無いか 0 バイト）だったか |
| `free_bytes_start` / `free_bytes_end` | バイト | `<target-dir>` のあるドライブの空き（ADR-004。しきい値の判定は v0.7.0） |

- クリーンビルドの計測は、ゲートより前に行う（使い捨ての target を消してから共有の target を作るので、ディスクの使用の山が低い）。
- 再ビルドの計測は G6 の後、G7 の前（ベースライン計測と同じ位置）。
- 計測が失敗しても（ビルドが落ちた、など）ゲートの判定には影響させない。値の代わりに失敗の理由を記録する。
- 推論と計測を同時に走らせない確認（ADR-004 §5、Ollama のモデルが読み込まれていないこと）は v0.7.0。v0.2.0 では人が事前に確かめる。
- 指標の基準値（比べる相手）は、基準コミット `9f319ac` を空の target から評価した完了確認の 3 回目
  （`out-3`、`docs/dele/measurements/data/2026-12-11-evaluator-baseline.json`、計測記録 §5）の値を使う。
  使うのは `target_fresh` が `true` の実行（空の `<target-dir>` から始めたもの）だけ。レビューの対応で評価し直したときも、指標はこの実行の値を基準にする
  （評価し直しでは target を使い回すので `target_fresh` が `false` になる）。1・2 回目（`599f477`）の値は参考にとどめる。
  2026-12-09 の値は target の置き場が違う（リポジトリの中）ので、参考にとどめる。
- 共有の target を使い回すと、前の候補の生成物が積み重なる（cargo の指紋に worktree のパスが入るため）。`target_bytes` を比べてよいのは `target_fresh` のときだけ。
- 完了確認ではクリーンビルドと再ビルドを 3 回ずつ測り、中央値を使う。ADR-003 §5 のウォームアップ（1 回目を除く）は v0.2.0 では入れない
  （各回の値は残すので、後から除ける）。クリーンビルドは ±15% ほどぶれる（2026-12-09 の計測）。
- `--rebuilds` を、G1 を評価しない `--gate` と組み合わせたときは、再ビルドを測らずに理由を記録する（G1 の合格が前提のため）。

### 5. 基準（`baseline.toml`）

評価器のパッケージの中に置き、`importlib.resources` で読む（評価器のチェックアウトのものだけを使う）。

```toml
# 評価の基準（ADR-003）。評価器のチェックアウトから読み、候補の作業ツリーにある同じファイルは使わない

[baseline]
# 2026-12-11 に、favnir v110.0.1（並列実行で競合するテストの修正）のコミットに取り直した（人の判断。前は 599f477）
name = "2026-12-11"
commit = "9f319ac677a9ea53a168f9972d7a78571986d230"
# 評価器のチェックアウトのルートからの相対パス（/ 区切り）。
# テスト名の集合は v110.0.1 で変わらない（2026-12-11 に、4,643 件が一致することを確かめた）ので、2026-12-09 の一覧を使う
test_names = "docs/dele/measurements/data/2026-12-09-baseline-test-names.txt"

[known_failures]
# 基準で既知の失敗。ここに書いたゲートは実行せず known_failure と記録する
G4 = "Stage 2（compiler.fav の自己コンパイル）でメモリを使い果たす（2026-12-10 確認）。メモリの上限を付けられる v0.7.0 までは実行しない"

[g5.known_errors]
# fav check self/compiler.fav（既定経路）で許す件数の上限。増えたら不合格、減ったら改善として記録する
E0024 = 13

[g8]
generated = ["fav/tmp/**"]                          # テストが書き換える既知の生成ファイル
known_issues = ["crates/favnir-wasm/Cargo.lock"]    # 既知の問題（WASM の Cargo.lock が v10.0.0 の時代のまま）
```

読み込みの規則:

- UTF-8（BOM なし）。知らないキーはエラー。型の誤りはエラー
- `baseline.commit` は 40 桁の小文字の 16 進数
- `known_failures` のキーは `G1`〜`G8`、値は空でない文字列（理由）。`G8` は既知の失敗にできない（他のゲートの前後を比べる役目なので）
- `known_errors` のキーは `E` と 4 桁の数字、値は 0 以上の整数
- パターンは `/` 区切りの相対パスで、`PurePosixPath.full_match` の形（`**` は任意の深さ）
- テスト名の一覧: UTF-8、1 行 1 名、空行なし、重複なし、前後に空白なし。1 件以上。パスは評価器のチェックアウトの中に限る（`..` で外に出られない）。
  改行は LF と CRLF のどちらでもよい（2026-12-09 の一覧は、作業ツリーでは CRLF。`git` の `core.autocrlf` によっても変わる）
- 誤りは評価を始める前に `ConfigError`（終了コード 2）

基準のテスト名の一覧（`docs/dele/measurements/data/`）は評価器の入力になったので、候補がこれを書き換えて基準コミットに入ると、次の評価の基準が緩む。
v0.3.0 の事前検査で保護パスに加える（ADR-003 §3 に追記する）。

### 6. G8: 作業ツリーの衛生

評価の前と後に、候補の作業ツリーのスナップショットを取って比べる。

- `git --git-dir=<候補の git ディレクトリ> --work-tree=<候補> status --porcelain=v1 -z --untracked-files=all --ignored=traditional --no-renames` の各行の
  パス、状態の 2 文字、ファイルの中身の SHA-256（ファイルが無ければ無し）。無視されたファイルも 1 つずつ並ぶ（`!!`）
- 候補の `.git` ファイルの中身（ディレクトリに置き換えられたら、読めないので変更になる）
- git のメタデータのファイルの SHA-256: 候補の git ディレクトリの `HEAD`、`commondir`、`gitdir`、`config.worktree`、`index`、
  共通の git ディレクトリの `config`、`config.worktree`、`info/exclude`、`hooks/` の中のファイルすべて

前後で、増えたパス、消えたパス、状態か中身が変わったパスを「変更」とし、`baseline.toml` の `generated` と `known_issues` で分類する。
どちらにも当たらない変更（`unexpected`）があるか、`.git` ファイルかメタデータが変わっていれば `fail`。

- 前のスナップショットは、評価の中で最初に取る（ツールのバージョンの取得やクリーンビルドの計測より前）
- 読めないファイルは「無い」と区別して印を付け、前後で同じでも変更として扱う（中身を確かめられないため）
- `index` は `skip-worktree` や `assume-unchanged` の印を含むので、これらで変更を隠すと `index` のハッシュが変わる。
  git は `--no-optional-locks` で実行するので、評価器の `git status` が `index` を書き換えることはない

- 前の時点で既に変更されていたファイル（Worker のパッチ）がさらに書き換えられても、中身の比較で検出する
  （ベースライン計測のスクリプトは `git status` の行を比べていたので、同じファイルの 2 度目の変更を見落とした）
- ファイルの更新時刻だけの変化（再ビルドの計測での `lint.rs`）は変更にならない
- パスは git の出力のまま（`/` 区切り、UTF-8）。UTF-8 として読めないバイトは `surrogateescape` で保つ
- 無視されたファイル（`.gitignore`、`info/exclude`、利用者の既定の excludes）も見る（再レビュー MED-C）。
  `*` だけの `.gitignore` を新しいディレクトリに置く（uv が作る `.venv` と同じ形）、既定の excludes を書き換える、といった方法で、
  評価中に作ったファイルを `git status` から隠せないようにするため。target を候補の外に置くので、候補の中の無視されたファイルは少ない
  （2026-12-10 の完了確認の 1 回目の後で 0 件）。無視されたファイルが既知の生成ファイルなら、`generated` に足すかを人が決める
- 限界: 共通の git ディレクトリの `refs/`、`packed-refs`、`logs/`、利用者の git の設定（`~/.gitconfig`、`GIT_CONFIG_GLOBAL` の指す先）は比べない。
- 限界: 中身の比較が効くのは `git status` に出たパスだけ。追跡中で変更の無かったファイルを、同じ大きさのまま書き換えて mtime を戻すと、
  Windows の git は stat の情報で「変更なし」と判断するので見落とす（2026-12-11 のコードレビューで確認。v0.6.0）。
  評価器のチェックアウトで人が同時にコミットすると変わるため。評価器のチェックアウトを固定する v0.6.0 で、比べる対象に加えるかを決める

### 7. 結果の JSON（`result.json`）

完了確認の 3 回目（2026-12-11）の結果から抜き出した例（`...` は省略。`paths` は伏せた。全体は `docs/dele/measurements/data/2026-12-11-evaluator-baseline.json`）。

```json
{
  "schema": "dele.eval/1",
  "dele_version": "0.2.0",
  "run_id": "20261211T195912-4d2e",
  "started_at": "2026-12-11T19:59:12+09:00",
  "finished_at": "2026-12-11T20:19:18+09:00",
  "verdict": "pass",
  "complete": true,
  "unverified_gates": ["G4"],
  "requested_gates": ["G1", "G2", "G3", "G4", "G5", "G6", "G7", "G8"],
  "paths": {"evaluator": "...", "candidate": "...", "target": "...", "out": "..."},
  "evaluator": {"commit": "9f319ac...", "dirty": ["loop/CHANGELOG.md", "..."], "baseline": "2026-12-11",
                "baseline_commit": "9f319ac677a9ea53a168f9972d7a78571986d230", "baseline_test_names": 4643},
  "candidate": {"commit": "9f319ac...", "changes_before": 0},
  "environment": {"os": "Windows-11-10.0.26300-SP0", "python": "3.14.3", "cpu_count": 20,
                  "rustc": "rustc 1.93.1 (...)", "cargo": "cargo 1.93.1 (...)", "wasm_pack": "wasm-pack 0.14.0", "git": "git version 2.52.0.windows.1",
                  "tools": {"cargo": "<home>\\.cargo\\bin\\cargo.EXE", "...": "..."},
                  "build_env_vars": [], "removed_env_vars": ["GIT_EDITOR", "VIRTUAL_ENV", "..."]},
  "gates": [
    {"id": "G1", "status": "pass", "seconds": 234.3, "reason": null, "details": {},
     "steps": [{"name": "G1-build", "argv": ["<home>\\.cargo\\bin\\cargo.EXE", "build", "--locked"], "cwd": "<candidate>\\fav",
                "exit_code": 0, "seconds": 234.3, "timed_out": false, "error": null, "log": "logs/04-G1-build.log"}]},
    {"id": "G3", "status": "pass", "seconds": 67.2, "reason": null,
     "details": {"passed": 5242, "failed": 0, "ignored": 95, "result_lines": 5, "binaries": 5, "listed": 4643, "baseline": 4643,
                 "missing": 0, "added": 0, "missing_sample": [], "added_sample": [], "names_file": "test-names.txt"},
     "steps": ["..."]},
    {"id": "G4", "status": "known_failure", "seconds": 0, "reason": "既知の失敗（実行しない）: ...", "details": {}, "steps": []},
    {"id": "G8", "status": "pass", "seconds": 0, "reason": null,
     "details": {"covered": ["G1", "G2", "G3", "G4", "G5", "G6", "G7"], "unexpected": 0, "dot_git_changed": false, "git_meta_changed": [],
                 "changes": [{"path": "crates/favnir-wasm/Cargo.lock", "kind": "known_issue", "before": null, "after": " M"}, "..."]},
     "steps": []}
  ],
  "metrics": {"clean_build_seconds": {"samples": [254.7, 241.4, 260.3], "median": 254.7, "errors": []},
              "clean_build_target_bytes": [6178701737, 6178693511, 6178701861],
              "rebuild_seconds": {"samples": [11.5, 11.1, 10.8], "median": 11.1, "errors": []},
              "test_seconds": 23.2, "target_bytes": 8549732014, "target_breakdown": {"debug/deps": 4288667303, "...": "..."},
              "wasm_target_bytes": 222132445, "crates": 645, "fav_exe_bytes": 141944320,
              "test_binary_bytes": {"total": 510094848, "files": 4, "missing": 0},
              "target_bytes_start": null, "target_fresh": true, "free_bytes_start": 69070483456, "free_bytes_end": 58684858368}
}
```

- `paths` だけに絶対パスを書く。それ以外の文字列（ステップの `argv` と `cwd`、`reason`、`details`、`environment` など）では、
  `<evaluator>`、`<candidate>`、`<target>`、`<out>`、`<home>` に置き換える（長いパスから順に。Windows では大文字と小文字を区別せず、`/` 区切りの形も置き換える）。
  リポジトリに記録するときは `paths` を伏せれば済む
- `environment.build_env_vars` は、子プロセスに渡した環境変数（決めること 2 の 9 で消したものを除く）のうち、`CARGO_` か `RUST` で始まるものの**名前だけ**（値にトークンが入り得るため）。
  ツールのバージョンは `<candidate>/fav` で実行して取る（候補の `rust-toolchain` があれば効くため）。取れなければ `null`
- ゲートごとの `details`:
  - G3: 合格・失敗・無視の合計、一覧の件数、基準の件数、不足と追加の件数、それぞれ先頭 20 件。全件は `<out>/test-names.txt`、`<out>/g3-missing.txt`、`<out>/g3-added.txt`
  - G3: テストのバイナリの数（`binaries`）と要約の行の数（`result_lines`）
  - G4: テスト名、合格・失敗の合計、要約の行の数（実行したとき）。既知の失敗の理由は `reason`
  - G5: 既定経路の終了コード、エラーコードごとの件数・要約の行の件数・上限、増えたコード、減ったコード（改善）
  - G6: `fav test` のファイルごとの合格・失敗の件数
  - G8: 比べたゲート、変更（パスと分類）、`unexpected`、`.git` の書き換えの有無、変わったメタデータ（`git_meta_changed`）
- 指標は §4 の名前。測っていないものは `null`

### 8. 子プロセス

- 標準出力と標準エラーをまとめてログのファイルにバイトのまま書く。読むときは UTF-8（`errors="replace"`）で読む
- git の出力は `encoding="utf-8"` を明示して読む（`-z` のパスは `surrogateescape`）
- 環境変数: 決めること 2 の 9 で絞ったものに、`child_env()`（v0.1.0）の UTF-8 の指定と `CARGO_TERM_COLOR=never`、`CARGO_TARGET_DIR` を足す。標準入力は `DEVNULL`
- 時間切れのときは、プロセスツリーごと止める（Windows は `taskkill /F /T /PID`、その他はプロセスグループに `SIGKILL`）。
  cargo だけを止めると rustc やテストのプロセスが残り、target のファイルをつかんだままになるため
- 限界: Windows の `taskkill /T` は根のプロセスから親子関係をたどる。根（cargo）が先に終わっていると、残った子孫は止められない。
  ジョブオブジェクトで囲む方法は、メモリの上限と合わせて v0.7.0 で入れる
- 限界: プロセスツリーを止めるのは、時間切れと `Ctrl+C` のときだけ。正常に終わったステップの子孫が残っていても止めないので、
  それが G8 の後のスナップショットの後に候補を書き換えても検出できない。これも v0.7.0 のジョブオブジェクトで扱う
- 限界: `uv run` が `PATH` の先頭に足す評価器の `loop/.venv/Scripts`（Windows 以外は `bin`）は、そのまま子プロセスに渡る
  （`VIRTUAL_ENV` は消している）。候補のビルドやテストが `python` を名前で起動すると、評価器の仮想環境の Python が動く。
  候補の中の Python は読み込まないので信頼境界は破れないが、評価器の依存（開発時の依存を含む）が候補から見える。`PATH` を絞るのは v0.7.0 で資源の確認と合わせて決める
- 終了は 0.5 秒の間隔で繰り返し待つ（Windows では長い `wait` の間 `Ctrl+C` が届かないため）
- `Ctrl+C`（`KeyboardInterrupt`）でも実行中のプロセスツリーを止めてから抜ける。結果は書かない（終了コード 130）
- OS で分かれる処理（`kill_tree` と `start_new_session`）は、`process.py` だけ `sys.platform` で分ける（型の定義上 `os.killpg` が Windows に無いため。
  v0.1.0 の「OS 名は引数で渡す」の例外）。Windows 以外の分岐は、Windows のテストでは実行しない

### 9. 設定（v0.1.0 の `config.py`）の変更

- `paths.find_git_dirs(repo_root)`: `.git` が無ければ空、ディレクトリならそれ、ファイルなら `gitdir:` の先と、その `commondir` の先を返す（git を起動しない）。
  `.git` はリンクをたどらずに調べる。相対パスは、`.git` ファイルならそのディレクトリ、`commondir` なら git ディレクトリが基準。読めない・形が違うときは `ConfigError`
- 状態の置き場の重なりの確認に、git ディレクトリと共通の git ディレクトリを加える。エラーの理由には、重なった相手のパスを入れる
- `Config` に `git_dirs` を足し、`config show` に `git_dirs`（JSON は配列、テキストは `; ` 区切り、無ければ `(なし)`）を出す
- `load_config` は、評価器のチェックアウトが見つからなければ `ConfigError`（決めること 2 の 5）。`resolve_config` に `repo_root=None` を渡したときの振る舞いは変えない（単体テスト用）
- `dele --version` は `dele 0.2.0`

### 10. テスト

テストは振る舞いを確かめるものだけにし、件数を目標にしない（2026-12-10 のユーザー判断）。
cargo、fav、wasm-pack は偽物（`tests/fakes/`）に差し替え、git は本物を使う（一時ディレクトリにリポジトリと worktree を作る）。

| ファイル | 確かめること |
|---|---|
| `test_parsing.py` | `cargo test` の `test result:` 行の合計、テストのバイナリの見出し（漏れた `fav test` の要約の行を数えない）、`--list` のテスト名（`: test` と `: bench` の行だけ）、特定のテストの `... ok` 行、`error[Exxxx]` の件数、`fav check` の要約の行とコードの無いエラー、`fav test` の件数、壊れた出力・空の出力 |
| `test_process.py` | 終了コードとログ、所要時間、ツールが無いときの `error`、時間切れで孫プロセスまで止まる（孫が書き続けるファイルが止まることで確かめる）、`KeyboardInterrupt` でツリーを止めて送出する、短い間隔で待つ、表示用のパスの置き換え（`/` 区切りの形を含む）、taskkill の絶対パス |
| `test_metrics.py` | 容量はリンクとジャンクションをたどらない（Windows の `os.walk` はジャンクションの中に入るので自分で除く）、使い捨ての target の削除はジャンクションの先を消さず、読み取り専用のファイルも消す、`Cargo.lock` のパッケージの数 |
| `test_environ.py` | 消す環境変数と残す環境変数、ツールの場所（`PATHEXT`、相対パスと空の項目を飛ばす、大文字と小文字を区別しない `Path`、見つからないとき） |
| `test_baseline.py` | 同梱の `baseline.toml` が読める（4,643 件、評価器のチェックアウトの中のファイル）、テスト名の一覧の LF と CRLF、各誤り（知らないキー、型、`G8` の既知の失敗、`known_errors` のキーの形、パターン、一覧の空・重複・空行・BOM、`..` で外に出るパス） |
| `test_workspace.py` | 候補の検証（正しい linked worktree は通る。別のリポジトリ、メインの作業ツリー、`.git` がディレクトリ、`.git` の書き換え、逆参照の不一致、守る対象との重なりはエラー）、`find_git_dirs`、G8 のスナップショットと比較（新しいファイル、既存の変更の再変更、元に戻した変更、更新時刻だけの変化、分類、`.git` の書き換え、UTF-8 以外の名前、新しい `.gitignore` で隠したファイル、無視されたファイルの書き換え、読めないファイルは常に変更） |
| `test_evaluate.py` | 偽のツールで一連の評価: 全部合格、各ゲートの不合格（テスト名の不足、テストの失敗、要約の行の無いテストのバイナリ、clippy、G4 の 0 件・無視だけ・要約の行なし・`--nocapture` の形・2 件、G5 の件数の増加と新しいエラーコード・終了コード 1 でエラー行なし・要約の行なし・要約の件数の不一致・コードの無いエラー、G6、G7、G8 の想定外の変更・`info/exclude`・`skip-worktree`・`commondir` の書き換え）、G5 の件数の減少は合格で改善として記録、G1 の不合格で G5・G6 が `skipped`、ツールが無いと `error`、時間切れ、既知の失敗は実行せず `unverified_gates` に入る、`--gate` の選択と G1 の自動追加、子プロセスに資格情報と `GIT_DIR` などを渡さない（`build_env_vars` に消したものが並ばない）、`reason` の中のパスも伏せる、指標（クリーンビルドの target を消す・中断されても消す、再ビルド、容量、クレート数、テストのバイナリ、target が新しいか）、result.json の形とパスの置き換え、カレントディレクトリやツールが候補などの中にあるとエラー |
| `test_trust_boundary.py` | 候補に `loop/src/dele/...`、`dele/`、`sitecustomize.py`、標準ライブラリと同じ名前のモジュール（`json.py` など）と、件数を減らした基準のテスト名の一覧を置いても、評価器はそれを読まない（G3 は評価器側の一覧で不足を検出し、候補の中の目印のファイルは作られず、`sys.modules` に候補の中のファイルが無い）。コンソールスクリプト `dele` をカレントが候補の中で起動しても（`--version` と `config show`）候補のものを読まない。対照実験: `python -m dele` では読む。評価を最後まで流すのは同じプロセスで、偽のツールを渡して行う |
| `test_cli.py` | `eval --help`、必須の引数、パスの誤り（重なり、`--out` が空でない、`--target-dir` がファイル）で終了コード 2、偽のツールで終了コード 0・1・3、`Ctrl+C`（`prepare` と `evaluate` の最中）で終了コード 130 と結果を書かないこと、要約と `--json` の出力。v0.1.0 のテストのバージョンを 0.2.0 に、`config show` のキーに `git_dirs` を足す |
| `test_config.py` | 状態の置き場が git ディレクトリ（ファイルの `.git` の先）や共通の git ディレクトリと重なるとエラー、`load_config` でチェックアウトが見つからないとエラー |
| `test_paths.py` | `find_git_dirs`（通常のチェックアウト、`.git` が無い、linked worktree、`commondir` が無い、相対の `commondir`、形の誤り: `gitdir:` が無い・空・2 行・UTF-8 でない）、`is_within` |

CLI のテストで偽のツールを使うときは、`main()` に評価の文脈（ツール、環境変数、評価器のチェックアウト、基準）を引数で渡す（プロセスの中で呼ぶ）。
本物のツールに差し替える口を環境変数などで外に開けることはしない（Worker が評価器の動きを変えられる口になるため）。

---

## 完了条件

ロードマップの完了条件「基準コミットを評価して、ベースライン計測と同じ合否・同じテスト名の集合を再現する」は、G4 と G8 について次のように読み替える
（2026-12-09 の記録のほうが誤っていた、または既知の問題として分類済みのため）。**この読み替えは人の承認を要する**（完了報告で確認を求め、承認の日付を tasks.md に記録する）。

| ゲート | 2026-12-09 の記録 | 訂正後の読み | v0.2.0 で期待する結果 |
|---|---|---|---|
| G1〜G3、G5〜G7 | 合格 | 同じ | `pass` |
| G4 | 合格 0.9 秒 | 当たった 4 件がすべて無視され、0 件の実行だった。つまり未検証（背景） | `known_failure`（`unverified_gates` に入る） |
| G8 | 既知の問題あり（`crates/favnir-wasm/Cargo.lock`） | ADR-003 §4 で既知の問題に分類済み | `pass`（変更は既知の生成ファイルと既知の問題だけ） |

基準コミットは、2026-12-09 の計測の `599f477`（コードは v110.0.0）ではなく、favnir v110.0.1 の `9f319ac` にした
（ユーザーの判断。2026-12-11。決定済みで、承認を求める範囲には入れない）。
`599f477` の評価で、favnir のテストが並列実行で競合してときどき落ちることが分かり（計測記録 §4）、favnir 側で直したため。
`fav/` の中での `599f477` との違いは `fav/src/driver.rs` だけ（テストの直しと、振る舞いを変えない関数の分割 `_at`）で、テスト名の集合（4,643 件）は同じ。
ベースライン計測（2026-12-09）の合否とテスト名の集合は、そのまま比べる相手に使う。
これに合わせて、`loop/` と `docs/dele/` 以外に差分が無いことを確かめる検証コマンドの `BASE` も `9f319ac` に移した（同じくユーザーの判断の帰結で、承認を求める範囲には入れない）。

ロードマップの「G1〜G8 を個別に実行できる」も、G4 だけは既知の失敗を外すまで実行しない（`--gate G4` は `known_failure` を返す）。
G4 のゲートの関数は、本物の cargo で一度は動かす（下の手作業の確認）。

人の承認を求める範囲は、上の表に加えて次の 2 つ（どちらもロードマップや ADR の決めたことからずれる）。

- ロードマップ v0.2.0 の成果物「評価器は基準コミットに固定した別のチェックアウトから実行する」のうち、固定そのものを v0.6.0 に送る（決めること 2 の 6）
- 判定が `pass` でも G4 は確かめていない（`unverified_gates`）。ADR-003 §1 の「必須ゲートを全部通ったら完了」から、G4 の分だけずれる（決めること 4）

承認を求めるのは完了報告（T11）。承認の前に tasks.md を COMPLETE にし、ロードマップと README には「完了（読み替えは人の承認待ち）」と書く。
承認されたら、日付を tasks.md の記録に書き、ロードマップと README の「承認待ち」を外す。
退けられたら、tasks.md の状態を「実装中」に、ロードマップの v0.2.0 を「進行中」に戻し、退けられた点（たとえば G4 を実行する形にする）を
spec に書き直して spec-reviewer にかけ、T9 から評価し直す。ADR-003 の G4 の改訂も、同じ判断に合わせて直す。

- [x] 基準コミット（`9f319ac`。favnir v110.0.1）の linked worktree を `dele eval --clean-builds 3 --rebuilds 3` で評価し、次のとおりになる
  - G1、G2、G3、G5、G6、G7 が `pass`
  - G4 が `known_failure`（実行しない）。`unverified_gates` が `["G4"]`
  - G8 が `pass`。変更は既知の生成ファイル（`fav/tmp/**`。2026-12-09 は `gen_order_test.csv` と `.parquet`）と既知の問題（`crates/favnir-wasm/Cargo.lock`）だけ。git のメタデータの変化なし
  - 判定が `pass`、`complete` が `true`、終了コード 0
  - テスト名の集合が基準の一覧と完全に一致する（4,643 件、不足 0、追加 0）。合格の合計 5,242、失敗 0、無視 95（ベースライン計測と同じ）。テストのバイナリ 5 個、要約の行 5 行
  - G5 の既定経路の E0024 が 13 件で、要約の行も 13 件
  - 候補の中に `fav/target/` と `crates/favnir-wasm/target/` が作られない
  - 指標がすべて記録される（クリーンビルド 3 回、再ビルド 3 回、target の容量、テスト時間、テストのバイナリの大きさ、クレート数 645、`fav.exe` の大きさ）
- [x] G4 のゲートの関数を、本物の cargo で動かす（手作業。使い捨てのスクリプトで、テスト名だけを差し替える。CLI には差し替えの口を出さない）
  - 短時間で終わる無視されていないテスト（`driver::v110000_tests::cargo_toml_version_is_110_0_0`）で `pass`
  - `#[ignore]` が付いていて失敗するテスト（`driver::v160000_tests::version_is_16_0_0`、`--include-ignored` で実行される）で `fail`
  - 当たらない名前で `fail`（0 件の実行）
- [x] 評価器を候補の作業ツリーから読み込まないことを、テストで確かめる（§10 の `test_trust_boundary.py`。コンソールスクリプトの経路と、`python -m` の対照実験を含む）
- [x] `uv run basedpyright` の終了コードが 0
- [x] `uv run pytest` と `uv run python -X warn_default_encoding -m pytest` が、失敗 0 件、skip 0 件（Windows）
- [x] `uv sync --locked` が通る。実行時の依存は 0 件のまま
- [x] `loop/` と `docs/dele/` 以外に差分が無い（`.claude/settings.local.json` を除く）
- [x] 完了確認の結果の JSON（`paths` を伏せたもの）と計測記録を `docs/dele/measurements/` に置く。G4 の確認に使った監視のスクリプトを `docs/dele/measurements/scripts/` に置く
- [x] ADR-003（G4、信頼境界、既知の失敗、保護パスの追記、環境変数）、ベースライン計測の訂正の注記、ロードマップ（G4 の例外の注記、後のバージョンへの送り）、DELE の README、`loop/README.md`、`loop/CHANGELOG.md` を更新する
- [x] 上の完了条件の読み替えと「人への提案」を完了報告に書く

完了確認の結果が基準と食い違ったとき（テスト名の差、落ちたテスト、件数の差など）は、次の順に扱う。
辻褄を合わせるために、人の判断なしに `baseline.toml`、基準のテスト名の一覧、ゲートの条件を変えない。

1. 差分（`g3-missing.txt`、`g3-added.txt`、落ちたテストのログ）を出す
2. 原因が環境（target の場所、環境変数、ツールのバージョン）か評価器かを分ける
3. 計測記録に残し、評価器の誤りなら直して評価し直す。基準の側の問題なら人に判断を求める

---

## 検証コマンド

```bash
BASE=9f319ac677a9ea53a168f9972d7a78571986d230      # favnir v110.0.1。v0.2.0 はこの上に積む（T0 の 8cafe3e から 2026-12-11 に変えた）。PowerShell では $BASE = '...'
cd loop
uv sync --locked
uv run dele --version                                # dele 0.2.0
uv run basedpyright
uv run pytest
uv run python -X warn_default_encoding -m pytest
cd ..
git ls-files -co --exclude-standard -- loop
git status --porcelain --untracked-files=all -- . ":(exclude)loop" ":(exclude)docs/dele" ":(exclude).claude/settings.local.json"
git diff --exit-code --stat "$BASE" -- . ":(exclude)loop" ":(exclude)docs/dele" ":(exclude).claude/settings.local.json"
```

完了確認の評価（Git Bash。`$W` は作業用の場所。リポジトリの外。カレントディレクトリはリポジトリのルート）:

```bash
W="$(cygpath -w "$LOCALAPPDATA/dele-v020")"
which openssl                                        # favnir のテスト（snowflake_jwt_well_formed）が起動する。PATH に無いと G3 が落ちる
git -c core.autocrlf=false worktree add --detach "$W\wt" 9f319ac677a9ea53a168f9972d7a78571986d230
uv run --locked --project loop dele eval --candidate "$W\wt" --target-dir "$W\target" --out "$W\out-3" --clean-builds 3 --rebuilds 3
# G4 の関数の手作業の確認（target を使い回すので数分。ケースごとに新しい --out）
uv run --locked --project loop python docs/dele/measurements/scripts/g4_gate_check.py "$W\wt" "$W\target" "$W\out-g4"
# 作業用の場所は、コードレビューが終わるまで残す（直して評価し直すときに target を使い回すため）
# 評価し直すときは、worktree を同じパスで作り直してから（前の評価で書き換わった fav/tmp と Cargo.lock を戻すため。
# 同じパスなら cargo の指紋は変わらない）、新しい --out で評価する。指標は target_fresh の実行の値を基準にする（§4）
git worktree remove --force "$W\wt"
git -c core.autocrlf=false worktree add --detach "$W\wt" 9f319ac677a9ea53a168f9972d7a78571986d230
uv run --locked --project loop dele eval --candidate "$W\wt" --target-dir "$W\target" --out "$W\out-4"
# 最後に
git worktree remove --force "$W\wt"
rm -rf "$W"
git worktree list                                    # 1 行だけ
```

- `core.autocrlf=false` で worktree を作る。この環境では Git for Windows のシステムの設定が `core.autocrlf=true` で、
  そのまま `git worktree add` すると作業ツリーのファイルが CRLF になり、`fav fmt --check` が「would reformat」で落ちる（G6）。
  リポジトリの中身は LF で、人のチェックアウト（2026-12-09 の計測の対象）と CI（Linux）も LF
- Git Bash から起動する（2026-12-09 の計測と同じ）。PowerShell の `PATH` には Git の `mingw64\bin` が無く、`openssl` が見つからない
- 1 回目の評価（2026-12-10、`out-1`）は、この 2 つを守らずに実行して G3 と G6 が落ちた。経緯と原因は計測記録に書く
- 2 回目の評価（2026-12-11、`out-2`）は `599f477` を評価し、favnir のテストの並列実行の競合で G3 だけが落ちた。
  favnir v110.0.1 で直し、基準コミットを `9f319ac` に取り直して、`out-3` から評価し直した（計測記録 §4）

評価器のチェックアウトは v0.2.0 をコミットする前なので、結果の `evaluator.dirty` は空にならない（`loop/` の未コミットの変更が並ぶ）。
計測記録には、評価に使った評価器の状態（未コミットの変更のある `exp/dele`）を書く。

---

## 着手前の注意

- 完了確認の評価は 30〜40 分かかる見込み（クリーンビルド 3 回で約 14 分、G1 のフルビルド約 4.5 分、clippy とテストのビルド、テスト約 1.5 分、
  WASM の初回のリリースビルド、再ビルド 3 回）。ディスクは、共有の target 約 8 GB と WASM 用 0.2 GB に加え、
  クリーンビルドの計測の間だけ約 5.6 GB を使う（計測の直後に消すので、同時に使うのは最大で約 14 GB）。worktree は約 34 MB。
  2026-12-10 の C: の空きは約 75 GB（ADR-004 の `T_start` 30 GB を満たす）
- 評価の前に、両方の Ollama（11435 と WSL の 11434）がモデルを読み込んでいないことを `/api/ps` で確かめる（読むだけ。止めたり消したりはしない）
- 評価の環境: `openssl` が `PATH` にあること、worktree を `core.autocrlf=false` で作ること（検証コマンドの注記）。
  favnir のテストが並列実行で競合してときどき落ちる問題（`driver::v9120_tests` の 2 件など。2026-12-11 の確認で、本体のテストのバイナリを
  並列で 10 回実行して 6 回）は、favnir v110.0.1 で直した（人への提案 8）。直した後は、フルのテストを並列で 20 回実行して 20 回とも合格した。
  それでも完了確認でテストが落ちたときは、worktree を作り直してもう 1 回だけ評価し直し、両方の結果を記録する。続けて落ちたら人に判断を求める。
  評価の間は、同じマシンで別の `cargo test` を走らせない（固定の名前の一時ファイルを使うテストが残っていて、同時に走ると衝突する）
  （人の判断なしに、基準やゲートの条件を変えない）
- G4 を手で実行しない（メモリを使い果たす）。確かめるときは、メモリの監視を付ける（2026-12-10 の確認では 40 GB で止めた）
- `git worktree add` はリポジトリの `.git/worktrees/` に記録を足す。確認の後で `git worktree remove` で消し、`git worktree list` で残っていないことを確かめる
- テストの一時ディレクトリに作るリポジトリでは、開発者の git の設定（フックなど）に左右されないよう、`GIT_CONFIG_GLOBAL` と `GIT_CONFIG_NOSYSTEM` で隔離する
- 完了記録やリポジトリに置く JSON では、ユーザー名を含む絶対パスを伏せる
- G7（wasm-pack）は、ネットワークと固定されていない `crates/favnir-wasm/Cargo.lock` に依存する。環境の問題が `fail` に見えることがある

---

## スコープ外

- 事前検査（v0.3.0）、状態ストア（v0.4.0）、worktree の作成と削除（v0.5.0）、制御ループ（v0.6.0）
- 子プロセスのメモリの上限と、資源の事前確認・停止条件（v0.7.0）。G4 を必須に戻すのはこの後
- ブートストラップ（I-1）の修正、INVARIANTS.md と CI の G4 のコマンドの修正（favnir 側の作業。人に提案する）
- 指標の比較（損失の計算）と人向けレポート（v0.6.0）
- OS による候補の隔離

## 後のバージョンで扱う境界（メモ）

- 候補のコードは評価器と同じ権限で動く（決めること 2 の「守れないもの」）。v0.3.0 で `build.rs` の追加・変更の扱いを決める。無人で回す前に OS の分離を ADR で扱う
- 基準のテスト名の一覧（`docs/dele/measurements/data/**`）を v0.3.0 の保護パスに加える
- **実行されていないのに合格**の残り（v0.3.0）:
  - G3: テストに `#[ignore]` を足しても、`--list` の名前の集合は変わらない。`cargo test -- --list --ignored` で無視されたテストの名前の集合を取り、
    基準（v0.3.0 で基準コミットから作る）と比べて、新しく無視されたものを不合格にする。`cfg_attr` やマクロで足した場合は diff の事前検査で見落とし得るので、評価器の側で比べる
  - G6: `.fav` のテスト（基準で計 81 件）を消しても `fav test` は終了コード 0。ファイルごとのテスト名の集合を基準と比べる
- **メモリを使い果たす危険は G4 に限らない**: 候補が `bootstrap_*` の `#[ignore]` を外すと、G3 がメモリの上限なしにそのテストを実行する
  （Worker が I-1 を直そうとして取りそうな手）。v0.6.0 で実際に候補を評価するほうが、v0.7.0 のメモリの上限より先に来る。
  v0.3.0 でこの変更を人の判断ゲートに回すか、メモリの上限（ジョブオブジェクト）を v0.6.0 より前に前倒しするかを、人に決めてもらう（人への提案）。
  （2026-12-15 追記: ユーザーの判断で、人の判断ゲートに回す）
- Windows でプロセスツリーを確実に止める（ジョブオブジェクト）のは、メモリの上限と合わせて v0.7.0
- 候補に `rust-toolchain.toml` があると、rustup がツールチェーンを自動で取得する（ネットワークとディスクを使う）。v0.3.0 の事前検査で扱う
  （2026-12-15 追記: ユーザーの判断で、`rust-toolchain.toml` の追加・変更は却下、`build.rs` の追加・変更は人の判断ゲート）
- 共有の target は、worktree のパスが変わるたびに favnir 本体の生成物が増える（cargo の指紋に絶対パスが入るため）。上限と `cargo clean` は v0.7.0（ADR-004 §2）
- worktree を作るとき（v0.5.0）は `core.autocrlf=false` にする（Windows で CRLF になると G6 の `fav fmt --check` が落ちる）
- 評価の環境の事前確認（v0.7.0）に、favnir のテストが起動する外部のツール（`openssl`）を加える。いまは無いと G3 の `fail` になり、候補の問題に見える
- ときどき落ちるテストの扱い（2026-12-11 に見つけた favnir の競合は v110.0.1 で直したが、環境変数を書き換えるテストなどが残る。人への提案 8）。
  落ちたテストだけを評価し直すか、基準に「不安定なテスト」の一覧を持たせるか。
  候補を実際に評価する v0.6.0 の前に人が決める（人への提案）
- 指標を比べる閾値（v0.6.0 のレポートの「指標の変化」）は、評価ごとのぶれを見て決める。完了確認の 2 回目と 3 回目では、`fav/` の違いがテストの直しだけなのに、
  クリーンビルドの中央値が 22%、再ビルドの中央値が 54% 違った（計測記録 §5）
- favnir のテストには固定の名前の一時ファイルを使うものが残る（favnir v110.0.1 の spec のスコープ外）ので、2 つの評価を同時に走らせると衝突する。
  評価ごとに一時ディレクトリ（`TMP`、`TEMP`）を分けるか、評価を同時に走らせない決まりにする（v0.6.0。いまは運用の注意として README に書いた）
- v0.2.0 のコードレビュー（2026-12-11）の指摘のうち、後に送ったもの（tasks.md の記録。ロードマップの各版の持ち越し）:
  - v0.3.0 の最初: G5・G6 が共有の target に残った古い `fav.exe` で合格し得る（MED）、想定外の例外の終了コード、
    `known_failure` の後の `skipped`、G3 の読み取りの境界、G8 の許す範囲の広さ、振る舞いのテストの不足。
    （2026-12-15 追記: ユーザーの判断で、v0.3.0 とは別に v0.2.1 で直す。[v0.2.1 の spec](../v0.2.1/spec.md)）
  - v0.6.0: G8 が、同じ大きさで書き換えて mtime を戻したファイルを見落とす（§6 の限界）
  - v0.7.0: 環境変数を許す一覧の方式に移る、`.bat`・`.cmd` のツールを拒む
- テストが書き換える `fav/tmp/**` は候補の作業ツリーに残る。候補の変更を取り出すとき（v0.5.0、v0.6.0）は、作業ツリーの差分ではなく Worker のパッチを使う
- 評価器のチェックアウトの基準コミットへの固定（v0.6.0。ロードマップ v0.2.0 の成果物の一部を送る）
- 既知の失敗に「見直しの時期」を持たせる（`baseline.toml` の形を変える）。v0.2.0 では理由の文に書くだけにする。
  無視されたテストの名前の集合を基準に足すときに `baseline.toml` の形を変えるので、同じ v0.3.0 で入れる

## 人への提案（完了報告で伝える。多くは favnir 側の作業。7 と、8 の最後の項目は DELE 側で決めること）

1. INVARIANTS.md の I-1 のコマンドを、本命のテストを実際に実行する形
   （`cargo test --locked --bin fav -- --include-ignored --exact driver::self_tests::bootstrap_full_self_hosting --test-threads=1`）に直す。
   あわせて、I-1 が現状は破れていること（Stage 2 でメモリを使い果たす）を INVARIANTS.md に明記するか決める（ADR-003 で I-2 に書いた扱いと同じ）
2. CI で G4 を、メモリの上限を付けて実行するか決める（いまは CI でも実行されていない）
3. Stage 2 のメモリが、際限なく増えるのか、どこかで収まるのかを調べる（上限を付けて 1 回走らせる）
4. `#[ignore]` が付いた兄弟の 3 件（`bootstrap_full_self_hosting_on_*`）も、同じく実行されていない
5. favnir のロードマップ（v110.1〜v111.0）は「既知の失敗を除く」としているので、コンパイラの中核に触れる v110.6.0（二重コンパイルの解消）を含め、
   v110.x は I-1 を確かめないまま進むことになる。v110.1.0 の前に I-1 を直すかを決める（v110.0.1 は I-1 を確かめずに入れた。ブートストラップの経路には触れていない）
6. favnir のロードマップの基準値（テスト用バイナリ 319 MB など）を、v0.2.0 の完了確認の値（計測記録 §5、3 回目）で更新するか決める。
   比べる値の定義が違うことに注意: ロードマップの 319 MB は本体のテストのバイナリ（`fav-*.exe`）1 ファイル、評価器の `test_binary_bytes` は 4 ファイルの合計（510.1 MB）
7. 上の「メモリを使い果たす危険は G4 に限らない」の選択（2026-12-15 追記: ユーザーの判断で、`bootstrap_*` の `#[ignore]` を外す変更を v0.3.0 の人の判断ゲートに回す）
8. favnir のテストが並列実行で競合し、ときどき落ちていた（本体のテストのバイナリを並列で 10 回実行して 6 回）。
   原因は、`driver::v9120_tests` の 2 件が同じ一時ファイルを書くことと、9 件のテストがプロセスのカレントディレクトリを変えること
   （相対パスで読むほかのテストが落ちる）。同じ種類の競合として、`driver::v12600_tests` の 2 件が環境変数 `PGSSLMODE` を書き換えていた。
   ユーザーの判断（2026-12-11）で favnir v110.0.1 で直し、基準コミットをそのコミットに取り直した
   （[v110.0.1 の spec](../../../../versions/v110-v115/v110.0.1/spec.md)）。残る危険と決めてほしいこと:
   - ほかのテストも環境変数を書き換えている（`fav/src` に約 45 箇所）。同じ変数を読むテストと並列に走ると落ち得る。
     Linux では、ほかのスレッドが環境変数を読んでいる間に書き換えるのは未定義動作になり得る
   - 固定の名前の一時ファイルを使うテストがほかにも残っている（テストごとに名前は違うので、1 回の `cargo test` の中では競合しない）。
     ただし `cargo test` を 2 つ同時に走らせると衝突する。評価器で評価する間に、同じマシンで別の `cargo test` を走らせない
   - 同じ問題を作らない決まり（テストで `set_current_dir` を使わない、一時ファイルは `tempfile` で作る、同じ環境変数を触るテストは同じ `Mutex` で排他する）は、
     favnir v110.8.0 で記録する予定。CI で検出する手立て（lint など）を入れるか
   - ときどき落ちるテストを評価でどう扱うか（上の「後のバージョン」。v0.6.0）
9. `backend::vm::v10200_tests::snowflake_jwt_well_formed` は外部の `openssl` を起動し、`PATH` に無いと panic する。
   前提として書くか、無いときに飛ばすか、Rust の中で済ませるかを決める
10. Windows の `core.autocrlf=true` で取り出すと `.fav` が CRLF になり、`fav fmt --check` が落ちる。
   `.gitattributes` で `.fav` を LF に固定するか、`fav fmt --check` が改行の違いを無視するかを決める
11. favnir v110.0.1（`9f319ac`。CHANGELOG と `versions/current.md` を含む）は `exp/dele` にだけあり、master には無い。
   master に取り込む時期と方法（実験のブランチを master に戻すときにまとめるか、v110.0.1 だけを先に取り込むか）を決める

---

## 変更するファイル

| 種別 | ファイル |
|---|---|
| 新規 | `loop/src/dele/errors.py`、`loop/src/dele/paths.py`、`loop/src/dele/evaluator/` 以下、`loop/tests/fakes/` 以下、`loop/tests/support.py`、`loop/tests/test_*.py`（§10） |
| 更新 | `loop/src/dele/config.py`、`loop/src/dele/cli.py`、`loop/pyproject.toml`（バージョン）、`loop/uv.lock`、`loop/tests/conftest.py`、`loop/tests/test_cli.py`、`loop/tests/test_config.py` |
| 更新 | `loop/README.md`（`dele eval`、起動方法の注意）、`loop/CHANGELOG.md` |
| 更新 | `docs/dele/adr/003-evaluator-trust-boundary.md`（G4、信頼境界、既知の失敗、保護パス） |
| 更新 | `docs/dele/measurements/2026-12-09-baseline.md`（G4 の訂正の注記） |
| 新規 | `docs/dele/measurements/2026-12-10-evaluator-baseline.md`、`docs/dele/measurements/data/` の `2026-12-10-evaluator-run1.json`・`2026-12-11-evaluator-run2.json`・`2026-12-11-evaluator-baseline.json`・`2026-12-11-g4-gate-check.txt`、`docs/dele/measurements/scripts/` の `watch_g4.ps1`・`g4_gate_check.py` |
| 更新 | `docs/dele/roadmap/roadmap-dele-v0.1-v1.0.md`、`docs/dele/README.md` |
| 更新 | `docs/dele/versions/v0.2.0/tasks.md`（完了の記録） |
