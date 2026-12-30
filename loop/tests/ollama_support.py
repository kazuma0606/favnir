"""固定した Git blob で実験用の Git と状態ストアを作る。既存の推論先は使わない。"""

import json
import subprocess
from collections.abc import Generator, Mapping, Sequence
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

import pytest
from controller_support import Experiment, experiment
from support import EvalSetup, FakeScenario, GitHelper, baseline_toml

from dele.controller.result import Evaluation
from dele.controller.task import ROADMAP, Control
from dele.evaluator.model import JsonObject, JsonValue
from dele.evaluator.run import evaluate, exit_code_of, prepare, write_result
from dele.resources.isolation import LinuxTools, Sandbox
from dele.resources.process import command
from dele.resources.supervisor import Stream
from dele.worker import ollama, ollama_protocol
from dele.worker.dependencies import LOCK, MANIFEST, MODEL
from dele.worker.local_http import Deadline


def ollama_experiment(tmp_path: Path, git: GitHelper) -> Experiment:
    ids = {
        ROADMAP: "f573c35ed5ac0d9b451c7d9060bdb0f6895b4beb",
        LOCK: "01877356f0b279d653ca861387cda63a64018f1e",
        MANIFEST: "f872238d1ae07488240754fc6f47264bb3277fc8",
    }
    files = {
        path: git.run("--no-lazy-fetch", "--no-replace-objects", "cat-file", "blob", oid, cwd=Path(__file__).parent)
        for path, oid in ids.items()
    }
    return experiment(tmp_path, git, files=files)


def simulated_evaluation(control: Control, job: Evaluation, *, build_error: bool = False) -> tuple[int, bytes]:
    """分離内の起動を模擬する。評価器から起動口に来た実際の順番を記録する。"""
    assert job.isolated
    tools = FakeScenario.all_pass(job.area / "fake.json", job.candidate)
    if build_error:
        tools.set("cargo:build", exit=101, stderr="error: broken\n")
    setup = EvalSetup(job.area, control.evaluator.root, job.candidate, job.target, job.out, tools, dict(control.repo.env))
    baseline = baseline_toml(known_failures={"G4": "skip"}).replace("0123456789abcdef0123456789abcdef01234567", control.base)
    checks = ["git", "cargo", "rustc", "cargo", "openssl", "wasm-pack", "wasm-opt", "wasm-bindgen"]
    box = Sandbox(LinuxTools(Path("unavailable"), ()), job.candidate, job.target, job.area / "tmp")
    box.commands.extend(f"probe/{name}" for name in checks)
    context = replace(setup.context(baseline_text=baseline), sandbox=box)

    def run(
        self: Sandbox, argv: Sequence[str], *, cwd: Path, env: Mapping[str, str], timeout: float,
        log: Stream | None = None, label: str | None = None,
    ) -> subprocess.CompletedProcess[bytes]:
        assert self is box and cwd in (job.candidate, job.candidate / "fav")
        name = argv[3] if len(argv) > 3 else "git"
        self.commands.append(label or f"probe/{name}")
        return command(argv, cwd=cwd, env=env, timeout=timeout, log=log)

    with patch.object(Sandbox, "run", run):
        result = evaluate(prepare(setup.options(rebuilds=3), context), context)
    result.environment["readiness"] = {
        "isolation": "bubblewrap", "io_uring": "available", "checked_tools": list[JsonValue](checks),
        "gpu": "idle", "gpu_free_mib": 12500, "offline": "resolved",
    }
    write_result(replace(result, receipt=job.receipt), job.out)
    return exit_code_of(result), b"evaluation"


DIGEST = "06c1097efce0" + "a" * 52


def encode(doc: JsonObject) -> bytes:
    return json.dumps(doc, ensure_ascii=False).encode("utf-8") + b"\n"


def piece(text: str, **fields: JsonValue) -> bytes:
    return encode({"model": MODEL, "message": {"role": "assistant", "content": text}, "done": False, **fields})


def completion(text: str = "", **fields: JsonValue) -> bytes:
    final: JsonObject = {
        "done": True, "done_reason": "stop", "prompt_eval_count": 1033, "eval_count": 5,
        "total_duration": 10, "load_duration": 3, "prompt_eval_duration": 2, "eval_duration": 4,
    }
    return piece(text, **{**final, **fields})


class Service:
    def __init__(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self.version = "0.40.21"
        self.tag: JsonObject = {"name": MODEL, "model": MODEL, "digest": DIGEST}
        self.model: JsonObject = {**self.tag, "size_vram": 13 * 2**30, "context_length": 32768}
        self.loaded = False
        self.release = True
        self.calls: list[str] = []
        self.chats: list[JsonObject] = []
        self.replies: list[list[bytes | Exception]] = [[piece("前半"), completion("後半")]]
        monkeypatch.setattr(ollama_protocol, "exchange", self.exchange)
        def gpu(*_: object) -> int:
            return 12500

        monkeypatch.setattr(ollama, "inference_memory", gpu)

    def exchange(self, path: str, data: JsonObject | None, deadline: Deadline) -> Generator[bytes]:
        deadline.remaining()
        self.calls.append(path)
        if path == "/api/version":
            yield encode({"version": self.version})
        elif path == "/api/tags":
            yield encode({"models": [self.tag]})
        elif path == "/api/ps":
            yield encode({"models": [self.model] if self.loaded else []})
        else:
            assert path == "/api/chat" and data is not None
            self.chats.append(data)
            if data["messages"] == []:
                assert not self.loaded
                self.loaded = True
                yield encode({"model": MODEL, "done": True, "done_reason": "load"})
                return
            assert self.loaded
            reply = self.replies.pop(0) if len(self.replies) > 1 else self.replies[0]
            try:
                for item in reply:
                    if isinstance(item, Exception):
                        raise item
                    yield item
            finally:
                self.loaded = not self.release
