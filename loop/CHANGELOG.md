# Changelog — DELE loop

DELE のループ基盤（`loop/`）の変更履歴。favnir 本体の履歴はルートの [CHANGELOG.md](../CHANGELOG.md)。

## [0.2.1] — 2026-12-16 — 評価器の直し（v0.2.0 のコードレビューから）

計画: [docs/dele/versions/v0.2.1/](../docs/dele/versions/v0.2.1/spec.md)

### Fixed

- G5・G6 が、`--target-dir` に前の評価で残った古い `fav.exe` で合格し得た。G1 がビルドの前に `fav.exe` を消し（G1 の `details.stale_fav_removed`）、
  G1 が合格したのに無ければ G5・G6 を `fail` にする（v0.2.0 は `error`）。読み取り専用なら書き込みを許して消し直し、それでも消せなければ G1 を `error`。`fav_exe_bytes` は G1 が合格したときだけ記録する
- 評価器の想定外の例外が終了コード 1（`fail` と同じ）になっていた。終了コード 3 にし、理由とトレースバックを標準エラーに書く（result.json は書かない）
- result.json を一時ファイルに書いてから置き換える（中断されても、完全なものがあるか無いかのどちらか）。書く間と表示する間の `Ctrl+C` も終了コード 130。
  書き終えた後に要約を表示できない（標準出力が閉じている、など）ときは、判定どおりの終了コードで終わる（v0.2.0 は終了の時の flush で 120 になり得た）。
  中断のときに「書き終えています」と言うのは、`--out` の result.json の `run_id` がこの評価のものと同じときだけ。標準エラーに書けなくても（無い、閉じている）終了コードは変わらない
- G3: `--target-dir` に括弧があると、テストのバイナリの見出しを数え落として偽の不合格になっていた。見出しがあって要約の行が 0 行なら `fail`、
  見出しを読めなければ `error`。cargo に `CARGO_TERM_QUIET=false`、`CARGO_TERM_VERBOSE=false`、`CARGO_TERM_PROGRESS_WHEN=never` を渡す
  （設定ファイルの `[term]` や利用者の環境で、見出しが消えたり、コマンドの形に変わったり、進捗の表示が混ざったりしないように）
- G8: 既知の生成ファイル（`fav/tmp/**`）と既知の問題（WASM の `Cargo.lock`）でも、追跡中のファイルの削除や種類の変更は `unexpected` にする。
  前のスナップショットを、候補に対するほかのどの git より先に取る。前のスナップショットや比較の中の例外は G8 の `error` にする（v0.2.0 は評価全体が落ちた）
- 判定: `skipped` があって `fail` が無ければ `error`。`baseline.toml` で G1 を既知の失敗にできなくした
- 指標: 計測の中の例外（開始時の容量を含む）でゲートの結果を失わない（その指標を `null` にし、`metrics.errors` に残す）。`test_binary_bytes` は、見つからないバイナリがあっても件数を残す

### Added

- `metrics.errors`、G1 の `details.stale_fav_removed`
- 括弧と空白を含む target での読み取りの確認スクリプト（`docs/dele/measurements/scripts/parens_target_check.py`）

## [0.2.0] — 2026-12-11 — 評価器

計画: [docs/dele/versions/v0.2.0/](../docs/dele/versions/v0.2.0/spec.md)

### Added

- `dele eval`: 候補の作業ツリーを必須ゲート G1〜G8 で評価し、`result.json`（スキーマ `dele.eval/1`）とステップごとのログを書く。
  `--gate`、`--clean-builds`、`--rebuilds`、`--timeout`、`--json`。終了コード 0・1・2・3・130
- ゲート: G3 は重複を除いたテスト名の集合を基準（4,643 件）と比べ、テストのバイナリの数と要約の行の数も確かめる。
  G4 は本命のテストを完全一致で 1 件だけ実行する形（`--include-ignored`）。G5 は既定経路の `fav check` の件数を基準の上限と比べ、要約の行の件数とも照らす。
  G8 は評価の前後で、作業ツリーのファイル（無視されたファイルを含む）の中身のハッシュ、`.git` ファイル、git のメタデータを比べる
- 基準 `baseline.toml`: 既知の失敗（G4）、既定経路で許すエラーの件数（E0024 13 件）、G8 の既知の生成ファイルと既知の問題、基準のテスト名の一覧の場所
- 指標: クリーンビルドと再ビルドの時間（各回と中央値）、target の容量と内訳、テスト時間、テスト用バイナリの大きさ、クレート数、`fav.exe` の大きさ、空き容量
- 信頼境界: 評価器のコードと基準は `dele` を起動したチェックアウトから読む。候補は同じリポジトリの linked worktree に限り、git を使わずに確かめる。
  候補に対する git は `--git-dir`、`--work-tree`、`GIT_COMMON_DIR` を明示する。ツールは絶対パスで起動し、子プロセスに渡す環境変数を絞る
- 子プロセス: ログはバイトのまま書いて UTF-8 で読む。時間切れと `Ctrl+C` ではプロセスツリーごと止める。結果の中のパスは `<candidate>` などに置き換える
- `config show` に `git_dirs`

### Changed

- 状態の置き場の重なりの確認に、git ディレクトリと共通の git ディレクトリを加えた（worktree では `.git` がファイルで、本当の git ディレクトリがルートの外にある）
- dele のチェックアウトが見つからないときは、`config show` もエラーにする（v0.1.0 では重なりの確認を飛ばしていた）
- パスの補助関数を `dele.paths` に、`ConfigError` を `dele.errors` に移した（`dele.config` からも使える）

### Known issues

- G4 は基準の時点でメモリを使い果たすので、既知の失敗として実行しない（`unverified_gates` に入る）。メモリの上限は v0.7.0
- 候補のコードは評価器と同じ権限で動く（OS の分離は未実装）
- 評価の環境（`PATH` の `openssl`、worktree の改行）が違うと、候補の問題でなくても `fail` になる
- favnir のテストの並列実行の競合（`driver::v9120_tests` の 2 件など）で G3 がときどき落ちていた。favnir v110.0.1 で直し、
  基準コミットをそのコミット（`9f319ac`）に取り直した。環境変数を書き換えるテストなど、同じ種類の危険は残る

## [0.1.0] — 2026-12-10 — `loop/` の骨組み

計画: [docs/dele/versions/v0.1.0/](../docs/dele/versions/v0.1.0/spec.md)

### Added

- uv で管理する Python パッケージ `dele`（Python 3.14、実行時の依存 0 件、`uv.lock` で固定）
- コマンド `dele`: `--help`、`--version`、`config show [--json]`、全体のオプション `--state-dir` と `--config`
- 状態の置き場の設定: `--state-dir` > `DELE_STATE_DIR` > 設定ファイル（TOML）> 既定値。リポジトリとの重なりは両方向ともエラー
  （正規化したパスと同じ実体かどうかの両方で判定。上書きされる指定も検証。Windows の UNC・デバイス・ドライブ相対の形、末尾の空白、制御文字、環境変数の形はエラー）
- UTF-8 の強制: 標準出力と標準エラーを UTF-8 に切り替える。子プロセス用の環境変数 `child_env()`
- 型チェック（basedpyright strict、警告も失敗）とテスト（pytest、警告はエラー）
