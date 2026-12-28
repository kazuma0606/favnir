"""評価ごとに専有する target と tmp の所有確認。out と他の試行を掃除しない。"""

import os
import re
import secrets
import shutil
import stat
from pathlib import Path

from dele.errors import ConfigError
from dele.evaluator.model import JsonObject
from dele.state.location import check_directory, check_file, is_link

_TEMPORARY = ("target", "tmp")
_MARKER = ".dele-owner"


def _id(path: Path) -> str:
    if not check_directory(path):
        raise ConfigError("評価用のディレクトリがありません")
    info = path.lstat()
    if not info.st_ino:
        raise ConfigError("評価用のディレクトリを識別できません")
    return f"{info.st_dev}:{info.st_ino}"


def _area(root: Path, step_id: str) -> Path:
    if not re.fullmatch(r"step-[0-9a-z][0-9a-z-]{0,63}", step_id):
        raise ConfigError("評価の step_id が不正です")
    return root / "e" / step_id


def create_area(root: Path, step_id: str) -> tuple[Path, JsonObject]:
    area = _area(root, step_id)
    if not check_directory(area.parent):
        area.parent.mkdir(mode=0o700)
    area.mkdir(mode=0o700)
    token = secrets.token_hex(16)
    owner: JsonObject = {"root": _id(root), "e": _id(area.parent), "area": _id(area), "token": token}
    for name in _TEMPORARY:
        path = area / name
        path.mkdir(mode=0o700)
        owner[name] = _id(path)
        with (path / _MARKER).open("xb") as marker:
            marker.write(token.encode("ascii"))
            marker.flush()
            os.fsync(marker.fileno())
    return area, owner


def _check_contents(path: Path) -> None:
    device = path.lstat().st_dev
    pending = [path]
    while pending:
        directory = pending.pop()
        for entry in directory.iterdir():
            info = entry.lstat()
            if is_link(info) or info.st_dev != device or entry.is_junction():
                raise ConfigError("評価の一時領域にリンクか別のボリュームがあります")
            if stat.S_ISDIR(info.st_mode):
                if entry.is_mount():
                    raise ConfigError("評価の一時領域にマウントがあります")
                pending.append(entry)
            elif not stat.S_ISREG(info.st_mode):
                raise ConfigError("評価の一時領域に通常でないファイルがあります")


def remove_temporary(root: Path, step_id: str, owner: JsonObject) -> None:
    area = _area(root, step_id)
    token = owner.get("token")
    if not isinstance(token, str) or not re.fullmatch("[0-9a-f]{32}", token):
        raise ConfigError("評価用の所有の記録が不正です")
    for key, path in (("root", root), ("e", area.parent), ("area", area)):
        if _id(path) != owner.get(key):
            raise ConfigError("評価の置き場が差し替えられました")

    pending: list[Path] = []
    for name in _TEMPORARY:
        path = area / name
        if not check_directory(path):
            continue  # 前回の掃除で削除済み。
        if _id(path) != owner.get(name) or path.is_mount():
            raise ConfigError("一時領域の所有を確認できません")
        marker = path / _MARKER
        info = check_file(marker)
        # 目印を最後に消して rmdir する。その間の中断なら同じ空ディレクトリだけが残る。
        if info is None:
            if any(path.iterdir()):
                raise ConfigError("一時領域の所有の印がありません")
        elif info.st_size != len(token) or marker.read_bytes() != token.encode("ascii"):
            raise ConfigError("一時領域の所有の印が一致しません")
        _check_contents(path)
        pending.append(path)

    for path in pending:
        if _id(area) != owner.get("area") or _id(path) != owner.get(path.name):
            raise ConfigError("掃除中に一時領域が差し替えられました")
        for entry in path.iterdir():
            if entry.name != _MARKER:
                if entry.is_dir():
                    shutil.rmtree(entry)
                else:
                    entry.unlink()
        (path / _MARKER).unlink(missing_ok=True)
        path.rmdir()
