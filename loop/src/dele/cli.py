"""コマンドの入口（``dele``）。

終了コード: 0 = 成功、2 = 使い方の誤り（argparse の既定の出力）または設定の誤り（``dele: エラー: <理由>``）。
"""

import argparse
import json
import platform
import sys
from collections.abc import Sequence
from dataclasses import dataclass

from dele import __version__
from dele.config import Config, ConfigError, load_config
from dele.textio import ensure_utf8_stdio

_NONE_TEXT = "(なし)"


@dataclass(frozen=True)
class _Parsers:
    root: argparse.ArgumentParser
    config: argparse.ArgumentParser


def _build_parsers() -> _Parsers:
    # Python 3.14 では、既定の prog が起動方法（python -m dele など）を反映し、ヘルプに色が付く。
    # 出力を起動方法によらず決定的にするため、prog と color を明示する
    root = argparse.ArgumentParser(
        prog="dele",
        description="DELE: FAVNIR を改善対象にした自律ループ基盤",
        color=False,
    )
    root.add_argument("--version", action="version", version=f"dele {__version__}")
    root.add_argument(
        "--state-dir",
        metavar="PATH",
        help="ループの実行時の状態を置く場所（環境変数 DELE_STATE_DIR と設定ファイルより優先）",
    )
    root.add_argument("--config", metavar="PATH", help="設定ファイル（TOML）")
    commands = root.add_subparsers(dest="command", metavar="COMMAND", title="コマンド")

    config = commands.add_parser("config", help="設定を扱う", description="設定を扱う", color=False)
    config_commands = config.add_subparsers(dest="config_command", metavar="SUBCOMMAND", title="サブコマンド")
    show = config_commands.add_parser(
        "show",
        help="有効な設定と、それぞれの値の出どころを表示する",
        description="有効な設定と、それぞれの値の出どころを表示する。状態の置き場は作らない",
        color=False,
    )
    show.add_argument("--json", action="store_true", help="JSON で出力する")
    return _Parsers(root=root, config=config)


def build_parser() -> argparse.ArgumentParser:
    """``dele`` の引数の解析器を返す。"""
    return _build_parsers().root


def main(argv: Sequence[str] | None = None) -> int:
    """``dele`` の本体。終了コードを返す。"""
    ensure_utf8_stdio()
    parsers = _build_parsers()
    args = parsers.root.parse_args(argv)

    command: str | None = args.command
    if command is None:
        parsers.root.print_help()
        return 0
    if command == "config":
        config_command: str | None = args.config_command
        if config_command is None:
            parsers.config.print_help()
            return 0
        if config_command == "show":
            state_dir: str | None = args.state_dir
            config_path: str | None = args.config
            as_json: bool = args.json
            return _config_show(state_dir=state_dir, config_path=config_path, as_json=as_json)
    # argparse が選択肢を検査するので、ここには来ない
    parsers.root.print_help(file=sys.stderr)
    return 2


def _config_show(*, state_dir: str | None, config_path: str | None, as_json: bool) -> int:
    try:
        config = load_config(state_dir=state_dir, config_path=config_path)
    except ConfigError as error:
        print(f"dele: エラー: {error}", file=sys.stderr)
        return 2
    fields = _config_fields(config)
    if as_json:
        print(json.dumps(fields, ensure_ascii=False, indent=2))
    else:
        for key, value in fields.items():
            print(f"{key}: {_NONE_TEXT if value is None else value}")
    return 0


def _config_fields(config: Config) -> dict[str, str | None]:
    return {
        "version": __version__,
        "python": platform.python_version(),
        "state_dir": str(config.state_dir),
        "state_dir_source": config.state_dir_source.value,
        "config_file": None if config.config_file is None else str(config.config_file),
        "repo_root": None if config.repo_root is None else str(config.repo_root),
    }
