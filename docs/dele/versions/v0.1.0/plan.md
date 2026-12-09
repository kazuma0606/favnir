# DELE v0.1.0 Plan — `loop/` の骨組み

---

## 実装順序

> tasks.md との対応: Step 1 = T1、Step 2 = T2、Step 3 = T3、Step 4 = T4、Step 5 = T5、Step 6 = T6、Step 7 = T7
> （T0: 事前確認、T8: 最終確認と tasks.md の更新は tasks.md 固有のため Step には含めない）

依存の向きは `cli.py` → `config.py`、`cli.py` → `textio.py`。`config.py` と `textio.py` は互いに依存しない。
型チェック（`uv run basedpyright`）は Step 2〜5 の各段の終わりに回し、strict の指摘を溜めない。

### Step 1: プロジェクトの雛形

- `loop/pyproject.toml`、`loop/.python-version`（`3.14`）、`loop/.gitignore`（`.venv/`、`__pycache__/`）を作る（内容は spec §2）
- `loop/tests/` を作る（型チェックの `include` が最初から存在するように）
- `loop/src/dele/__init__.py` に `__version__` を置く。値は `importlib.metadata.version("dele")` から読み、
  バージョンの記載を `pyproject.toml` の 1 箇所にする
- `cd loop && uv lock && uv sync` で `uv.lock` と `.venv/` を作る
- `uv run python -c "import platform; print(platform.python_version())"` で 3.14 のパッチ版を確かめて記録する

### Step 2: `textio.py`

- `ensure_utf8_stdio()`: `sys.stdout` と `sys.stderr` を `isinstance(..., io.TextIOWrapper)` で判定し、そうなら
  `reconfigure(encoding="utf-8", errors=<元の errors>)`。そうでなければ何もしない（`None` との比較は書かない。型の上では `TextIO` なので strict で不要な比較と言われる）
- `child_env(base: Mapping[str, str] | None = None) -> dict[str, str]`: `base`（省略時は `os.environ`）の写しに
  `PYTHONUTF8=1` と `PYTHONIOENCODING=utf-8` を足して返す。元の環境変数は変えない

### Step 3: `config.py`

- `Source`（`StrEnum`: `cli`、`env`、`file`、`default`）、`ConfigError`、`Config`（`frozen` の dataclass）
- 判定は `resolve_config(*, cli_state_dir, config_path, env, cwd, platform, home, repo_root) -> Config` にまとめる。
  環境から読む値（環境変数、カレント、OS 名、ホーム、リポジトリのルート）はすべて引数で受け取り、テストで差し替える
  （設定ファイルの読み込みと `resolve()` はファイルシステムを見るので、厳密な純粋関数ではない）
- 実際の値（`os.environ`、`Path.cwd()`、`sys.platform`、`Path.home()`、`find_repo_root(...)`）を集めて渡す `load_config(*, state_dir, config_path) -> Config` を別に置く
- `find_repo_root(start: Path) -> Path | None`: `start` から上にたどって `.git`（ディレクトリかファイル）を探す
- `default_state_dir(env, platform, home) -> Path`: spec §4 の既定値。上位の指定が無いときだけ呼ぶ
- パスの扱い（spec §4・§6 の落とし穴）:
  - `~` は注入したホームで自前で展開する（`Path.expanduser()` は使わない）。`~user` はエラー
  - 相対パスは注入したカレント（設定ファイルならそのディレクトリ）で絶対パスにしてから `resolve()`
  - `repo_root` も `resolve()` してから、両方向の `is_relative_to` で重なりを調べる（文字列の前方一致は使わない）
  - 重なりのエラーの理由には、正規化した状態の置き場とリポジトリのルートの両方を含める
- 設定ファイル: `read_bytes()` で読み、BOM を調べ、`decode("utf-8")` してから `tomllib.loads`。
  `OSError`、`UnicodeDecodeError`、`tomllib.TOMLDecodeError` は `ConfigError` に変換する。
  `tomllib` の戻り値は `dict[str, Any]` なので、表の判定のあとは `dict[str, object]` として扱う（strict の Unknown を避ける）

### Step 4: `cli.py` と `__main__.py`

- `build_parser()`: `argparse.ArgumentParser(prog="dele", color=False, ...)`。`--version` は `version=f"dele {__version__}"`（`%(prog)s` を使わない）。
  全体のオプション `--state-dir` と `--config`、サブコマンド `config show [--json]`
- `main(argv: Sequence[str] | None = None) -> int`: 最初に `ensure_utf8_stdio()`。`argparse.Namespace` の属性は `Any` なので、型の付いた変数に詰め替えてから使う。
  サブコマンドなしはヘルプで 0、`config` だけは `config` のヘルプで 0（どちらも設定を読まない）。
  `ConfigError` は標準エラーに `dele: エラー: <理由>` を出して 2。使い方の誤りは argparse の既定のまま（2）
- `config show` のテキストは 1 行に 1 キー。JSON は `json.dumps(..., ensure_ascii=False, indent=2)`
- `__main__.py`: `raise SystemExit(main())`

### Step 5: テスト

- spec §6 の表どおりに `tests/conftest.py`、`tests/test_textio.py`、`tests/test_config.py`、`tests/test_cli.py` を書く
- テストの引数と戻り値には型注釈を付ける（`tmp_path: Path`、`monkeypatch: pytest.MonkeyPatch`、`-> None`）。`_` で始まる名前はテストから呼ばない
- CLI のテストは `sys.executable -m dele` を `subprocess.run` で起動し、出力はバイトで受け取って UTF-8 として明示的に読む。
  子プロセスの環境は `conftest.py` の補助で組み立て、`cwd` は `tmp_path` にする
- コンソールスクリプトのテストは、`sys.executable` と同じディレクトリにある `dele` を `shutil.which` で探して起動する
- 大文字と小文字だけが違うパスのテストは Windows だけで動かす（他の OS では skip）。実在しない部分を含むパスで組む（spec §6）
- 対照実験は `-X` の形と環境変数の形の両方で行う（spec §5）

### Step 6: 型チェックとテストの実行

```bash
cd loop
uv run basedpyright                                # 終了コード 0（failOnWarnings = true なので警告も失敗）
uv run pytest                                      # 失敗 0 件、skip 0 件
uv run python -X warn_default_encoding -m pytest   # 同上
uv run dele --help
uv run dele --version                              # dele 0.1.0
```

警告をエラーにしているので、標準ライブラリや pytest 自身の警告で落ちた場合は、原因を調べてから個別に除外する（まとめて無効にしない）。

### Step 7: 文書

- `loop/README.md`: 前提（uv、Python 3.14）、`uv sync`、`uv run dele --help`、型チェックとテストのコマンド（`loop/` で実行する。ルートからは `uv run --directory loop ...`）、
  状態の置き場の指定方法、PowerShell で出力を受けるときの注意（`[Console]::OutputEncoding = [Text.Encoding]::UTF8`。PowerShell は外部コマンドの出力を cp932 で読む）
- `loop/CHANGELOG.md`: `[0.1.0] — <実装を終えた日>` の項目
- `docs/dele/adr/001-scope-and-process.md`:
  - 未決定事項の「Python のバージョン」を外し、決定（3.14、v0.1.0）として書く
  - 「Python で実装するときの前提」の表の「文字コード」行を spec §5 の方式に直し、「型」行を basedpyright にする
  - 実行時の状態の置き場を「案」から決定にし、重なりの規則を書く
  - 構成図の `loop/` の「未作成」を外す
- `docs/dele/roadmap/roadmap-dele-v0.1-v1.0.md`: v0.1.0 の行を「完了」にする。v0.1.0 節の「3.12 か 3.14 かはここで決める」と「pyright」を決定に合わせて直す。
  着手前チェックリストの「Python 3.12 または 3.14」を「3.14」にする。未決定事項から Python のバージョンを外す
- `docs/dele/README.md`: 現在地を更新する

### 最終確認（T8）

spec の「検証コマンド」を上から実行する。`git status` と `git diff` で、`loop/` と `docs/dele/` 以外に差分が無いことを確かめる。
favnir の CI と同じチェック（`cargo clippy`、`fav fmt --check`）は、`fav/` を変更しないので対象外。

その後、プロジェクトの規則どおり「テスト全通過 → tasks.md を COMPLETE（T0 を含む全チェックボックスを `[x]`）→ code-reviewer → 指摘と対応を tasks.md に記録」の順に進める。
