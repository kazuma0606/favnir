# Changelog — DELE loop

DELE のループ基盤（`loop/`）の変更履歴。favnir 本体の履歴はルートの [CHANGELOG.md](../CHANGELOG.md)。

## [0.1.0] — 2026-12-10 — `loop/` の骨組み

計画: [docs/dele/versions/v0.1.0/](../docs/dele/versions/v0.1.0/spec.md)

### Added

- uv で管理する Python パッケージ `dele`（Python 3.14、実行時の依存 0 件、`uv.lock` で固定）
- コマンド `dele`: `--help`、`--version`、`config show [--json]`、全体のオプション `--state-dir` と `--config`
- 状態の置き場の設定: `--state-dir` > `DELE_STATE_DIR` > 設定ファイル（TOML）> 既定値。リポジトリとの重なりは両方向ともエラー
  （正規化したパスと同じ実体かどうかの両方で判定。上書きされる指定も検証。Windows の UNC・デバイス・ドライブ相対の形、末尾の空白、制御文字、環境変数の形はエラー）
- UTF-8 の強制: 標準出力と標準エラーを UTF-8 に切り替える。子プロセス用の環境変数 `child_env()`
- 型チェック（basedpyright strict、警告も失敗）とテスト（pytest、警告はエラー）
