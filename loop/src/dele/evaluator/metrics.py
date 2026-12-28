"""指標（ADR-003 §5、spec §4）。指標はゲートではないので、測れなくても判定には影響させない。"""

import os
import re
import shutil
import statistics
import stat
from collections.abc import Callable, Sequence
from pathlib import Path

from dele.evaluator.gates import Session, step_reason
from dele.evaluator.model import JsonObject, JsonValue

REBUILD_TOUCH = ("fav", "src", "lint.rs")
_TARGET_BREAKDOWN = (("debug", "deps"), ("debug", "build"), ("debug", "incremental"))


def dir_size(path: Path) -> int | None:
    """ディレクトリの中のファイルの大きさの合計（リンクとジャンクションはたどらない）。無ければ ``None``。

    Windows の ``os.walk`` は ``followlinks=False`` でもジャンクションの中に入るので、自分で除く。
    cargo が作るハードリンクは二重に数える（2026-12-09 のベースライン計測と同じ数え方）。
    """
    if not path.is_dir():
        return None
    total = 0
    for root, dirs, names in os.walk(path, followlinks=False):
        dirs[:] = [name for name in dirs if not _is_link(os.path.join(root, name))]
        for name in names:
            try:
                total += os.lstat(os.path.join(root, name)).st_size
            except OSError:
                pass
    return total


def _is_link(path: str) -> bool:
    return os.path.islink(path) or os.path.isjunction(path)


def file_size(path: Path) -> int | None:
    try:
        return path.stat().st_size
    except OSError:
        return None


def count_packages(lock_file: Path) -> int | None:
    """``Cargo.lock`` の ``[[package]]`` の数。"""
    try:
        text = lock_file.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None
    return sum(1 for line in text.splitlines() if line.strip() == "[[package]]")


def free_bytes(path: Path) -> int | None:
    """``path`` のあるドライブの空き。"""
    try:
        return shutil.disk_usage(path.anchor or path).free
    except OSError:
        return None


def samples_json(values: Sequence[float], errors: Sequence[str]) -> JsonObject:
    rounded: list[JsonValue] = [round(value, 1) for value in values]
    median: JsonValue = round(statistics.median(values), 1) if values else None
    return {"samples": rounded, "median": median, "errors": list(errors)}


def measure_clean_builds(session: Session, count: int, *, run_id: str) -> tuple[JsonObject, list[JsonValue]]:
    """使い捨ての target で ``cargo build --locked`` を ``count`` 回測る。測るたびにその target を消す。

    戻り値は（所要時間、各回の target の容量）。
    """
    seconds: list[float] = []
    errors: list[str] = []
    sizes: list[JsonValue] = []
    for number in range(1, count + 1):
        target = session.request.target_root / f"clean-{run_id}-{number}"
        try:
            # 毎回新しく作る。既にあれば（前の実行の残りなど）、自分で作ったものでないので消さずに誤りにする
            target.mkdir(parents=True, exist_ok=False)
        except OSError as error:
            errors.append(f"{number} 回目: 使い捨ての target を作れません: {error.strerror or error}")
            sizes.append(None)
            continue
        try:
            step = session.run(
                f"metric-clean-build-{number}", [*session.context.tools.cargo, "build", "--locked"], cwd=session.fav_dir, target_dir=target
            )
            sizes.append(dir_size(target))
        finally:
            # Ctrl+C で抜けるときも消す（1 回で約 5.6 GB。評価器は --target-dir そのものは消さないので、残すと溜まる）
            removal_error = remove_tree(target)
        if step.ok:
            seconds.append(step.seconds)
        else:
            errors.append(f"{number} 回目: {step_reason(step)}")
        if removal_error is not None:
            errors.append(f"{number} 回目: 使い捨ての target を消せません: {removal_error}")
    return samples_json(seconds, errors), sizes


def measure_rebuilds(session: Session, count: int) -> JsonObject:
    """``fav/src/lint.rs`` の更新時刻を今にしてから ``cargo build --locked`` を ``count`` 回測る。"""
    touched = session.candidate_root.joinpath(*REBUILD_TOUCH)
    seconds: list[float] = []
    errors: list[str] = []
    for number in range(1, count + 1):
        try:
            os.utime(touched, None)
        except OSError as error:
            errors.append(f"{number} 回目: {'/'.join(REBUILD_TOUCH)} の更新時刻を変えられません: {error.strerror or error}")
            continue
        step = session.cargo(f"metric-rebuild-{number}", "build", "--locked")
        if not step.ok:
            errors.append(f"{number} 回目: {step_reason(step)}")
        elif not re.search(r"^[ \t]*Compiling fav v[0-9]", session.log(step), re.MULTILINE):
            errors.append(f"{number} 回目: ログに Compiling fav v がありません")
        else:
            seconds.append(step.seconds)
    return samples_json(seconds, errors)


def target_breakdown(target: Path) -> JsonObject:
    return {"/".join(parts): dir_size(target.joinpath(*parts)) for parts in _TARGET_BREAKDOWN}


def remove_tree(path: Path) -> str | None:
    """評価器が作ったディレクトリを消す。消せなければ理由を返す。

    Python 3.14 の ``shutil.rmtree`` は、ジャンクションとシンボリックリンクをたどらずにリンクだけを消す。
    読み取り専用のファイルは書き込みを許してから消し直す。
    """
    failures: list[str] = []

    def retry(function: Callable[..., object], name: str, error: BaseException) -> None:
        try:
            os.chmod(name, stat.S_IWRITE)
            function(name)
        except OSError as retry_error:
            failures.append(f"{name}: {retry_error.strerror or retry_error or error}")

    shutil.rmtree(path, onexc=retry)
    if failures:
        return f"{len(failures)} 件（最初: {failures[0]}）"
    return None
