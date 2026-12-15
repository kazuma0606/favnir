"""指標の部品（容量、使い捨ての target の削除）。"""

import os
import stat
from pathlib import Path

from support import make_dir_link

from dele.evaluator.metrics import count_packages, dir_size, remove_tree


def test_dir_size_does_not_follow_links_or_junctions(tmp_path: Path) -> None:
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "big.bin").write_bytes(b"\0" * 5000)
    root = tmp_path / "root"
    (root / "sub").mkdir(parents=True)
    (root / "small.bin").write_bytes(b"\0" * 10)
    (root / "sub" / "more.bin").write_bytes(b"\0" * 20)
    make_dir_link(root / "link", outside)

    assert dir_size(root) == 30
    assert dir_size(tmp_path / "missing") is None


def test_remove_tree_removes_the_link_but_not_its_target(tmp_path: Path) -> None:
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "keep.txt").write_text("keep", encoding="utf-8")
    target = tmp_path / "clean-1"
    target.mkdir()
    make_dir_link(target / "link", outside)

    assert remove_tree(target) is None
    assert not target.exists()
    assert (outside / "keep.txt").read_text(encoding="utf-8") == "keep"


def test_remove_tree_removes_read_only_files(tmp_path: Path) -> None:
    target = tmp_path / "clean-1"
    target.mkdir()
    locked = target / "locked.txt"
    locked.write_text("x", encoding="utf-8")
    os.chmod(locked, stat.S_IREAD)

    assert remove_tree(target) is None
    assert not target.exists()


def test_count_packages(tmp_path: Path) -> None:
    lock = tmp_path / "Cargo.lock"
    lock.write_text('version = 3\n\n[[package]]\nname = "a"\n\n[[package]]\nname = "b"\n', encoding="utf-8")

    assert count_packages(lock) == 2
    assert count_packages(tmp_path / "missing.lock") is None
