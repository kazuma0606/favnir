"""実験用 Ollama 専用の HTTP。プロキシ、名前解決、転送、再送は使わない。"""

import http.client
import json
import re
import socket
import time
from collections.abc import Generator
from dataclasses import dataclass
from typing import TYPE_CHECKING, override

from dele.evaluator.model import JsonObject
from dele.resources.budget import POLL_SECONDS, ResourceStop
from dele.resources.process import check_budget
from dele.worker.model import WorkerTimeout, validate_timeout

if TYPE_CHECKING:
    from _typeshed import WriteableBuffer

_HOST = "127.0.0.1"
_PORT = 11435
_MAX_BODY = 8 * 1024 * 1024
_MAX_WIRE = 16 * 1024 * 1024


@dataclass(frozen=True)
class Deadline:
    end: float

    @classmethod
    def start(cls, seconds: float) -> "Deadline":
        validate_timeout(seconds)
        return cls(time.monotonic() + seconds)

    def remaining(self) -> float:
        check_budget()
        left = self.end - time.monotonic()
        if left <= 0:
            raise WorkerTimeout()
        return left


def invalid() -> ResourceStop:
    return ResourceStop("ollama", "実験用 Ollama の通信または応答を確認できません")


class _LimitedSocket(socket.socket):
    """HTTP ヘッダー、チャンクの境界、本文のどの読み取りでも同じ期限を使う。"""

    def __init__(self, deadline: Deadline) -> None:
        super().__init__(socket.AF_INET, socket.SOCK_STREAM)
        self.deadline = deadline
        self.received = 0

    @override
    def recv_into(self, buffer: "WriteableBuffer", nbytes: int = 0, flags: int = 0) -> int:
        while True:
            self.settimeout(min(POLL_SECONDS, self.deadline.remaining()))
            try:
                count = super().recv_into(buffer, nbytes, flags)
            except TimeoutError:
                continue
            self.received += count
            if self.received > _MAX_WIRE:
                raise invalid()
            return count


class _Loopback(http.client.HTTPConnection):
    def __init__(self, deadline: Deadline) -> None:
        super().__init__(_HOST, _PORT)
        self.deadline = deadline

    @override
    def connect(self) -> None:
        self.sock = _LimitedSocket(self.deadline)
        self.sock.settimeout(min(2.0, self.deadline.remaining()))
        self.sock.connect((_HOST, _PORT))


def _validate(response: http.client.HTTPResponse, stream: bool) -> None:
    media = "application/x-ndjson" if stream else "application/json"
    headers = response.headers
    lengths = headers.get_all("Content-Length", [])
    transfers = headers.get_all("Transfer-Encoding", [])
    if (response.status != 200 or len(headers.get_all("Content-Type", [])) != 1
            or headers.get_content_type() != media or headers.get("Content-Encoding", "identity") != "identity"
            or len(headers.get_all("Content-Encoding", [])) > 1
            or len(lengths) > 1 or len(transfers) > 1 or (lengths and transfers)
            or (lengths and not re.fullmatch(r"[0-9]+", lengths[0]))
            or (transfers and not response.chunked) or (lengths and response.length is None)):
        raise invalid()


def _blocks(response: http.client.HTTPResponse) -> Generator[bytes]:
    if not response.chunked:
        while block := response.read1(65536):
            yield block
        if response.length:
            raise invalid()
        return
    # HTTPResponse.read1 はチャンクの後の 2 バイトを無条件に捨て、
    # 最後の空行が欠けた EOF も認める。専用サーバーの単純な形式に絞って検査する。
    stream = response.fp
    while True:
        line = stream.readline(32)
        if not re.fullmatch(rb"[0-9a-fA-F]{1,16}\r\n", line):
            raise invalid()
        left = int(line, 16)
        if left == 0:
            if stream.read(2) != b"\r\n":
                raise invalid()
            return
        while left:
            block = stream.read1(min(left, 65536))
            if not block:
                raise invalid()
            yield block
            left -= len(block)
        if stream.read(2) != b"\r\n":
            raise invalid()


def exchange(path: str, data: JsonObject | None, deadline: Deadline) -> Generator[bytes]:
    """1 要求だけを送る。受信上限を超える前に確定したレコードは呼び出し側で保持する。"""
    if (data is None and path not in ("/api/version", "/api/tags", "/api/ps")) or (
        data is not None and path != "/api/chat"
    ):
        raise invalid()
    deadline.remaining()
    body = json.dumps(data, allow_nan=False, ensure_ascii=False).encode("utf-8") if data is not None else None
    connection = _Loopback(deadline)
    try:
        headers = {"Connection": "close", "Accept-Encoding": "identity"}
        if body is not None:
            headers["Content-Type"] = "application/json"
        connection.request("GET" if body is None else "POST", path, body=body, headers=headers)
        with connection.getresponse() as response:
            _validate(response, data is not None and data.get("stream") is True)
            size = 0
            for block in _blocks(response):
                deadline.remaining()
                size += len(block)
                if size > _MAX_BODY:
                    raise invalid()
                yield block
            deadline.remaining()
    except WorkerTimeout:
        raise
    except (http.client.HTTPException, OSError, ValueError, OverflowError) as error:
        deadline.remaining()
        raise invalid() from error
    finally:
        connection.close()
