"""dele 全体で使う例外。"""


class ConfigError(Exception):
    """設定・引数の誤り。CLI は終了コード 2 で止める。"""
