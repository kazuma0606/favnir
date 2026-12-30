"""本物の HTTP のフレームと受信期限。接続先の差し替えは試験内の socket に限る。"""

import json
import socket
import threading
import time
from collections.abc import Generator
from contextlib import contextmanager
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

import pytest
from ollama_support import DIGEST, completion, encode, piece
from worker_support import REQUEST

from dele.evaluator.model import JsonObject
from dele.resources.budget import ResourceStop
from dele.worker.dependencies import MODEL
from dele.worker.local_http import Deadline, exchange
from dele.worker.ollama import InferenceStop, OllamaWorker
from dele.worker.model import WorkerTimeout


@contextmanager
def local_server(reply: bytes, *more: bytes, drip: bool = False) -> Generator[list[bytes]]:
    requests: list[bytes] = []
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        listener.settimeout(3)
        listener.listen()
        connect = socket.socket.connect

        def redirect(client: socket.socket, address: object) -> None:
            assert address == ("127.0.0.1", 11435)
            connect(client, listener.getsockname())

        def handle(data: bytes) -> None:
            with listener.accept()[0] as client:
                client.settimeout(3)
                buf = b""
                while b"\r\n\r\n" not in buf:
                    block = client.recv(4096)
                    if not block:
                        return
                    buf += block
                header, _, body = buf.partition(b"\r\n\r\n")
                length = next((int(s.split(b":")[1]) for s in header.splitlines()
                               if s.lower().startswith(b"content-length:")), 0)
                while len(body) < length:
                    block = client.recv(4096)
                    if not block:
                        return
                    body += block
                requests.append(header + b"\r\n\r\n" + body)
                try:
                    if drip:
                        for part in data:
                            client.sendall(bytes([part]))
                            time.sleep(0.01)
                    else:
                        client.sendall(data)
                except (BrokenPipeError, ConnectionResetError):
                    pass

        def serve() -> None:
            for data in (reply, *more):
                handle(data)

        server = threading.Thread(target=serve)
        with patch.object(socket.socket, "connect", redirect), patch("socket.getaddrinfo", side_effect=AssertionError):
            server.start()
            try:
                yield requests
            finally:
                server.join(4)
                assert not server.is_alive()


def test_chunked_and_split_utf8_on_fixed_loopback_without_proxy(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("HTTP_PROXY", "http://invalid.invalid")
    monkeypatch.setenv("OLLAMA_HOST", "http://invalid.invalid")
    reply = (b"HTTP/1.1 200 OK\r\nContent-Type: application/x-ndjson; charset=utf-8\r\n"
             b"Transfer-Encoding: chunked\r\n\r\n2\r\n\xe6\x97\r\n2\r\n\xa5\n\r\n0\r\n\r\n")
    with local_server(reply) as requests:
        body = b"".join(exchange("/api/chat", {"stream": True}, Deadline.start(3)))
    assert body == "日\n".encode()
    request, = requests
    assert request.startswith(b"POST /api/chat HTTP/1.1\r\n")
    assert b"Host: 127.0.0.1:11435\r\n" in request and b"Authorization" not in request


@pytest.mark.parametrize("reply", [
    b"HTTP/1.1 307 Temporary Redirect\r\nLocation: http://invalid.invalid/\r\n\r\n",
    b"HTTP/1.1 500 Error\r\nContent-Type: application/json\r\n\r\nSECRET",
    b"HTTP/1.1 200 OK\r\nContent-Type: text/html\r\n\r\n{}",
    b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: 3\r\n\r\n{}",
    b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: 2\r\nContent-Length: 3\r\n\r\n{}",
    b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nTransfer-Encoding: chunked\r\n\r\n2\r\n{}",
    b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nTransfer-Encoding: chunked\r\n\r\n2\r\n{}##0\r\n\r\n",
    b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nTransfer-Encoding: chunked\r\n\r\n2\r\n{}\r\n0\r\n",
    b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: +2\r\n\r\n{}",
])
def test_rejects_redirect_http_errors_and_incomplete_framing(reply: bytes) -> None:
    with local_server(reply) as requests, pytest.raises(ResourceStop) as caught:
        list(exchange("/api/version", None, Deadline.start(3)))
    assert len(requests) == 1 and "SECRET" not in str(caught.value)


def test_slow_headers_do_not_restart_timeout_per_byte() -> None:
    start = time.monotonic()
    with local_server(b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\n\r\n" + b" " * 200, drip=True):
        with pytest.raises(WorkerTimeout):
            list(exchange("/api/ps", None, Deadline.start(0.2)))
    assert time.monotonic() - start < 2


def test_model_management_is_not_a_transport_operation() -> None:
    with patch("socket.socket.connect", side_effect=AssertionError):
        invalid: list[tuple[str, JsonObject | None]] = [("/api/pull", {}), ("/api/tags", {}), ("/api/chat", None)]
        for path, data in invalid:
            with pytest.raises(ResourceStop):
                list(exchange(path, data, Deadline.start(2)))


@pytest.mark.parametrize("complete", [True, False])
def test_generation_and_release_on_local_http_with_a_missing_final_delimiter(complete: bool, tmp_path: Path) -> None:
    def document(data: JsonObject) -> bytes:
        body = encode(data)
        return (b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: "
                + str(len(body)).encode() + b"\r\n\r\n" + body)

    model: JsonObject = {"name": MODEL, "model": MODEL, "digest": DIGEST}
    version = document({"version": "0.40.21"})
    tags = document({"models": [model]})
    empty = document({"models": []})
    load = document({"model": MODEL, "done": True, "done_reason": "load"})
    active = document({"models": [{**model, "size_vram": 2**30, "context_length": 32768}]})
    body = piece("分割") + completion("応答\n")
    stream = (b"HTTP/1.1 200 OK\r\nContent-Type: application/x-ndjson\r\nTransfer-Encoding: chunked\r\n\r\n"
              + f"{len(body):x}\r\n".encode() + body + b"\r\n0\r\n")
    after = [empty, version, tags] if complete else []
    if complete:
        stream += b"\r\n"
    request = replace(REQUEST, model_id=MODEL, max_tokens=8192)
    worker = OllamaWorker({}, tmp_path)
    with (
        local_server(version, tags, empty, load, active, stream, *after) as sent,
        patch("dele.worker.ollama.inference_memory", return_value=13000),
    ):
        if complete:
            response = worker.generate(request, timeout_seconds=5)
            assert response.text == "分割応答\n" and response.model_digest == DIGEST
        else:
            with pytest.raises(InferenceStop) as error:
                worker.generate(request, timeout_seconds=5)
            assert not error.value.complete and error.value.response and error.value.response.text == "分割応答\n"
    assert worker.observed["released"] is complete
    paths = [raw.split(b" ", 2)[1] for raw in sent]
    assert paths == [b"/api/version", b"/api/tags", b"/api/ps", b"/api/chat", b"/api/ps", b"/api/chat"] + (
        [b"/api/ps", b"/api/version", b"/api/tags"] if complete else []
    )
    assert json.loads(sent[3].split(b"\r\n\r\n", 1)[1])["messages"] == []
    payload = json.loads(sent[5].split(b"\r\n\r\n", 1)[1])
    assert payload["messages"] == [{"role": m.role, "content": m.content} for m in request.messages]
    assert payload["keep_alive"] == 0 and payload["stream"] is True
