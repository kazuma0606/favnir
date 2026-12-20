import hashlib
import os
from dataclasses import replace
from pathlib import Path

import pytest

from dele.errors import ConfigError
from dele.state import artifacts
from dele.state.artifacts import ArtifactMissing, ArtifactStore, ArtifactTooLarge
from dele.state.location import StateLocation
from dele.state.model import EventError


@pytest.fixture
def location(tmp_path: Path) -> StateLocation:
    for name in ("tmp", "sha256"):
        (tmp_path / "artifacts" / name).mkdir(parents=True)
    return StateLocation(tmp_path, "store-a", "time")


def test_identical_bytes_share_storage_even_with_other_name(location: StateLocation) -> None:
    store = ArtifactStore(location)
    data = b"abc" * 400000
    source = location.path / "data"
    source.write_bytes(data)
    ref = store.put_file(source, "eval/result.json")
    assert ref.sha256 == hashlib.sha256(data).hexdigest()
    assert ref.size == len(data)
    path = store.path_of(ref.sha256)
    assert path == store.root / "sha256" / ref.sha256[:2] / ref.sha256
    assert path.read_bytes() == data
    original = path.stat()
    assert store.put_bytes(data, "log") == replace(ref, name="log")
    assert os.path.samestat(original, path.stat())
    assert list((store.root / "tmp").iterdir()) == []
    store.verify_file(ref)


def test_missing_bad_size_and_hash_repair(location: StateLocation) -> None:
    store = ArtifactStore(location)
    ref = store.put_bytes(b"abc", "file")
    path = store.check(ref)
    path.write_bytes(b"xyz")
    with pytest.raises(ArtifactMissing, match="SHA-256"):
        store.verify_file(ref)
    assert store.put_bytes(b"abc", "file") == ref
    store.verify_file(ref)
    path.write_bytes(b"")
    with pytest.raises(ArtifactMissing, match="大きさ"):
        store.check(ref)
    store.put_bytes(b"abc", "file")
    assert path.read_bytes() == b"abc"
    path.unlink()
    with pytest.raises(ArtifactMissing, match="ありません"):
        store.check(ref)


def test_never_replace_link(location: StateLocation) -> None:
    store = ArtifactStore(location)
    ref = store.put_bytes(b"inside", "file")
    path = store.path_of(ref.sha256)
    outside = location.path / "other"
    outside.write_bytes(b"outside")
    path.unlink()
    try:
        path.symlink_to(outside)
    except OSError:
        pytest.skip("シンボリックリンクを作成できない")
    with pytest.raises(ConfigError, match="リンク"):
        store.put_bytes(b"inside", "file")
    assert outside.read_bytes() == b"outside" and path.is_symlink()
    assert not list((store.root / "tmp").iterdir())


@pytest.mark.parametrize("bad", [".", "..", "a/..", "./file", "a//b", "/absolute", "x/", "x" * 201, "x y", "a\\b"])
def test_logical_name(location: StateLocation, bad: str) -> None:
    store = ArtifactStore(location)
    with pytest.raises(EventError, match="名前"):
        store.put_bytes(b"", bad)
    with pytest.raises(EventError, match="sha256"):
        store.path_of(bad)


def test_limit_and_cleanup_only_our_own_file(location: StateLocation, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(artifacts, "SIZE_LIMIT", 3)
    monkeypatch.setattr(artifacts, "CHUNK_SIZE", 2)
    store = ArtifactStore(location)
    other = store.root / "tmp" / "old.part"
    other.touch()
    assert store.put_bytes(b"abc", "ok").size == 3
    with pytest.raises(ArtifactTooLarge, match="上限"):
        store.put_bytes(b"abcd", "bad")

    def interrupt() -> None:
        raise KeyboardInterrupt

    with pytest.raises(KeyboardInterrupt):
        ArtifactStore(location, after_tmp=interrupt).put_bytes(b"abc", "ok")
    assert list(other.parent.iterdir()) == [other]


def test_transient_replace_error(location: StateLocation, monkeypatch: pytest.MonkeyPatch) -> None:
    replace_file = os.replace
    tries = 0

    def flaky(source: Path, dest: Path) -> None:
        nonlocal tries
        tries += 1
        if tries <= 2:
            raise PermissionError
        replace_file(source, dest)

    monkeypatch.setattr(os, "replace", flaky)
    store = ArtifactStore(location)
    ref = store.put_bytes(b"", "empty")
    store.verify_file(ref)
    assert tries == 3
