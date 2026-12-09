# DELE v0.1.0 Tasks — `loop/` の骨組み

Date: 2026-12-10
Status: COMPLETE
Tests: 101 passed、skip 0（`uv run pytest` と `-X warn_default_encoding` 付きの両方。code-reviewer 対応前は 68）

---

## T0: 事前確認

- [x] ブランチが `exp/dele` で、`.claude/settings.local.json` と `docs/dele/versions/v0.1.0/`（この計画文書）以外に変更が無い
- [x] `git rev-parse HEAD` を `<base>` として下の「記録」に書く
- [x] `uv --version` が 0.10.4 以上
- [x] `uv python find 3.14` で Python 3.14 が見つかり、`WindowsApps` の下（Microsoft Store 版）ではない
- [x] C: の空きが 30 GB 以上（ADR-004 の `T_start`。`uv run --no-project --no-python-downloads python -c "import shutil; print(shutil.disk_usage('C:/').free // 10**9)"`）
- [x] `wasm-pack --version` が動き、`rustup target list --installed` に `wasm32-unknown-unknown` がある（ロードマップの着手前チェックリスト。G7 は v0.2.0 から使う）
- [x] `uv cache dir` がリポジトリの外を指す
- [x] `loop/` が存在しない（新規作成の前提）

## T1: プロジェクトの雛形（plan Step 1）

- [x] `loop/pyproject.toml` を spec §2 の内容で作る（実行時の依存 0 件、`python-downloads = "never"`、basedpyright strict、`failOnWarnings = true`）
- [x] `loop/.python-version` を `3.14` で作る
- [x] `loop/.gitignore` に `.venv/` と `__pycache__/` を書く
- [x] `loop/src/dele/__init__.py` に `__version__` を置く（`importlib.metadata.version("dele")` から読む）
- [x] `loop/tests/` を作る（型チェックの `include` が最初から存在するように）
- [x] `uv lock` と `uv sync` で `uv.lock` と `.venv/` を作る
- [x] `uv run python -c "import platform; print(platform.python_version())"` が 3.14 を示す（パッチ版を下の「記録」に書く）

## T2: `textio.py`（plan Step 2）

- [x] `ensure_utf8_stdio()` を実装する（`TextIOWrapper` のときだけ切り替え、エラー処理方式は元のまま）
- [x] `child_env()` を実装する（写しに `PYTHONUTF8=1` と `PYTHONIOENCODING=utf-8` を足す）
- [x] `uv run basedpyright` の終了コードが 0

## T3: `config.py`（plan Step 3）

- [x] `Source`、`ConfigError`、`Config` を定義する
- [x] `find_repo_root()` を実装する（`.git` はディレクトリでもファイルでもよい）
- [x] `default_state_dir()` を実装する（Windows は `LOCALAPPDATA` の無い・空・相対をエラー、その他は `XDG_STATE_HOME` の無い・空・相対で `~/.local/state`）
- [x] 設定ファイルの読み込みを実装する（バイトで読む、BOM、UTF-8、TOML、知らないキー、型、空文字。`OSError` などはすべて `ConfigError`。相対パスはファイルの場所が基準）
- [x] `resolve_config()` を実装する（優先順位 CLI > 環境変数 > 設定ファイル > 既定値、設定ファイルは上書きされても検証、`~` の自前の展開、注入したカレントで絶対パス化してから正規化、リポジトリとの両方向の重なりの拒否）
- [x] `load_config()` を実装する（実際の環境の値を集めて `resolve_config()` に渡す）
- [x] `uv run basedpyright` の終了コードが 0

## T4: `cli.py` と `__main__.py`（plan Step 4）

- [x] `build_parser()` を実装する（`prog="dele"`、`color=False`、`--version`、`--state-dir`、`--config`、`config show [--json]`）
- [x] `main()` を実装する（最初に `ensure_utf8_stdio()`、`ConfigError` は終了コード 2、サブコマンドなしと `config` だけはヘルプで 0）
- [x] `config show` のテキストと JSON の出力を spec §3 の表どおりにする
- [x] `__main__.py` を作る
- [x] `uv run basedpyright` の終了コードが 0

## T5: テスト（plan Step 5）

- [x] `tests/conftest.py`（子プロセス用の環境変数の組み立て）
- [x] `tests/test_textio.py`（spec §6 の表の行）
- [x] `tests/test_config.py`（spec §6 の表の行）
- [x] `tests/test_cli.py`（spec §6 の表の行。§5 の確かめ方 1〜3 と、`-X` の形と環境変数の形の両方の対照実験を含む）
- [x] `uv run basedpyright` の終了コードが 0

## T6: 型チェックとテストの実行（plan Step 6）

- [x] `uv run basedpyright` の終了コードが 0（警告も失敗扱い）
- [x] `uv run pytest` が失敗 0 件、skip 0 件
- [x] `uv run python -X warn_default_encoding -m pytest` が失敗 0 件、skip 0 件
- [x] `uv run dele --help` が終了コード 0
- [x] `uv run dele --version` が `dele 0.1.0`

## T7: 文書（plan Step 7）

- [x] `loop/README.md` を作る（PowerShell の文字コードの注意、ルートからの `uv run --directory loop` を含む）
- [x] `loop/CHANGELOG.md` に `[0.1.0] — <実装を終えた日>` を書く
- [x] ADR-001: Python のバージョン（3.14）と型チェッカー（basedpyright）を決定として書き、未決定事項から外す（出どころ「v0.1.0 の spec で決定」を添える。ユーザー決定の「確定」とは分ける）
- [x] ADR-001: 「Python で実装するときの前提」の「文字コード」行と「型」行を直す
- [x] ADR-001: 実行時の状態の置き場を「案」から決定にし、重なりの規則を書く。構成図の「未作成」を外す
- [x] ロードマップ: v0.1.0 を「完了」にし、v0.1.0 節（Python のバージョン、pyright → basedpyright）と着手前チェックリスト（3.14。「git status がクリーン」に計画文書の例外を足す）を直す。未決定事項から Python のバージョンを外す
- [x] `docs/dele/README.md` の現在地を更新する

## T8: 最終確認と tasks.md の更新

- [x] `uv sync --locked` が通る
- [x] `git ls-files -co --exclude-standard -- loop` が spec §1 の構成と一致する（`uv.lock`、`.python-version` を含み、`.venv/`、`__pycache__/`、`.pytest_cache/` を含まない）
- [x] テストを実行した後で、`git check-ignore loop/.venv loop/src/dele/__pycache__` が両方を出力する
- [x] `git status --porcelain --untracked-files=all -- . ":(exclude)loop" ":(exclude)docs/dele" ":(exclude).claude/settings.local.json"` が終了コード 0 で空
- [x] `BASE` に `<base>` を入れ、`git diff --exit-code --stat "$BASE" -- . ":(exclude)loop" ":(exclude)docs/dele" ":(exclude).claude/settings.local.json"` が終了コード 0 で空
      （favnir の CI チェック 3 件 `cargo clippy` / `fav fmt --check` ×2 は、`fav/` を変えないので対象外）
- [x] `loop/.venv/` の容量を下の「記録」に書く
- [x] 本ファイルを COMPLETE にし、T0 を含む全チェックボックスを `[x]` にする
- [x] code-reviewer でレビューし、指摘と対応を下の表に記録する

---

## 完了条件（spec と 1 対 1）

| spec の完了条件 | 確かめるタスク |
|---|---|
| `uv run dele --help` が終了コード 0 | T6 |
| `uv run dele --version` が `dele 0.1.0` | T6 |
| `uv run basedpyright` の終了コードが 0（警告も失敗扱い） | T6 |
| `uv run pytest` が失敗 0 件、skip 0 件 | T6 |
| `-X warn_default_encoding` 付きの pytest も同じ | T6 |
| 状態の置き場を 3 通りで変えられ、優先順位をテストで確認 | T3、T5 |
| 状態の置き場とリポジトリの重なりがエラー（両方向） | T3、T5 |
| cp932 の環境で標準出力と標準エラーに UTF-8 で出せる（対照実験つき） | T2、T5 |
| 実行時の依存が 0 件 | T1、T5 |
| `uv sync --locked` が通る | T8 |
| `loop/` のファイル一覧と無視の設定 | T1、T8 |
| `loop/` と `docs/dele/` 以外に差分が無い | T8 |
| `loop/README.md` と `loop/CHANGELOG.md` | T7 |
| ADR-001、README、ロードマップの更新 | T7 |

---

## 記録

（実装時に記入。ユーザー名を含む絶対パスは伏せる）

| 項目 | 値 |
|---|---|
| `<base>` | `e4ac21b00777be5858659e6dd98276cfe36fae0b` |
| Python のパッチ版 | 3.14.3（Python install manager。`WindowsApps` の下ではない） |
| uv のキャッシュの場所 | `%LOCALAPPDATA%\uv\cache`（リポジトリの外） |
| `loop/.venv/` の容量 | 198 MB（大半は basedpyright が同梱する Node の wheel。取得量は basedpyright 13.1 MiB + nodejs-wheel-binaries 40.5 MiB） |
| 依存 | 9 パッケージ（basedpyright 1.40.2、nodejs-wheel-binaries 24.19.0、pytest 9.2.0 ほか）。実行時の依存は 0 件 |
| 誤りを捕まえるかの確認 | `ensure_utf8_stdio()` を一時的に何もしない実装にすると 11 件が失敗（標準エラーの確認を含む）。元に戻して 68 件合格（code-reviewer 対応前の時点） |
| pytest の `strict` | 知らない設定のキーを入れると「Unknown config option」で終了コード 4 になることを確認 |

---

## レビュー記録

### spec-reviewer（2026-12-10、計画段階）

HIGH 3 件、MED 8 件、LOW 8 件。すべて spec / plan / tasks に反映した。

| 指摘 | 優先度 | 対応 |
|---|---|---|
| ロードマップの着手前チェックリストの `wasm-pack` / `wasm32-unknown-unknown` が無い | HIGH | T0 に追加 |
| 「favnir 側に差分が無い」の確認が `.claude/settings.local.json`、未追跡ファイル、列挙漏れ、比較の基準の点で成立しない | HIGH | T0 で `<base>` を記録し、除外指定つきの `git status --untracked-files=all` と `git diff <base>` に変更 |
| `.venv/` と `__pycache__/` の確認が `git status --short` では何もしなくても通る | HIGH | `loop` の未追跡ファイルの一覧との照合と `git check-ignore` に変更 |
| UTF-8 の方式が ADR-001 と違う理由が無い。プロセス内のテストに `warn_default_encoding` が効かない。標準エラーは「落ちない」では確かめられない | MED | spec §5 に理由と確かめ方 1〜4 を記述。T7 に ADR-001 の修正を追加 |
| 3.14 の argparse（`prog`、色付け）。使い方の誤りの出力の記述の食い違い | MED | `prog="dele"`、`color=False`、`--version` の文字列を固定。使い方の誤りは argparse のままと明記 |
| 設定ファイルの `UnicodeDecodeError`、ディレクトリ指定の例外が漏れる | MED | `OSError`、`UnicodeDecodeError`、`TOMLDecodeError` を `ConfigError` に変換。テストに cp932 保存、ディレクトリ、BOM を追加 |
| `expanduser()`、`resolve()`、Windows での `/xdg` が注入した値を使わない | MED | 自前の `~` 展開、注入したカレントで絶対パス化、テストの書き方を spec §6 に記述 |
| 状態の置き場がリポジトリを含む向きの扱いが無い | MED | 両方向とも拒否。固定チェックアウトの置き場は v0.2.0 で決め直す |
| T0 の「クリーン」が計画文書のせいで満たせない | MED | T0 の条件を修正 |
| pyright の npm 取得、Node の取得、uv の Python 自動取得が承認の範囲の外 | MED | 型チェッカーを basedpyright（wheel で完結、uv.lock で固定）に変更。`python-downloads = "never"` |
| 子プロセスのテストが開発者の環境変数に左右される | MED | `conftest.py` で環境を組み立てる。出力はバイトで受けて UTF-8 で読む |
| 3.14 の根拠の補足（Windows の wheel、パッチ版、Store 版） | LOW | wheel を確認して spec に記載。パッチ版を記録。T0 で Store 版でないことを確認 |
| pyright の設定と strict の落とし穴 | LOW | `venvPath` / `venv`、plan に注意点、各段で型チェック |
| pytest（実行場所、`ResourceWarning`、skip 0 件） | LOW | README に `--directory`、`subprocess.run` を使う、skip 0 件を完了条件に |
| 文字コードの確認の補強（対照実験、コンソールスクリプトの経路） | LOW | spec §5 の確かめ方 1・3 |
| 出力の形、既定値の端のケース、状態の置き場を作らないことのテストが未定義 | LOW | spec §3・§4・§6 に記述 |
| 将来の境界（設定ファイルの保護、`.git` の探し方） | LOW | spec「後のバージョンで扱う境界」に記述 |
| Windows 固有（PowerShell の文字コード、MAX_PATH） | LOW | README の注意と、v0.5.0 へのメモ |
| 文書・tasks の細部（参照先、T7 の漏れ、日付、順序、容量の記録、パスを伏せる、文言） | LOW | 反映 |

### spec-reviewer（2026-12-10、2 回目）

HIGH 0 件、MED 3 件、LOW 7 件。すべて反映した。

| 指摘 | 優先度 | 対応 |
|---|---|---|
| strict では警告があっても basedpyright の終了コードが 0 | MED | `failOnWarnings = true`。T2〜T6 の条件を終了コード 0 にそろえた |
| `<base>` を貼ると bash ではリダイレクトになり、偽の合格になる | MED | `BASE` 変数に入れ、`git diff --exit-code` と終了コード 0 を条件にした |
| 標準エラーの確かめ方が、エラーの文面にパスが入ることに依存しているのに未記述 | MED | spec §4 に「重なりのエラーの理由に両方のパスを含める」と記述 |
| `python-downloads = "never"` の効く範囲。`.uv-cache/` | LOW | 注意書きの範囲を `loop/` に絞り、T0 に `--no-python-downloads` と `uv cache dir` の確認を追加 |
| 環境変数の経路に対照実験が無い | LOW | spec §5 の確かめ方 3 と T5 に追加 |
| 大文字と小文字のテストの組み方、兄弟のディレクトリ、`--config` の相対パスと `~` | LOW | spec §4・§6 に記述 |
| T2〜T4 の時点で `tests/` が無い。T5 の型チェック | LOW | T1 で `tests/` を作る。T5 に型チェックを追加 |
| `git check-ignore` の前提、`git status -- loop` はコミット前しか使えない | LOW | テストの実行後に行うと明記。`git ls-files -co --exclude-standard` に変更 |
| ADR-001 の「確定」の出どころ、ロードマップの「git status がクリーン」 | LOW | T7 に追加 |

### code-reviewer（2026-12-10、実装後）

HIGH 1 件、MED 4 件、LOW 12 件。MED-3（v0.4.0 の設計）と LOW-10（パッケージを入れずに動かす場合）以外は、この版で直した。
HIGH-1 は手元でも再現した（`\\?\` を付けたリポジトリのルート、途中の部品の末尾の空白、`Q:state` が終了コード 0 で通った）。

| 指摘 | 優先度 | 対応 |
|---|---|---|
| 重なりの判定が `\\?\` の形、UNC、途中の部品の末尾の空白ですり抜ける（リポジトリのルートそのものが通った） | HIGH | `\\?\` を外して正規化し直す。Windows ではドライブ文字で始まるパスに限る。末尾が空白か「.」の部品を拒否。`os.path.samefile` による同じ実体の比較を追加。テスト（`\\?\` 2 種、末尾の空白、UNC 2 種、ボリューム、ジャンクション）を追加 |
| `Path.home()` を常に計算し、ホームが無い環境で `--state-dir` があってもトレースバック。深い入れ子の TOML で `RecursionError` | MED | ホームは必要なときだけ取得し、`RuntimeError` を設定の誤りに。`RecursionError` を捕まえ、設定ファイルに 1 MiB の上限 |
| ドライブ相対 `C:foo` が相対パスのまま返る。ルート相対 `\foo` が黙って通る | MED | どちらもエラー。正規化の後に絶対パスであることを確かめる |
| 重なりの確認だけでは v0.4 の掃除の安全を保てない（`.`、ホーム、`LOCALAPPDATA` そのもの、ジャンクションのすり替え） | MED | v0.4.0 の要件としてロードマップと spec「後のバージョンで扱う境界」に記録（v0.1.0 は状態の置き場を作らない） |
| `load_config` に実際の値（カレント、ホーム）を渡す部分がテストされていない | MED | プロセスのカレントで相対パス、実際のホームで `~`、ホームが無い環境、CLI の相対パスのテストを追加 |
| 大文字と小文字を区別しない POSIX のファイルシステム | LOW | `samefile` の比較で対応 |
| 制御文字（NUL、改行）が通る | LOW | エラーにした |
| ペアになっていないサロゲートで標準出力が落ちる | LOW | エラーにした |
| 知らないキーの名前をそのまま表示する（制御シーケンスの流し込み） | LOW | `repr()` でエスケープ |
| `%LOCALAPPDATA%` などの環境変数の形が黙って文字どおりのパスになる | LOW | エラーにし、README に記載 |
| 上書きされた設定ファイルの値の重なりを確かめていない | LOW | 指定されたものはすべて検証する仕様に変更（環境変数も同じ） |
| テストの弱い点（`..` を含む入力、`config` だけで設定を読まないこと、argparse の誤りの非 ASCII） | LOW | テストを追加・修正 |
| テスト用の環境の隔離（`PYTHON*`、標準入力） | LOW | `PYTHON*` と `DELE_*` で始まるものをすべて消す。`stdin=subprocess.DEVNULL` |
| pytest 9.2 の `strict`、`--import-mode=importlib` | LOW | 採用 |
| パッケージを入れずに動かすと `PackageNotFoundError` | LOW | uv を使う前提なので対応しない |
| v0.2 に向けた UTF-8 のメモ（標準入力、git / cargo の出力） | LOW | ロードマップの v0.2.0 と spec に記録 |
| `.gitignore` に `dist/` が無い | LOW | 追加 |
