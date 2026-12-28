"""評価器の終了後に専有した領域だけを片付ける。"""

from pathlib import Path

import pytest
from support import make_dir_link

from dele.controller.area import create_area, remove_temporary
from dele.errors import ConfigError


STEP = "step-abcd"


def test_preserve_evidence_and_other_attempts_even_on_second_cleanup(tmp_path: Path) -> None:
    area, ownership = create_area(tmp_path, STEP)
    other, _ = create_area(tmp_path, "step-efgh")
    (area / "out").mkdir()
    result = area / "out/result.json"
    result.write_bytes(b"evidence")
    (area / "target/fav").mkdir()
    (area / "target/fav/build").write_bytes(b"build")
    (area / "tmp/test").write_bytes(b"temporary")
    for _ in range(2):
        remove_temporary(tmp_path, STEP, ownership)
        assert not (area / "target").exists() and not (area / "tmp").exists()
        assert result.read_bytes() == b"evidence"
        assert (other / "target").is_dir() and (other / "tmp").is_dir()


@pytest.mark.parametrize("part", ["e", "e/step-abcd", "e/step-abcd/target", "e/step-abcd/tmp"])
def test_parent_or_directory_replaced(tmp_path: Path, part: str) -> None:
    area, ownership = create_area(tmp_path, STEP)
    original = tmp_path / part
    original.rename(tmp_path / "saved")
    original.mkdir()
    data = original / "external"
    data.write_bytes(b"other")
    with pytest.raises(ConfigError):
        remove_temporary(tmp_path, STEP, ownership)
    assert data.read_bytes() == b"other"
    if part.endswith("tmp"):
        assert (area / "target").exists()  # 両方を確認し終えるまでは消さない。


def test_same_directory_without_its_token_is_not_accepted(tmp_path: Path) -> None:
    area, ownership = create_area(tmp_path, STEP)
    for marker in (area / "target").iterdir():
        marker.write_bytes(b"different")
    with pytest.raises(ConfigError):
        remove_temporary(tmp_path, STEP, ownership)
    assert (area / "target").is_dir()


def test_partial_cleanup_can_be_repeated(tmp_path: Path) -> None:
    area, ownership = create_area(tmp_path, STEP)
    target = area / "target"
    for marker in target.iterdir():
        marker.unlink()
    target.rmdir()
    remove_temporary(tmp_path, STEP, ownership)
    assert not (area / "tmp").exists()


def test_link_in_a_child_cannot_redirect_cleanup(tmp_path: Path) -> None:
    area, ownership = create_area(tmp_path, STEP)
    outside = tmp_path / "outside"
    outside.mkdir()
    data = outside / "data"
    data.write_bytes(b"external")
    link = area / "tmp/link"
    make_dir_link(link, outside)
    with pytest.raises(ConfigError):
        remove_temporary(tmp_path, STEP, ownership)
    assert (area / "target").is_dir() and data.read_bytes() == b"external"
