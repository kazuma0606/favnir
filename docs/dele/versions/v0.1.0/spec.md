# DELE v0.1.0 — `loop/` の骨組み

**前提**: ロードマップ承認（2026-12-10）、ベースライン計測済み（[2026-12-09](../../measurements/2026-12-09-baseline.md)）
**対象マイルストーン**: DELE v1.0.0 — Walking Skeleton
**依存関係**: なし
**ブランチ**: `exp/dele`
**ロードマップ**: [roadmap-dele-v0.1-v1.0.md](../../roadmap/roadmap-dele-v0.1-v1.0.md) の v0.1.0

---

## 背景

ADR-001 で、ループ基盤は `loop/` に Python で書き、uv で管理すると決めた。まだコードは無い。
このバージョンでは、後のすべてのバージョンが載る土台を作る。パッケージ、コマンドの入口、型チェック、テスト、文字コード、状態の置き場の設定。

2026-12-09 の作業から、土台の段階で入れておくべきことが 2 つ分かっている。

1. **文字コード**: 日本語版 Windows の既定（cp932）のままモデルの出力を表示して、`UnicodeEncodeError` で落ちた。
2. **状態の置き場**: Worker はリポジトリを書き換えるので、ループの状態をリポジトリの中に置くと Worker が状態を壊せてしまう（ADR-001）。

---

## 決めること 1: Python のバージョン → 3.14

ADR-001 は「後で比較する Durable Execution の SDK の対応状況を見て決める」としていた。2026-12-10 に PyPI で確認した。

| 項目 | 3.12 | 3.14 |
|---|---|---|
| 手元 | 3.12.12（uv 管理） | 3.14.3（Python install manager。`WindowsApps` の下ではない） |
| temporalio 1.38.0（`requires_python >=3.11`） | 対応 | 対応。Windows 用の wheel だけで依存の先まで解決できる |
| dbos 3.7.0（`requires_python >=3.10`） | 対応 | 対応。Windows 用の wheel だけで依存の先まで解決できる |
| pytest 9.2.0 | 対応 | 対応 |
| 保守の終了 | 2028-10 | 2030-10 |

wheel の確認: `uv pip compile --python-version 3.14 --python-platform x86_64-pc-windows-msvc --only-binary :all:`（インストールはしない）。

**決定: 3.14**（`requires-python = ">=3.14,<3.15"`、`.python-version` は `3.14`）。
SDK はどちらも 3.14 に対応しているので、ADR-001 の基準では 3.12 を選ぶ理由がない。保守期間は 3.14 の方が 2 年長い。
`.python-version` はマイナー版までしか固定しないので、実際に使ったパッチ版は `config show` の `python` に出し、完了記録に残す。

3.14 で注意すること:

- UTF-8 モードを既定にする PEP 686 は 3.15 から。3.14 でも UTF-8 は自分で強制する（§5）
- argparse の既定の `prog` が起動方法を反映するようになった（`python -m dele` で起動すると `dele` にならない）。`prog="dele"` を明示する
- argparse のヘルプに色付けが入った。出力を決定的にするため `color=False` にする

## 決めること 2: 型チェッカー → basedpyright

ロードマップは「pyright」と書いていた。pyright の PyPI パッケージは、初回の実行時に Node.js で npm から本体を取得する。
この取得は uv.lock の外で起き、Node.js も必要になる。

| 項目 | pyright（PyPI） | basedpyright |
|---|---|---|
| 本体 | 初回の実行時に npm から取得 | wheel に同梱（13.7 MB） |
| Node.js | 手元のものを使うか、nodeenv で取得 | `nodejs-wheel-binaries` の wheel に同梱 |
| uv.lock による固定 | PyPI のラッパーだけ | 全部 |
| 実行時のネットワーク | 要る（初回） | 要らない |

**決定: basedpyright 1.40.2**（pyright の fork。strict の検査は pyright と同じ系統）。
ADR-001 の「依存と Python のバージョンを `uv.lock` で固定する」に沿い、後でネットワークの無い Worker の環境で動かすときにも困らないため。
コマンドは `uv run basedpyright`。ロードマップの記述は T7 で直す。

---

## 実装内容

### 1. ディレクトリ構成

```
loop/
  pyproject.toml        パッケージ定義、依存、basedpyright・pytest・uv の設定
  uv.lock               依存の固定（コミットする）
  .python-version       3.14（コミットする）
  .gitignore            .venv/、__pycache__/
  README.md             使い方（短く）
  CHANGELOG.md          DELE のバージョン履歴（favnir のルートの CHANGELOG.md とは別）
  src/dele/
    __init__.py         __version__（パッケージのメタデータから読む）
    __main__.py         python -m dele の入口
    cli.py              コマンドの入口（argparse）
    config.py           設定の読み込み（状態の置き場）
    textio.py           UTF-8 の強制、子プロセス用の環境変数
  tests/
    conftest.py         子プロセスのテスト用の補助（環境変数の組み立て）
    test_cli.py
    test_config.py
    test_textio.py
```

### 2. `pyproject.toml`

```toml
[project]
name = "dele"
version = "0.1.0"
requires-python = ">=3.14,<3.15"
dependencies = []                  # 本体は標準ライブラリだけ

[project.scripts]
dele = "dele.cli:main"

[dependency-groups]
dev = ["pytest>=9.2,<10", "basedpyright==1.40.2"]

[build-system]
requires = ["uv_build>=0.10.4,<0.11"]
build-backend = "uv_build"

[tool.uv]
python-downloads = "never"         # 3.14 が見つからないときに uv が Python を勝手に取得しない

[tool.basedpyright]
include = ["src", "tests"]
pythonVersion = "3.14"
typeCheckingMode = "strict"
failOnWarnings = true              # strict では既定が false。警告も終了コードで失敗にする
venvPath = "."
venv = ".venv"

[tool.pytest.ini_options]
testpaths = ["tests"]
strict = true                      # --strict-markers、--strict-config、strict_xfail、strict_parametrization_ids（pytest 9）
addopts = ["--import-mode=importlib", "-p", "no:cacheprovider"]
filterwarnings = ["error"]
```

- 本体の実行時の依存は 0 件にする（ロードマップ「本体は標準ライブラリ中心」）。テストで確かめる
- `-p no:cacheprovider` で `.pytest_cache/` を作らない（ローカルに残すものを減らす。ADR-004）
- 警告はすべてエラーにする（`ResourceWarning` も含む。子プロセスは `subprocess.run` で起動し、待たずに放置しない）

### 3. コマンド

```
dele --help
dele --version                         → dele 0.1.0
dele [--state-dir PATH] [--config PATH] config show [--json]
```

| 項目 | 内容 |
|---|---|
| `prog` | `dele` に固定する（起動方法によらない） |
| サブコマンドなし | ヘルプを表示して終了コード 0。設定は読まない（`--config` が壊れていても 0） |
| `config` だけ | `config` のヘルプを表示して終了コード 0。設定は読まない |
| `config show` | 有効な設定と、それぞれの値の出どころを表示する。**状態の置き場は作らない**（表示だけ） |
| `config show --json` | 同じ内容を JSON で出す |
| 終了コード | 0 = 成功。2 = 使い方の誤り（argparse の既定の出力 `usage: ...` と `dele: error: ...`）、または設定の誤り |
| 設定の誤りの出力 | 標準エラーに `dele: エラー: <理由>`（日本語。argparse の使い方の誤りの出力は変えない） |

`--state-dir` と `--config` は、サブコマンドより前に書く全体のオプションにする（後のバージョンのサブコマンドでも同じ設定を使うため）。

`config show` の出力:

| キー | 値 |
|---|---|
| `version` | `dele` のバージョン（`0.1.0`） |
| `python` | `platform.python_version()`（例: `3.14.3`） |
| `state_dir` | 正規化した絶対パス |
| `state_dir_source` | `cli`、`env`、`file`、`default` のどれか |
| `config_file` | 正規化した絶対パス。指定が無ければ JSON では `null`、テキストでは `(なし)` |
| `repo_root` | 正規化した絶対パス。見つからなければ JSON では `null`、テキストでは `(なし)` |

テキストは 1 行に 1 キーで `キー: 値`。JSON は `ensure_ascii=False`、インデント 2。パスの文字列の形（区切り文字など）は OS の表記に従う。テストでは `Path` に戻して比べる。

### 4. 設定と状態の置き場

ループの**実行時の状態**（後のバージョンで置く SQLite、作業ツリー、成果物の一時置き場）の場所を決める。

優先順位（上が強い）:

| 順位 | 指定方法 | 相対パスの基準 | `state_dir_source` |
|---|---|---|---|
| 1 | `--state-dir PATH` | カレントディレクトリ | `cli` |
| 2 | 環境変数 `DELE_STATE_DIR`（空文字は未設定とみなす） | カレントディレクトリ | `env` |
| 3 | `--config PATH` の TOML の `[paths] state_dir` | 設定ファイルのあるディレクトリ | `file` |
| 4 | 既定値 | — | `default` |

既定値:

| OS | 既定値 |
|---|---|
| Windows | `%LOCALAPPDATA%\dele`。`LOCALAPPDATA` が無い、空、相対パスならエラー |
| その他 | `$XDG_STATE_HOME/dele`。`XDG_STATE_HOME` が無い、空、相対パスなら `~/.local/state/dele` |

既定値は、上位の指定が無いときだけ計算する（`LOCALAPPDATA` が無くても、`--state-dir` などがあればエラーにしない）。
ホームディレクトリも、`~` を展開するときと Windows 以外の既定値を計算するときだけ取得する。取得できなければ設定の誤りにする。

**指定されたものは、上書きされるものも含めてすべて検証する**（`--state-dir` があっても、`DELE_STATE_DIR` と設定ファイルの値の誤りや重なりはエラーにする）。

設定ファイルの形式:

```toml
[paths]
state_dir = "D:/dele-state"
```

設定ファイルの規則:

- 上書きされる場合も必ず読んで検証する（誤りを隠さない）
- UTF-8（BOM なし）で読む。BOM 付きなら「BOM なしの UTF-8 で保存してください」というエラーにする
- 空のファイルや、`[paths]` や `state_dir` が無いファイルは正しい（設定ファイルからは何も決めない）
- 知らないキー（表・キーとも）はエラーにする（綴りの誤りを見逃さない）
- `paths` が表でない、`state_dir` が文字列でない、空文字ならエラー
- 読めない場合（無い、ディレクトリ、権限が無いなどの `OSError`）、UTF-8 として読めない場合、TOML として読めない場合、入れ子が深すぎる場合（`RecursionError`）、1 MiB を超える場合は、どれも設定の誤り（終了コード 2）にする
- 知らないキーの名前は `repr()` でエスケープしてから表示する（制御文字を端末に流し込ませない）

パスの規則:

- `--state-dir ""` はエラー
- 制御文字（U+0000〜U+001F、U+007F）、UTF-8 で表せない文字（ペアになっていないサロゲート）、環境変数の形（`%NAME%`、`$NAME`、`${NAME}`。展開はしない）を含むパスはエラー
- 末尾が空白か「.」の部品（`.` と `..` を除く）はエラー（Win32 では落とされ、別の場所を指してしまう）
- Windows のドライブ相対（`C:foo`）とルート相対（`\foo`）はエラー（どこを指すかがプロセスの状態で変わる）
- `~` と `~/...`（`~\...`）は、ホームディレクトリで展開する。`~user` の形はエラーにする。
  `--state-dir`、`DELE_STATE_DIR`、設定ファイルの `state_dir`、`--config` のパスのすべてに同じ規則を当てる
- 相対パスは、上の表の基準で絶対パスにしてから正規化（`resolve()`）する。`--config` のパス自体の相対パスはカレントディレクトリが基準
- **状態の置き場とリポジトリは、どちらの向きにも重ならないこと**（ADR-001）。
  状態の置き場がリポジトリの中（ルートそのものを含む）でも、リポジトリが状態の置き場の中でもエラーにする。
  後のバージョンでは状態の置き場の下を掃除するので、リポジトリを含む場所を指定すると掃除の対象にリポジトリが入ってしまうため。
  ADR-003 の「基準コミットに固定したチェックアウト」の置き場は v0.2.0 で決め直す
- 比べる前に、両方とも `resolve()` で正規化する。Windows の `\\?\` の接頭辞（`\\?\C:\...`、`\\?\UNC\...`）は外してから正規化し直す。Windows では大文字と小文字の違いを区別しない。
  比較はパスの部品単位（`is_relative_to`）で行い、文字列の前方一致は使わない（`<repo>-state` のような兄弟のディレクトリは重なりではない）
- 名前の比較に加えて、実在する部分については同じ実体かどうか（`os.path.samefile`）でも調べる（ジャンクション、大文字と小文字を区別しないファイルシステムなどの別名に備える）
- Windows では、状態の置き場はドライブ文字で始まるパスに限る。UNC（`\\server\share`）やデバイスの形（`\\?\Volume{...}` など）は、同じ場所を別の名前で指せるのでエラーにする
- 重なりのエラーの理由には、正規化した状態の置き場とリポジトリのルートの両方を含める（§5 の確かめ方 2 がこれに依存する）
- リポジトリのルートは、パッケージのファイルの位置から上にたどって `.git`（ディレクトリかファイル）を探して決める。
  見つからなければこの確認はしない（`repo_root` は `null`）

### 5. UTF-8 の強制

ADR-001 は「`PYTHONUTF8=1` を有効にする」と書いていた。しかしコンソールスクリプト（`dele`）の起動には `-X utf8` を渡せず、
起動した後に自分のプロセスを UTF-8 モードにすることもできない。そこで、UTF-8 モードの代わりに次の 3 つで UTF-8 にそろえる。
自分のプロセスでは `open()` と `subprocess` の既定のエンコーディングは cp932 のまま残るので、省略せずに必ず指定する。ADR-001 の表も T7 で直す。

| 対象 | 方法 |
|---|---|
| 標準出力・標準エラー | `main()` の最初で `ensure_utf8_stdio()` を呼び、UTF-8 に切り替える（エラー処理方式は元のまま。標準エラーは `backslashreplace`） |
| ファイル | 読み書きでは `encoding="utf-8"` を必ず指定する。設定ファイルはバイトで読んで自分で UTF-8 として解釈し、`tomllib.loads` に渡す |
| 子プロセス | `child_env()` が `PYTHONUTF8=1` と `PYTHONIOENCODING=utf-8` を足した環境変数を返す（v0.2.0 の評価器から使う） |

確かめ方:

1. **対照実験**: 下の 2 の条件で `-c "print('\U0001F642')"` を実行すると `UnicodeEncodeError` で落ちることを確かめる（どの OS でも cp932 を再現できている証拠）
2. CLI を子プロセスで起動するテストでは、`-X utf8=0 -X warn_default_encoding -W error::EncodingWarning` を付け、`PYTHONIOENCODING=cp932` を設定する
   - 標準出力: `🙂` を含むパスを `config show` で表示し、出力を UTF-8 として読んだときに `🙂` がそのまま出ること
   - 標準エラー: `🙂` を含むリポジトリの中のパスを指定し、終了コード 2 で、標準エラーを UTF-8 として読んだときに `🙂` がそのまま出ること（`\U0001f642` の形にならない）。
     標準エラーは cp932 でも `backslashreplace` で落ちないので、「落ちない」ことでは確かめられないため
3. コンソールスクリプト（`dele`）の経路では `-X` を渡せないので、同じ意味の環境変数（`PYTHONUTF8=0`、`PYTHONWARNDEFAULTENCODING=1`、`PYTHONWARNINGS=error::EncodingWarning`、`PYTHONIOENCODING=cp932`）で確かめる。
   環境変数の形でも対照実験（`python -c "print('\U0001F642')"` が `UnicodeEncodeError` で落ちる）を 1 回行い、環境変数が効いていることを確かめる
4. プロセスの中で動くテスト（`test_config.py` など）のエンコーディングの省略は、`uv run python -X warn_default_encoding -m pytest` で確かめる（`filterwarnings = ["error"]` により失敗になる）。
   `uv run pytest` だけではこのフラグが付かない

### 6. テスト

テストは振る舞いを確かめるものだけにし、件数を目標にしない（2026-12-10 のユーザー判断。[docs/dele/README.md](../../README.md)）。

| ファイル | 確かめること |
|---|---|
| `conftest.py` | 子プロセス用の環境変数を組み立てる補助。`DELE_STATE_DIR`、`PYTHONUTF8`、`PYTHONIOENCODING`、`PYTHONWARNINGS`、`PYTHONWARNDEFAULTENCODING`、`FORCE_COLOR`、`PYTHON_COLORS` を消し、`NO_COLOR=1` を設定し、`LOCALAPPDATA` と `XDG_STATE_HOME` を `tmp_path` の下にする（開発者の環境変数に左右されない） |
| `test_cli.py` | `--help` が終了コード 0 で `usage: dele` を含む、`--version` が `dele 0.1.0`、サブコマンドなしと `config` だけが 0、コンソールスクリプト `dele` が登録され実行できる、実行時の依存が 0 件、`config show --json` の内容、`config show` が状態の置き場を作らない、§5 の確かめ方 1〜3、リポジトリの中を指定すると終了コード 2 |
| `test_config.py` | 優先順位の 4 段階、設定ファイルが上書きされても検証される、OS ごとの既定値（`LOCALAPPDATA` の無い・空・相対、`XDG_STATE_HOME` の無い・空・相対）、相対パスの基準（CLI・環境変数は注入したカレント、設定ファイルはファイルの場所）、`~` の展開と `~user` のエラー、設定ファイルの各エラー（知らないキー、型の誤り、空文字、読めない TOML、無いファイル、ディレクトリ、cp932 で保存、BOM 付き）、空の設定ファイル、リポジトリとの重なりの拒否（中、ルート自身、リポジトリを含む場所、大文字と小文字だけが違うパス）、名前の先頭だけが一致する兄弟のディレクトリは通る、外なら通る、エラーの理由に両方のパスが入る、リポジトリが見つからないときは確認しない |
| `test_textio.py` | cp932 の出力を UTF-8 に切り替える、エラー処理方式を保つ、`TextIOWrapper` でなければ何もしない、`child_env()` が環境変数を足し、元を変えない |

注入する値の落とし穴を避けるため、次を守る。

- `Path.expanduser()` は注入したホームを使わないので使わず、`~` は自前で展開する
- `Path.resolve()` は相対パスをプロセスのカレントで解決するので、先に注入したカレントで絶対パスにしてから呼ぶ
- テストでは、注入するカレントをプロセスのカレントと別のディレクトリにする（同じだと誤りを見逃す）
- Windows 以外の既定値を Windows でテストするときは、`XDG_STATE_HOME` に `tmp_path` から作った絶対パスを使う（`/xdg` は Windows では絶対パスではない）
- OS 名は `sys.platform` を直接比べず、引数で渡す（型チェッカーが他の OS の分岐を検査しなくなるため）
- 大文字と小文字だけが違うパスのテストは、実在しない部分を含むパスで組む。Windows の `resolve()` は実在する部分の大文字と小文字を直してしまうので、
  実在するディレクトリだけで組むと、大文字と小文字を区別する比較で実装しても通ってしまう

---

## 完了条件

- [ ] `uv run dele --help` が終了コード 0 で動く（`loop/` で実行）
- [ ] `uv run dele --version` が `dele 0.1.0` を出す
- [ ] `uv run basedpyright` の終了コードが 0（strict、`failOnWarnings = true` なので警告も失敗扱い）
- [ ] `uv run pytest` が全件合格、失敗 0 件、skip 0 件（Windows で実行した場合。警告はエラー扱い）
- [ ] `uv run python -X warn_default_encoding -m pytest` も同じ結果になる
- [ ] 状態の置き場を CLI・環境変数・設定ファイルで変えられ、優先順位がテストで確かめられている
- [ ] 状態の置き場とリポジトリが重なるとエラーになる（両方向）
- [ ] cp932 の環境で、cp932 で表せない文字を標準出力と標準エラーに UTF-8 で出せる（対照実験つき）
- [ ] 本体の実行時の依存が 0 件
- [ ] `uv sync --locked` が通る（`uv.lock` と `pyproject.toml` が一致）
- [ ] `git ls-files -co --exclude-standard -- loop` の一覧が §1 の構成と一致する（`uv.lock` と `.python-version` を含み、`.venv/`、`__pycache__/`、`.pytest_cache/` を含まない。コミットの前後どちらでも使える）。
      テストを実行した後（`__pycache__/` が実在する状態）で、`git check-ignore loop/.venv loop/src/dele/__pycache__` が両方を出力する
- [ ] `loop/` と `docs/dele/` 以外に差分が無い（`.claude/settings.local.json` を除く。基準は T0 で記録したコミット）
- [ ] `loop/README.md` と `loop/CHANGELOG.md` がある
- [ ] ADR-001、DELE の README、ロードマップを、決めたこと（Python 3.14、basedpyright、UTF-8 の方式、状態の置き場の規則）に合わせて更新する

---

## 検証コマンド

基準のコミットは変数に入れてから使う（`<...>` の形のまま貼ると、bash ではリダイレクトになり、git が実行されないまま「出力が空」に見える）。

```bash
BASE=e4ac21b00777be5858659e6dd98276cfe36fae0b      # T0 で記録したコミット。PowerShell では $BASE = '...'
cd loop
uv sync --locked
uv run dele --help
uv run dele --version
uv run basedpyright
uv run pytest
uv run python -X warn_default_encoding -m pytest
cd ..
git ls-files -co --exclude-standard -- loop
git check-ignore loop/.venv loop/src/dele/__pycache__
git status --porcelain --untracked-files=all -- . ":(exclude)loop" ":(exclude)docs/dele" ":(exclude).claude/settings.local.json"
git diff --exit-code --stat "$BASE" -- . ":(exclude)loop" ":(exclude)docs/dele" ":(exclude).claude/settings.local.json"
```

最後の 2 つは、終了コードが 0 で、出力が空であること。リポジトリのルートから実行するときは `uv run --directory loop pytest` のように書く。

---

## 着手前の注意

- `uv sync` は PyPI から pytest、basedpyright（と同梱の Node の wheel）、uv_build を取得し、`loop/.venv/` と uv のキャッシュに置く。
  ロードマップで承認された開発用の依存（型チェッカーとテスト）の範囲。型チェッカーを pyright から basedpyright にしたことは完了報告で伝える
- `python-downloads = "never"` は `loop/` で実行するとき（`--directory loop` を付けたときを含む）に効く。
  ルートで実行する `uv run --no-project ...` には効かず、環境変数 `UV_PYTHON_DOWNLOADS` があればそちらが優先されるので、T0 のコマンドには `--no-python-downloads` を付ける
- uv のキャッシュは `%LOCALAPPDATA%\uv\cache`（リポジトリの外。2026-12-10 に確認）。リポジトリのルートにある `.uv-cache/` は 2026-06 の空のフォルダで、この版とは関係しない
- favnir のビルドはしない（cargo を使わない）ので、ディスクの消費は小さい。`loop/.venv/` の容量は完了記録に残す（ループ自身が使う容量の基準値。ADR-004）
- G7 の前提（`wasm-pack`、`wasm32-unknown-unknown`）は v0.1.0 では使わないが、ロードマップの着手前チェックリストにあるので T0 で確かめる
- 完了記録や CHANGELOG に貼る出力は、ユーザー名を含む絶対パスを伏せる（計測記録と同じ運用）

---

## スコープ外

- 評価器、事前検査、状態ストア（v0.2.0〜v0.4.0）
- 状態の置き場の作成と、そこへの書き込み（v0.4.0 から）
- CI への組み込み（`.github/` は保護パス。組み込むかは人が決める）
- フォーマッタと linter（ruff など）。必要になったら別のバージョンで入れる
- Windows 以外の既定値は実装するが、テストは環境変数と OS 名の差し替えで行う（実機の Linux では動かさない）

## 後のバージョンで扱う境界（メモ）

- **v0.4.0 で状態の置き場を作る・掃除する前に必要な対策**（code-reviewer MED-3）: v0.1.0 の確認は重なりだけで、`--state-dir .`、ホーム、`%LOCALAPPDATA%` そのもの、別ドライブのルートなどは通る。
  また、確認の時点と使う時点の間に状態の置き場をジャンクションにすり替えられる（ジャンクションは管理者権限なしで作れる）。
  v0.4.0 では、状態の置き場を dele 自身が作り、新規・空・目印のファイル（例: `.dele-state`）があるときだけ使う。ジャンクションとシンボリックリンクは拒否し、作った後で重なりを確かめ直す。
  ドライブのルート、ホーム、`LOCALAPPDATA` / `XDG_STATE_HOME` そのものは拒否する。掃除は dele が記録したものだけにする
- git worktree では `.git` がファイルになり、実際の git ディレクトリはリポジトリのルートの外にある。この場所も守る対象にするかを v0.2.0 で ADR-003 と合わせて決める
- `child_env()` が効くのは Python の子プロセスだけ。git や cargo の出力は `subprocess.run` で `encoding="utf-8"` を明示して読む（v0.2.0）。標準入力は UTF-8 に切り替えていない

- 設定ファイルをリポジトリの中（`loop/` の外）に置くと、Worker がそれを書き換えて状態の置き場を動かせる。ADR-003 の事前検査の保護パスに入れるかを v0.3.0 で決める
- リポジトリのルートが見つからないとき、重なりの確認を黙って飛ばす。ADR-003 の構成では、dele を動かすチェックアウトと Worker が書く作業ツリーが別になるので、「パッケージの位置から `.git` を探す」方式は v0.2.0 で見直す
- 作業ツリーを `%LOCALAPPDATA%\dele\` の下に置くと、パスが深くなって Windows の MAX_PATH（260 文字）に当たる恐れがある（git の `core.longpaths`）。v0.5.0 で扱う

---

## 変更するファイル

| 種別 | ファイル |
|---|---|
| 新規 | `loop/` 以下（§1 の構成） |
| 更新 | `docs/dele/adr/001-scope-and-process.md`（Python のバージョン、型チェッカー、文字コードの方式、状態の置き場、構成図の「未作成」） |
| 更新 | `docs/dele/README.md`（現在地） |
| 更新 | `docs/dele/roadmap/roadmap-dele-v0.1-v1.0.md`（v0.1.0 の状態と記述、着手前チェックリスト、未決定事項） |
| 更新 | `docs/dele/versions/v0.1.0/tasks.md`（完了の記録） |
