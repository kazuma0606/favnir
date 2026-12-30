"""実験用モデルの同一性、入力の固定、受信した部分の扱い、資源と解放。"""

from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

import pytest
from ollama_support import DIGEST, Service, completion, piece
from worker_support import REQUEST

from dele.resources import readiness
from dele.resources.budget import ResourceStop
from dele.worker.dependencies import MODEL
from dele.worker.model import WorkerTimeout, artifact_bytes
from dele.worker.ollama import InferenceStop, OllamaWorker, OutputLimit

INPUT = replace(REQUEST, model_id=MODEL, max_tokens=8192)


def test_exact_messages_metadata_and_release(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    server = Service(monkeypatch)
    reply = piece(" 前半\r\n") + completion("後半\n", eval_count=0)
    server.replies = [[bytes([b]) for b in reply]]
    worker = OllamaWorker({"API_TOKEN": "SECRET"}, tmp_path)
    worker.ready()
    assert not server.chats
    result = worker.generate(INPUT, timeout_seconds=2)
    assert result.text == " 前半\r\n後半\n"
    assert result.server_version == server.version and result.model_digest == DIGEST
    assert (result.input_tokens, result.output_tokens) == (1033, 0)
    assert (result.duration_ns, result.load_ns, result.prompt_eval_ns, result.eval_ns) == (10, 3, 2, 4)
    assert b"SECRET" not in artifact_bytes(result)
    load, chat = server.chats
    assert load["keep_alive"] == "60s" and load["stream"] is False and load["messages"] == []
    assert chat == {
        "model": MODEL, "stream": True, "keep_alive": 0,
        "options": {"num_ctx": 32768, "num_predict": 8192, "temperature": 0.0, "seed": 1},
        "messages": [{"role": m.role, "content": m.content} for m in INPUT.messages],
    }
    assert worker.observed["released"] is True and worker.observed["size_vram"] == server.model["size_vram"]


@pytest.mark.parametrize("issue", ["server", "changed", "short", "busy", "alias", "options"])
def test_no_preload_when_configuration_has_changed(issue: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    server = Service(monkeypatch)
    worker = OllamaWorker({}, tmp_path)
    worker.ready()
    request = INPUT
    if issue == "server":
        server.version = "0.40.22"
    elif issue == "changed":
        server.tag["digest"] = DIGEST[:-1] + "b"
    elif issue == "short":
        server.tag["digest"] = DIGEST[:12]
    elif issue == "busy":
        server.loaded = True
    elif issue == "alias":
        server.tag["model"] = "other"
    else:
        request = replace(INPUT, num_ctx=16384)
    with pytest.raises(ResourceStop):
        worker.generate(request, timeout_seconds=2)
    assert not server.chats


@pytest.mark.parametrize("field,value", [
    ("size_vram", 0), ("size_vram", True), ("digest", DIGEST[:-1] + "b"), ("context_length", 2048),
])
def test_wrong_loaded_model_never_receives_source(
    field: str, value: int | str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    server = Service(monkeypatch)
    server.model[field] = value
    with pytest.raises(InferenceStop):
        OllamaWorker({}, tmp_path).generate(INPUT, timeout_seconds=2)
    only, = server.chats
    assert only["messages"] == []


@pytest.mark.parametrize("last", [
    b'\xff\n', b'{"model":"a","model":"b"}\n', b'{"error":"SECRET"}\n', b'{}\n',
    piece("x", model="other"), piece("x", done=1), piece("x", truncated=True),
    piece("x", message={"role": "assistant", "content": "bogus", "tool_calls": [{"tool": "unavailable"}]}),
    completion(eval_count=True), completion(eval_count=-1), completion(prompt_eval_count=24577),
    completion(eval_count=8193), completion(done_reason="error"), completion() + piece("extra"),
    b"a" * (1024 * 1024 + 1), b"", ResourceStop("disk", "不足", limit=True),
], ids=[
    "utf8", "duplicate", "server-error", "empty-object", "wrong-model", "wrong-done-type", "truncated-input",
    "tool-call", "bool-count", "negative-count", "no-room", "output-overrun", "stop-cause", "after-done",
    "long-line", "end-of-stream", "budget",
])
def test_received_text_survives_errors_without_becoming_a_patch(
    last: bytes | Exception, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    server = Service(monkeypatch)
    server.replies = [[piece("本文\n"), last]]
    with pytest.raises(InferenceStop) as caught:
        OllamaWorker({}, tmp_path).generate(INPUT, timeout_seconds=2)
    assert caught.value.response and caught.value.response.text == "本文\n"
    assert caught.value.limit == isinstance(last, ResourceStop)
    assert not caught.value.complete and "SECRET" not in str(caught.value)


def test_partial_timeout_and_model_output_cap_are_distinct(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    server = Service(monkeypatch)
    server.replies = [[piece("partial"), WorkerTimeout()], [completion("length", done_reason="length")]]
    worker = OllamaWorker({}, tmp_path)
    with pytest.raises(WorkerTimeout) as timeout:
        worker.generate(INPUT, timeout_seconds=2)
    assert timeout.value.partial and timeout.value.partial.text == "partial"
    with pytest.raises(OutputLimit) as cap:
        worker.generate(INPUT, timeout_seconds=2)
    assert cap.value.response.text == "length" and worker.observed["released"] is True
    assert len(server.chats) == 4


def test_unconfirmed_release_retains_complete_text_without_model_management(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    server = Service(monkeypatch)
    server.release = False
    worker = OllamaWorker({}, tmp_path)
    with pytest.raises(InferenceStop) as caught:
        worker.generate(INPUT, timeout_seconds=0.5)
    assert caught.value.complete and caught.value.response and caught.value.response.text == "前半後半"
    assert worker.observed["released"] is False
    with pytest.raises(ResourceStop):
        worker.ready()
    assert len(server.chats) == 2


@pytest.mark.parametrize("free,apps", [
    ("12287", ""), ("13000\n12300", ""), ("13000", "1234"), ("13000", None), ("[N/A]", ""), ("", ""),
])
def test_vram_shortage_or_unknown_device_blocks_the_model(free: str, apps: str | None, tmp_path: Path) -> None:
    with (
        patch.object(readiness, "_gpu_present", return_value=True),
        patch.object(readiness, "find_executable", return_value=Path("nvidia-smi")),
        patch.object(readiness, "capture", side_effect=[free, apps]),
        pytest.raises(ResourceStop),
    ):
        readiness.inference_memory({}, tmp_path, lambda: 5)


def test_one_idle_gpu_at_threshold_and_no_cpu_fallback(tmp_path: Path) -> None:
    with (
        patch.object(readiness, "_gpu_present", side_effect=[True, False]),
        patch.object(readiness, "find_executable", return_value=Path("nvidia-smi")),
        patch.object(readiness, "capture", side_effect=["12288", ""]),
    ):
        assert readiness.inference_memory({}, tmp_path, lambda: 5) == 12288
        with pytest.raises(ResourceStop):
            readiness.inference_memory({}, tmp_path, lambda: 5)
