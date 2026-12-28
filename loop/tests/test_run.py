"""result.json を書く処理（v0.2.1 の spec 決めること 2）。"""

import json
from pathlib import Path

import pytest
from support import PathArg, Replace, replace_result_with

from dele.evaluator.model import EvalResult
from dele.evaluator.run import RESULT_FILE, write_result


def empty_result() -> EvalResult:
    return EvalResult(
        dele_version="0.0.0",
        run_id="r",
        started_at="s",
        finished_at="f",
        requested_gates=(),
        paths={},
        evaluator={},
        candidate={},
        environment={},
        gates=(),
        metrics={},
    )


def test_write_result_leaves_no_partial_file(tmp_path: Path) -> None:
    path = write_result(empty_result(), tmp_path)

    assert json.loads(path.read_text(encoding="utf-8"))["schema"] == "dele.eval/1"
    assert sorted(child.name for child in tmp_path.iterdir()) == [RESULT_FILE]


@pytest.mark.parametrize("error", [OSError("書けない"), KeyboardInterrupt()])
def test_failure_before_replacing_leaves_nothing(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, error: BaseException) -> None:
    def fail(_original: Replace, _src: PathArg, _dst: PathArg) -> None:
        raise error

    replace_result_with(monkeypatch, fail)

    with pytest.raises(type(error)):
        write_result(empty_result(), tmp_path)

    assert list(tmp_path.iterdir()) == []


def test_interrupt_right_after_replacing_keeps_the_complete_result(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def replace_then_interrupt(original: Replace, src: PathArg, dst: PathArg) -> None:
        original(src, dst)
        raise KeyboardInterrupt  # 一時ファイルは既に無い。後片付けがこの KeyboardInterrupt を隠さない

    replace_result_with(monkeypatch, replace_then_interrupt)

    with pytest.raises(KeyboardInterrupt):
        write_result(empty_result(), tmp_path)

    assert sorted(child.name for child in tmp_path.iterdir()) == [RESULT_FILE]
    assert json.loads((tmp_path / RESULT_FILE).read_text(encoding="utf-8"))["run_id"] == "r"


def test_failed_sync_does_not_publish_result(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    previous = tmp_path / RESULT_FILE
    previous.write_bytes(b"earlier")

    def no_space(_fd: int) -> None:
        raise OSError("同期失敗")

    monkeypatch.setattr("os.fsync", no_space)
    with pytest.raises(OSError, match="同期失敗"):
        write_result(empty_result(), tmp_path)
    assert previous.read_bytes() == b"earlier"
    assert list(tmp_path.iterdir()) == [previous]


def test_existing_partial_is_not_overwritten_or_removed(tmp_path: Path) -> None:
    other = tmp_path / f"{RESULT_FILE}.tmp"
    other.write_bytes(b"not ours")
    with pytest.raises(FileExistsError):
        write_result(empty_result(), tmp_path)
    assert other.read_bytes() == b"not ours"
    assert not (tmp_path / RESULT_FILE).exists()
