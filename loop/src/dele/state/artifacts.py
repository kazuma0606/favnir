"""内容で名前を決める成果物。参照を確定するのは後続の DB トランザクション。"""

import hashlib
import io
import os
import shutil
import uuid
from collections.abc import Callable
from pathlib import Path
from typing import BinaryIO

from dele.errors import ConfigError
from dele.state.location import StateLocation, check_directory, check_file, retry_permission, sync_directory
from dele.state.model import MAX_ARTIFACT_SIZE, ArtifactRef, validate_digest, validate_name

CHUNK_SIZE = 1024 * 1024
SIZE_LIMIT = MAX_ARTIFACT_SIZE


class ArtifactTooLarge(Exception):
    """成果物が 1 件の上限を超えた。"""


class ArtifactMissing(Exception):
    """参照先が無いか、参照と一致しない。"""


class ArtifactStore:
    def __init__(
        self, location: StateLocation, *, after_tmp: Callable[[], None] | None = None,
        after_placed: Callable[[], None] | None = None,
    ):
        self.root = location.path / "artifacts"
        self.after_tmp = after_tmp
        self.after_placed = after_placed

    def path_of(self, sha256: str) -> Path:
        validate_digest(sha256)
        return self.root / "sha256" / sha256[:2] / sha256

    def put_bytes(self, data: bytes, name: str) -> ArtifactRef:
        with io.BytesIO(data) as stream:
            return self._put(stream, name)

    def put_file(self, path: Path, name: str) -> ArtifactRef:
        with path.open("rb") as stream:
            return self._put(stream, name)

    def _put(self, stream: BinaryIO, name: str) -> ArtifactRef:
        validate_name(name)
        for directory in (self.root, self.root / "tmp", self.root / "sha256"):
            if not check_directory(directory):
                raise ConfigError(f"成果物のディレクトリがありません: {directory}")
        tmp = self.root / "tmp" / f"{uuid.uuid7().hex}.part"
        size = 0
        digest = hashlib.sha256()
        owned = False
        try:
            with tmp.open("xb") as target:
                owned = True
                while chunk := stream.read(CHUNK_SIZE):
                    size += len(chunk)
                    if size > SIZE_LIMIT:
                        raise ArtifactTooLarge(f"成果物が上限の {SIZE_LIMIT} バイトを超えました: {name}")
                    digest.update(chunk)
                    target.write(chunk)
                target.flush()
                os.fsync(target.fileno())
            if self.after_tmp:
                self.after_tmp()
            ref = ArtifactRef(digest.hexdigest(), size, name)
            dest = self.path_of(ref.sha256)
            if not check_directory(dest.parent):
                dest.parent.mkdir(exist_ok=True)
                check_directory(dest.parent)
                sync_directory(dest.parent.parent)
            info = check_file(dest, single=False)
            if info is not None and info.st_size == size and self._hash(dest) == ref.sha256:
                retry_permission(tmp.unlink)
            else:
                retry_permission(lambda: os.replace(tmp, dest))
                sync_directory(dest.parent)
            owned = False
            if self.after_placed:
                self.after_placed()
            return ref
        finally:
            if owned:
                retry_permission(lambda: tmp.unlink(missing_ok=True))

    @staticmethod
    def _hash(path: Path) -> str:
        with path.open("rb") as source:
            return hashlib.file_digest(source, "sha256").hexdigest()

    def check(self, ref: ArtifactRef) -> Path:
        """追記時の安い検査。全件のハッシュは verify が照合する。"""
        path = self.path_of(ref.sha256)
        for directory in (self.root, self.root / "sha256", path.parent):
            if not check_directory(directory):
                raise ArtifactMissing(f"成果物がありません: {ref.name}")
        info = check_file(path, single=False)
        if info is None:
            raise ArtifactMissing(f"成果物がありません: {ref.name}")
        if info.st_size != ref.size:
            raise ArtifactMissing(f"成果物の大きさが違います: {ref.name}")
        return path

    def verify_file(self, ref: ArtifactRef) -> None:
        if self._hash(self.check(ref)) != ref.sha256:
            raise ArtifactMissing(f"成果物の SHA-256 が違います: {ref.name}")

    def copy_verified(self, ref: ArtifactRef, output: BinaryIO) -> None:
        """検証が終わる前には出力しない。パスを開き直さず同じファイルから転送する。"""
        with self.check(ref).open("rb") as source:
            if os.fstat(source.fileno()).st_size != ref.size or hashlib.file_digest(source, "sha256").hexdigest() != ref.sha256:
                raise ArtifactMissing(f"成果物の内容が違います: {ref.name}")
            source.seek(0)
            shutil.copyfileobj(source, output, length=CHUNK_SIZE)
        output.flush()
