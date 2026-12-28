"""推論の入出力と保存形式。"""

import json
from dataclasses import dataclass, replace

import pytest
from worker_support import REQUEST

from dele.worker.model import WorkerResponse, artifact_bytes, validate_timeout


def test_request_keeps_context_in_order_and_options() -> None:
    data = artifact_bytes(REQUEST)
    assert "規則".encode() in data
    assert json.loads(data) == {
        "role": "実装", "model_id": "local",
        "messages": [{"role": "system", "content": "規則"}, {"role": "user", "content": "変更\n"}],
        "num_ctx": 32768, "max_tokens": 2048, "temperature": 0.0, "seed": 1, "files": [],
    }


def test_response_keeps_verbatim_text_and_distinguishes_unknown_metrics_from_zero() -> None:
    patch = "+「内容」 \r\n\n"
    result = WorkerResponse(patch, 24, 7, 12, 0, 3, 8, "digest", "1.2")
    assert json.loads(artifact_bytes(result)) == {
        "text": patch, "input_tokens": 24, "output_tokens": 7, "duration_ns": 12, "load_ns": 0,
        "prompt_eval_ns": 3, "eval_ns": 8, "model_digest": "digest", "server_version": "1.2",
    }
    assert json.loads(artifact_bytes(WorkerResponse("")))["load_ns"] is None


def test_rejects_unusable_context_and_metrics() -> None:
    with pytest.raises(ValueError):
        replace(REQUEST, messages=())
    with pytest.raises(ValueError):
        replace(REQUEST, model_id=" ")
    with pytest.raises(ValueError):
        replace(REQUEST, max_tokens=False)
    with pytest.raises(ValueError):
        replace(REQUEST, num_ctx=0)
    with pytest.raises(ValueError):
        replace(REQUEST, temperature=float("nan"))
    with pytest.raises(ValueError):
        WorkerResponse("a", input_tokens=-1)
    with pytest.raises(ValueError):
        WorkerResponse("\ud800")


@pytest.mark.parametrize("bad", [0, -1, float("inf"), float("nan"), True])
def test_timeout_must_have_a_positive_finite_duration(bad: float) -> None:
    with pytest.raises(ValueError, match="制限時間"):
        validate_timeout(bad)


@pytest.mark.parametrize("path", ["/etc/file", "../private", "dir/../file", "C:/data/file", r"\\host\file", "a\nb", ""])
def test_context_files_must_be_repository_relative(path: str) -> None:
    with pytest.raises(ValueError):
        replace(REQUEST, files=(path,))


def test_private_transport_fields_are_not_persisted(monkeypatch: pytest.MonkeyPatch) -> None:
    @dataclass(frozen=True, slots=True)
    class LocalResponse(WorkerResponse):
        credential: str = "private-key"

    monkeypatch.setenv("WORKER_TOKEN", "private-key")
    assert b"private-key" not in artifact_bytes(REQUEST)
    assert b"private-key" not in artifact_bytes(LocalResponse("response"))
