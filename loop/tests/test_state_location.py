"""保存先の境界と初期化。目印や DB を開く前に検査する。"""

import json
import os
import shutil
import sqlite3
import stat
import sys
from contextlib import closing
from dataclasses import replace
from pathlib import Path

import pytest

from dele.config import Config, resolve_config
from dele.errors import ConfigError
from dele.state.init import init_store
from dele.state.store import StateWriter, read_state, verify
from dele.state.model import Event, EventKind
from dele.state.location import (
    MARKER, PENDING, StateContext, check_entries, check_initial_contents, check_location, default_state_context,
    is_name_surrogate, open_location, read_marker, write_marker,
)


def config(path: Path) -> Config:
    return resolve_config(cli_state_dir=str(path), config_path=None, env={}, cwd=path.parent,
                          platform=sys.platform, home=Path.home, repo_root=None)


def context(root: Path) -> StateContext:
    return StateContext({}, lambda: root / "home", default_state_context().now)


def link_to(link: Path, target: Path, *, directory: bool = False) -> None:
    try:
        link.symlink_to(target, target_is_directory=directory)
    except OSError:
        pytest.skip("シンボリックリンクを作成できない")


def junction(link: Path, target: Path) -> None:
    if sys.platform == "win32":
        import _winapi
        _winapi.CreateJunction(str(target), str(link))
    else:
        pytest.skip("Windows のジャンクション")


def test_reject_root_and_repository_in_both_directions(tmp_path: Path) -> None:
    ctx = context(tmp_path)
    with pytest.raises(ConfigError, match="規則 1"):
        check_location(config(Path(tmp_path.anchor)), ctx)
    repo = tmp_path / "repo"
    for path in (repo, repo / "inside", tmp_path):
        with pytest.raises(ConfigError, match="規則 3"):
            check_location(replace(config(path), repo_root=repo), context(tmp_path.parent))
    with pytest.raises(ConfigError, match="規則 3"):
        check_location(replace(config(tmp_path / "git" / "inside"), git_dirs=(tmp_path / "git",)), ctx)


@pytest.mark.parametrize("key", ["ホーム", "LOCALAPPDATA", "XDG_STATE_HOME", "TEMP", "TMP"])
def test_protected_location_and_ancestor(tmp_path: Path, key: str) -> None:
    place = tmp_path / "protected" / "dir"
    ctx = replace(context(tmp_path), home=lambda: place, env={}) if key == "ホーム" else replace(
        context(tmp_path), env={key: str(place)}
    )
    for path in (place, place.parent):
        with pytest.raises(ConfigError, match="規則 2.*" + key):
            check_location(config(path), ctx)
    check_location(config(place / "dele"), ctx)
    check_location(config(place), replace(ctx, env={key: ""}, home=lambda: Path("relative")))
    check_location(config(place), replace(ctx, env={key: "relative"}, home=lambda: Path("relative")))


def test_reject_file_and_unreadable_part(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = tmp_path / "store"
    path.touch()
    cfg = config(path)
    with pytest.raises(ConfigError, match="規則 5"):
        check_location(cfg, context(tmp_path))
    original = os.lstat

    def deny(name: str | Path, *, dir_fd: int | None = None) -> os.stat_result:
        if name == path:
            raise PermissionError("拒否")
        return original(name, dir_fd=dir_fd)

    monkeypatch.setattr(os, "lstat", deny)
    with pytest.raises(ConfigError, match="lstat.*store"):
        check_location(cfg, context(tmp_path))


def test_reject_symlink_even_before_dotdot(tmp_path: Path) -> None:
    target = tmp_path / "target"
    target.mkdir()
    link = tmp_path / "other"
    link_to(link, target, directory=True)
    for path in (link / "store", link / ".." / "store", tmp_path / "missing" / ".." / "other" / "store"):
        with pytest.raises(ConfigError, match="規則 4.*リンク"):
            check_location(config(path), context(tmp_path))


def test_reparse_tags_distinguish_links_from_cloud_placeholders() -> None:
    attributes = stat.FILE_ATTRIBUTE_REPARSE_POINT | stat.FILE_ATTRIBUTE_DIRECTORY
    assert is_name_surrogate(attributes, 0xA0000003)  # IO_REPARSE_TAG_MOUNT_POINT
    assert is_name_surrogate(attributes, 0xA000000C)  # IO_REPARSE_TAG_SYMLINK
    assert not is_name_surrogate(attributes, 0x9000001A)  # IO_REPARSE_TAG_CLOUD
    assert not is_name_surrogate(stat.FILE_ATTRIBUTE_DIRECTORY, 0xA0000003)


def test_junction_in_path_or_entries(tmp_path: Path) -> None:
    target = tmp_path / "target"
    target.mkdir()
    link = tmp_path / "artifacts"
    junction(link, target)
    for path in (link / "store", link / ".." / "store"):
        with pytest.raises(ConfigError, match="規則 4.*リンク"):
            check_location(config(path), context(tmp_path))
    with pytest.raises(ConfigError, match="リンク.*artifacts"):
        check_entries(tmp_path)


@pytest.mark.parametrize("name", [MARKER, PENDING, "lock", "state.db", "state.db-wal", "state.db-shm", "state.db-journal"])
def test_control_files_must_not_be_hardlinks(tmp_path: Path, name: str) -> None:
    store = tmp_path / "store"
    store.mkdir()
    target = tmp_path / "outside"
    target.write_bytes(b"outside")
    (store / name).hardlink_to(target)
    with pytest.raises(ConfigError, match="ハードリンク"):
        check_entries(store)
    assert target.read_bytes() == b"outside"


def test_reject_symlink_lock_and_directories(tmp_path: Path) -> None:
    lock = tmp_path / "lock"
    link_to(lock, tmp_path / "absent")
    with pytest.raises(ConfigError, match="リンク.*lock"):
        check_initial_contents(tmp_path)
    lock.unlink()
    (tmp_path / "state.db").mkdir()
    with pytest.raises(ConfigError, match="通常のファイル.*state.db"):
        check_entries(tmp_path)


def test_recognize_only_init_remnants(tmp_path: Path) -> None:
    check_initial_contents(tmp_path)
    (tmp_path / PENDING).write_bytes(b"partial")
    check_initial_contents(tmp_path)
    lock = tmp_path / "lock"
    lock.touch()
    check_initial_contents(tmp_path)
    lock.write_bytes(b"other")
    with pytest.raises(ConfigError, match="0 バイト"):
        check_initial_contents(tmp_path)
    lock.unlink()
    (tmp_path / "other").touch()
    with pytest.raises(ConfigError, match="空でない"):
        check_initial_contents(tmp_path)
    assert not lock.exists()


@pytest.mark.parametrize("invalid", [b"{{", b"[]", b"x" * 16385, b"\xff", b"{}"])
def test_invalid_marker(tmp_path: Path, invalid: bytes) -> None:
    (tmp_path / MARKER).write_bytes(invalid)
    with pytest.raises(ConfigError, match="目印"):
        read_marker(tmp_path)


def test_marker_identity_and_format(tmp_path: Path) -> None:
    path = tmp_path / "store"
    path.mkdir()
    ctx = context(tmp_path)
    (path / PENDING).write_bytes(b"partial")
    location = write_marker(path, ctx)
    assert read_marker(path) == location
    assert not (path / PENDING).exists()
    other = tmp_path / "copy"
    shutil.copytree(path, other)
    with pytest.raises(ConfigError, match="作られた場所"):
        open_location(config(other), ctx)
    marker = path / MARKER
    for key, value in (("format", "dele.state/2"), ("extra", "1"), ("store_id", "bad"), ("created_at", "not-utc")):
        marker.write_text(json.dumps({**location.meta, "path": str(path), key: value}), encoding="utf-8", newline="\n")
        with pytest.raises(ConfigError, match="目印"):
            read_marker(path)
    shutil.copyfile(other / MARKER, marker)
    assert read_marker(path) == location


def test_init_and_verify_special_path_twice(tmp_path: Path) -> None:
    ctx = context(tmp_path)
    cfg = config(tmp_path / "日本語 # 100%")
    result = init_store(cfg, ctx)
    assert result.status == "created"
    loc = open_location(cfg, ctx)
    assert loc == result.location
    with StateWriter.open(loc, ctx) as writer:
        writer.append(Event("run-data", kind=EventKind.RUN_STARTED, event_id="run-data:started",
                            payload={"base_commit": "1" * 40, "roadmap": "本番", "dele_version": "1"}))
    second = init_store(cfg, ctx)
    assert second.status == "existing" and loc == second.location
    assert verify(loc).ok and read_state(loc).count == 1
    (loc.path / "artifacts" / "tmp").rmdir()
    assert init_store(cfg, ctx).status == "completed"
    assert verify(loc).ok


def test_missing_parent_foreign_directory_and_remnants(tmp_path: Path) -> None:
    ctx = context(tmp_path)
    path = tmp_path / "parent" / "store"
    cfg = config(path)
    with pytest.raises(ConfigError, match="親のディレクトリ"):
        init_store(cfg, ctx)
    assert not path.parent.exists()
    with pytest.raises(ConfigError, match="dele state init で作ってください"):
        open_location(cfg, ctx)
    path.mkdir(parents=True)
    (path / "other").touch()
    with pytest.raises(ConfigError, match="空でない"):
        init_store(cfg, ctx)
    assert list(path.iterdir()) == [path / "other"]
    (path / "other").unlink()
    (path / PENDING).write_bytes(b"partial")
    with pytest.raises(ConfigError, match="やり直して"):
        open_location(cfg, ctx)
    (path / "lock").touch()
    assert init_store(cfg, ctx).status == "created"
    assert not (path / PENDING).exists()


@pytest.mark.parametrize("kind", ["absent", "empty", "no_schema"])
def test_init_continues_after_marker(tmp_path: Path, kind: str) -> None:
    ctx = context(tmp_path)
    path = tmp_path / "store"
    path.mkdir()
    cfg = config(path)
    loc = write_marker(path, ctx)
    if kind == "empty":
        loc.database.touch()
    if kind == "no_schema":
        with closing(sqlite3.connect(loc.database)) as db:
            db.execute("CREATE TABLE partial(x)")
            db.execute("DROP TABLE partial")
    with pytest.raises(ConfigError, match="やり直して"):
        read_state(open_location(cfg, ctx))
    result = init_store(cfg, ctx)
    assert result.status == "completed" and result.location == loc
    assert verify(loc).ok


def test_recheck_repository_after_creation(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    cfg = replace(config(tmp_path / "state"), repo_root=repo)

    def alias_repo(path: Path) -> None:
        link_to(repo, path, directory=True)

    with pytest.raises(ConfigError, match="規則 3.*消しません"):
        init_store(cfg, context(tmp_path), after_mkdir=alias_repo)
    assert cfg.state_dir.exists() and not list(cfg.state_dir.iterdir())


@pytest.mark.parametrize("use_junction", [False, True])
def test_recheck_parent_swap_on_init_and_open(tmp_path: Path, use_junction: bool) -> None:
    ctx = context(tmp_path)
    parent = tmp_path / "sub"
    parent.mkdir()
    cfg = config(parent / "store")
    moved = tmp_path / "moved"

    def swap(_path: Path) -> None:
        parent.rename(moved)
        if use_junction:
            junction(parent, moved)
        else:
            link_to(parent, moved, directory=True)

    with pytest.raises(ConfigError, match="規則 4.*消しません"):
        init_store(cfg, ctx, after_mkdir=swap)
    assert (moved / "store").exists() and not list((moved / "store").iterdir())
    with pytest.raises(ConfigError, match="規則 4"):
        init_store(config(parent / "store"), ctx)
    if use_junction:
        parent.rmdir()
    else:
        parent.unlink()
    moved.rename(parent)
    loc = init_store(cfg, ctx).location
    swap(cfg.state_dir)
    with pytest.raises(ConfigError, match="規則 4"):
        open_location(config(parent / "store"), ctx)
    with pytest.raises(ConfigError, match="規則 4"):
        read_state(loc)
    with pytest.raises(ConfigError, match="規則 4"):
        with StateWriter.open(loc, ctx):
            pytest.fail("途中がリンクに変わった置き場を開けた")


def test_moved_store_and_backup_restored_at_original_location(tmp_path: Path) -> None:
    ctx = context(tmp_path)
    cfg = config(tmp_path / "store")
    original = init_store(cfg, ctx).location
    moved = tmp_path / "moved"
    original.path.rename(moved)
    with pytest.raises(ConfigError, match="作られた場所"):
        init_store(config(moved), ctx)
    shutil.copytree(moved, original.path)
    assert open_location(cfg, ctx) == original
    assert verify(original).ok


@pytest.mark.parametrize("name", [PENDING, "state.db"])
def test_init_never_overwrites_hardlinked_data(tmp_path: Path, name: str) -> None:
    root = tmp_path / "store"
    root.mkdir()
    ctx = context(tmp_path)
    if name == "state.db":
        write_marker(root, ctx)
    other = tmp_path / "other"
    other.write_bytes(b"protected")
    (root / name).hardlink_to(other)
    with pytest.raises(ConfigError, match="ハードリンク"):
        init_store(config(root), ctx)
    assert other.read_bytes() == b"protected" and not (root / "lock").exists()


def test_stale_location_never_creates_a_lock_in_an_unrelated_directory(tmp_path: Path) -> None:
    ctx = context(tmp_path)
    cfg = config(tmp_path / "store")
    old = init_store(cfg, ctx).location
    old.path.rename(tmp_path / "previous")
    old.path.mkdir()
    with pytest.raises(ConfigError, match="目印"):
        with StateWriter.open(old, ctx):
            pytest.fail("置き換わった場所に書き手のロックを残した")
    assert not list(old.path.iterdir())
    new = init_store(cfg, ctx).location
    assert old.store_id != new.store_id
    for reader in (read_state, verify):
        with pytest.raises(ConfigError, match="目印が変わりました"):
            reader(old)
    assert verify(new).ok
