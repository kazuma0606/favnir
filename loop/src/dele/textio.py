"""文字コードを UTF-8 にそろえるための部品。

日本語版 Windows の既定は cp932 で、2026-12-09 の計測ではモデルの出力を表示して
``UnicodeEncodeError`` で落ちた。コンソールスクリプトには ``-X utf8`` を渡せず、
起動した後に自分のプロセスを UTF-8 モードにすることもできないので、次の 3 つで UTF-8 にそろえる。

1. 標準出力と標準エラーは :func:`ensure_utf8_stdio` で UTF-8 に切り替える
2. ファイルの読み書きでは ``encoding="utf-8"`` を必ず指定する（``open()`` の既定は cp932 のまま）
3. 子プロセスには :func:`child_env` の環境変数を渡す
"""

import io
import os
import sys
from collections.abc import Mapping

UTF8_CHILD_ENV: Mapping[str, str] = {
    "PYTHONUTF8": "1",
    "PYTHONIOENCODING": "utf-8",
}


def ensure_utf8_stdio() -> None:
    """標準出力と標準エラーを UTF-8 に切り替える。エラー処理方式は元のまま残す。

    ``io.TextIOWrapper`` でないもの（``pythonw`` での ``None`` や、テストで差し替えた別の型）は変えない。
    """
    for stream in (sys.stdout, sys.stderr):
        if isinstance(stream, io.TextIOWrapper):
            stream.reconfigure(encoding="utf-8", errors=stream.errors)


def child_env(base: Mapping[str, str] | None = None) -> dict[str, str]:
    """子プロセス用の環境変数を返す。``base``（省略時は ``os.environ``）の写しに UTF-8 の指定を足す。

    元の環境変数は変えない。
    """
    env = dict(os.environ if base is None else base)
    env.update(UTF8_CHILD_ENV)
    return env
