"""Ollama への 1 回分の要求と応答。ヘッダーやエラー本文を記録へ渡さない。"""

import json
import re
from collections.abc import Generator
from contextlib import closing
from dataclasses import dataclass, field
from typing import Never, cast

from dele.evaluator.model import JsonObject, JsonValue
from dele.resources.budget import ResourceStop
from dele.worker.dependencies import MODEL
from dele.worker.local_http import Deadline, exchange, invalid
from dele.worker.model import WorkerRequest, WorkerResponse

_MAX_LINE = 1024 * 1024
_MAX_RECORDS = 32768


def _pairs(items: list[tuple[str, JsonValue]]) -> JsonObject:
    doc = dict(items)
    if len(doc) != len(items):
        raise invalid()
    return doc


def _reject_number(_: str) -> Never:
    raise invalid()


def _object(value: JsonValue) -> JsonObject:
    if not isinstance(value, dict) or "error" in value:
        raise invalid()
    return value


def _decode(raw: bytes) -> JsonObject:
    try:
        return _object(cast(JsonValue, json.loads(
            raw.decode("utf-8"), object_pairs_hook=_pairs, parse_constant=_reject_number,
        )))
    except (ValueError, RecursionError, OverflowError) as error:
        raise invalid() from error


def _document(path: str, deadline: Deadline, data: JsonObject | None = None) -> JsonObject:
    with closing(exchange(path, data, deadline)) as stream:
        return _decode(b"".join(stream))


def _models(path: str, deadline: Deadline) -> list[JsonObject]:
    rows = _document(path, deadline).get("models")
    if not isinstance(rows, list):
        raise invalid()
    return [_object(item) for item in rows]


def _name(item: JsonObject) -> str:
    name = item.get("name")
    if not isinstance(name, str) or item.get("model", name) != name:
        raise invalid()
    return name


def _digest(item: JsonObject) -> str:
    value = item.get("digest")
    if not isinstance(value, str) or not re.fullmatch(r"(?:sha256:)?06c1097efce0[0-9a-f]{52}", value):
        raise ResourceStop("model", "実験用モデルの完全な digest を確認できません")
    return value.removeprefix("sha256:")


@dataclass(frozen=True, slots=True)
class Identity:
    version: str
    digest: str

    @classmethod
    def read(cls, deadline: Deadline) -> "Identity":
        version = _document("/api/version", deadline).get("version")
        if not isinstance(version, str) or len(version) > 64 or not re.fullmatch(r"\d+\.\d+\.\d+(?:[-+][0-9A-Za-z.-]+)?", version):
            raise invalid()
        matches = [row for row in _models("/api/tags", deadline) if _name(row) == MODEL]
        if len(matches) != 1:
            raise ResourceStop("model", "実験用モデルが一つに決まりません")
        return cls(version, _digest(matches[0]))

    def loaded(self, deadline: Deadline, num_ctx: int) -> int | None:
        rows = _models("/api/ps", deadline)
        if not rows:
            return None
        if len(rows) != 1 or _name(rows[0]) != MODEL or _digest(rows[0]) != self.digest:
            raise ResourceStop("model", "実験用サーバーで別のモデルが使われています")
        size = rows[0].get("size_vram")
        context = rows[0].get("context_length", num_ctx)
        if type(size) is not int or not 0 < size < 2**63 or type(context) is not int or context != num_ctx:
            raise ResourceStop("model", "ロードしたモデルの GPU 利用または文脈長が不正です")
        return size


def body(request: WorkerRequest, *, preload: bool) -> JsonObject:
    if (request.model_id != MODEL or request.num_ctx != 32768 or request.max_tokens != 8192
            or request.temperature != 0 or request.seed != 1):
        raise ResourceStop("model", "実験用モデルの生成設定が ADR-008 と一致しません")
    return {
        "model": MODEL, "stream": not preload, "keep_alive": "60s" if preload else 0,
        "messages": [] if preload else [{"role": m.role, "content": m.content} for m in request.messages],
        "options": {"num_ctx": request.num_ctx, "num_predict": request.max_tokens,
                    "temperature": request.temperature, "seed": request.seed},
    }


def load_model(request: WorkerRequest, deadline: Deadline) -> None:
    loaded = _document("/api/chat", deadline, body(request, preload=True))
    if loaded.get("model") != MODEL or loaded.get("done") is not True or loaded.get("done_reason") != "load":
        raise ResourceStop("model", "実験用モデルのロードを確認できません")


def _lines(stream: Generator[bytes]) -> Generator[bytes]:
    pending = b""
    for block in stream:
        *lines, pending = (pending + block).split(b"\n")
        for line in lines:
            if not line or len(line) > _MAX_LINE:
                raise invalid()
            yield line
        if len(pending) > _MAX_LINE:
            raise invalid()
    if pending:
        yield pending


def _number(doc: JsonObject, key: str) -> int | None:
    if key not in doc:
        return None
    n = doc[key]
    if type(n) is not int or not 0 <= n < 2**63:
        raise invalid()
    return n


@dataclass(slots=True)
class Transcript:
    identity: Identity
    parts: list[str] = field(default_factory=list)
    final: JsonObject = field(default_factory=dict)
    complete: bool = False

    def response(self) -> WorkerResponse:
        return WorkerResponse(
            text="".join(self.parts), input_tokens=_number(self.final, "prompt_eval_count"),
            output_tokens=_number(self.final, "eval_count"), duration_ns=_number(self.final, "total_duration"),
            load_ns=_number(self.final, "load_duration"), prompt_eval_ns=_number(self.final, "prompt_eval_duration"),
            eval_ns=_number(self.final, "eval_duration"), model_digest=self.identity.digest, server_version=self.identity.version,
        )

    def _receive(self, doc: JsonObject) -> None:
        if (self.final or len(self.parts) >= _MAX_RECORDS or doc.get("model") != MODEL
                or type(doc.get("done")) is not bool or doc.get("truncated") is not None and doc["truncated"] is not False):
            raise invalid()
        message = _object(doc.get("message"))
        text = message.get("content")
        if (message.get("role") != "assistant" or not isinstance(text, str)
                or message.get("tool_calls") or message.get("thinking")):
            raise invalid()
        try:
            text.encode("utf-8")
        except UnicodeEncodeError as error:
            raise invalid() from error
        self.parts.append(text)
        if doc["done"]:
            if doc.get("done_reason") not in ("stop", "length"):
                raise invalid()
            # 不正な数値を持つ最終レコードで、確定した本文まで読めなくしない。
            for key in ("prompt_eval_count", "eval_count", "total_duration", "load_duration",
                        "prompt_eval_duration", "eval_duration"):
                _number(doc, key)
            self.final = doc

    def chat(self, request: WorkerRequest, deadline: Deadline) -> WorkerResponse:
        with closing(exchange("/api/chat", body(request, preload=False), deadline)) as stream:
            for line in _lines(stream):
                deadline.remaining()
                self._receive(_decode(line))
        if not self.final:
            raise invalid()
        response = self.response()
        if (response.input_tokens is None or response.output_tokens is None
                or response.input_tokens + request.max_tokens > request.num_ctx
                or response.output_tokens > request.max_tokens):
            raise ResourceStop("context", "実験用モデルのトークン数または入力の収まりを確認できません")
        self.complete = self.final["done_reason"] == "stop"
        return response
