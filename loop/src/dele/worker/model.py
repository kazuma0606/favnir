"""推論に渡す値と返り値（ADR-002）。git や状態ストアを引数に取らない。"""

import json
import math
from dataclasses import asdict, dataclass
from typing import Protocol, cast


class WorkerError(Exception):
    """推論を実行できなかった。候補の不合格とは別に扱う。"""


class WorkerTimeout(TimeoutError):
    """応答の時間切れ。ADR-005 §3 では不合格に数える。"""


def _text(value: object, *, empty: bool = False) -> None:
    if not isinstance(value, str) or (not empty and not value.strip()):
        raise ValueError("文字列の指定が不正です")
    value.encode("utf-8")


def _integer(value: object, minimum: int | None = None) -> None:
    if type(value) is not int or (minimum is not None and value < minimum):
        raise ValueError("整数の指定が不正です")


def _finite(value: object) -> bool:
    try:
        return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)
    except OverflowError:
        return False


def validate_timeout(seconds: float) -> None:
    if not _finite(seconds) or seconds <= 0:
        raise ValueError("制限時間は有限の正の秒数で指定してください")


@dataclass(frozen=True, slots=True)
class Message:
    role: str
    content: str

    def __post_init__(self) -> None:
        _text(self.role)
        _text(self.content, empty=True)


def _messages(value: object) -> None:
    if not isinstance(value, tuple) or not value or not all(
        isinstance(message, Message) for message in cast(tuple[object, ...], value)
    ):
        raise ValueError("メッセージは 1 件以上の Message のタプルで指定してください")


@dataclass(frozen=True, slots=True)
class WorkerRequest:
    role: str
    model_id: str
    messages: tuple[Message, ...]
    num_ctx: int
    max_tokens: int
    temperature: float
    seed: int

    def __post_init__(self) -> None:
        _text(self.role)
        _text(self.model_id)
        _messages(self.messages)
        _integer(self.num_ctx, 1)
        _integer(self.max_tokens, 1)
        _integer(self.seed)
        if not _finite(self.temperature) or self.temperature < 0:
            raise ValueError("温度は有限の 0 以上の値で指定してください")


@dataclass(frozen=True, slots=True)
class WorkerResponse:
    text: str
    input_tokens: int | None = None
    output_tokens: int | None = None
    duration_ns: int | None = None
    load_ns: int | None = None
    prompt_eval_ns: int | None = None
    eval_ns: int | None = None
    model_digest: str | None = None
    server_version: str | None = None

    def __post_init__(self) -> None:
        _text(self.text, empty=True)
        for count in (self.input_tokens, self.output_tokens, self.duration_ns, self.load_ns, self.prompt_eval_ns, self.eval_ns):
            if count is not None:
                _integer(count, 0)
        for name in (self.model_digest, self.server_version):
            if name is not None:
                _text(name)


def artifact_bytes(value: WorkerRequest | WorkerResponse) -> bytes:
    """本文の行末や空白を含めて保存する。イベント本文の大きさの制約は受けない。"""
    return json.dumps(asdict(value), ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode("utf-8")


class Worker(Protocol):
    @property
    def name(self) -> str: ...

    def generate(self, request: WorkerRequest, *, timeout_seconds: float) -> WorkerResponse:
        """応答待ちの上限は実装が守り、時間切れは WorkerTimeout で知らせる。"""
        ...
