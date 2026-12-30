"""ADR-008 の専用 Ollama。外部サービスの起動・停止やモデルの取得は行わない。"""

import time
from collections.abc import Mapping
from pathlib import Path

from dele.evaluator.model import JsonObject
from dele.resources.budget import POLL_SECONDS, ResourceStop
from dele.resources.readiness import inference_memory
from dele.worker.local_http import Deadline
from dele.worker.model import WorkerRequest, WorkerResponse, WorkerTimeout
from dele.worker.ollama_protocol import Identity, Transcript, body, load_model

DEFAULT_WORKER_SECONDS = 600.0


class OutputLimit(Exception):
    def __init__(self, response: WorkerResponse) -> None:
        super().__init__("モデルの出力が上限に達しました")
        self.response = response


class InferenceStop(ResourceStop):
    """通信・資源の異常で停止する。モデルから既に得た本文は別に保持する。"""

    def __init__(self, cause: ResourceStop, transcript: Transcript) -> None:
        super().__init__(cause.code, str(cause), limit=cause.limit)
        self.response = transcript.response() if transcript.parts else None
        self.complete = transcript.complete


class OllamaWorker:
    name = "ollama"

    def __init__(self, env: Mapping[str, str], cwd: Path) -> None:
        self._env = env
        self._cwd = cwd
        self._identity: Identity | None = None
        self.observed: JsonObject = {}

    def _idle(self, deadline: Deadline) -> Identity:
        free = inference_memory(self._env, self._cwd, deadline.remaining)
        self.observed["gpu_free_mib"] = free
        identity = Identity.read(deadline)
        if self._identity is not None and self._identity != identity:
            raise ResourceStop("model", "実行中にモデルまたはサーバーの版が変わりました")
        if identity.loaded(deadline, 32768) is not None:
            raise ResourceStop("model", "実験用サーバーにロード済みのモデルがあります")
        self._identity = identity
        self.observed.update(model_digest=identity.digest, server_version=identity.version)
        return identity

    def ready(self) -> None:
        """試行の前に空きと同一性を照合する。ここではモデルのロードを行わない。"""
        self.observed.clear()
        try:
            self._idle(Deadline.start(30))
        except WorkerTimeout as error:
            raise ResourceStop("ollama", "実験用 Ollama の事前確認が時間切れになりました") from error

    def _released(self, deadline: Deadline, identity: Identity, num_ctx: int) -> None:
        cleanup = Deadline(min(deadline.end, time.monotonic() + 10))
        try:
            while identity.loaded(cleanup, num_ctx) is not None:
                time.sleep(min(POLL_SECONDS, cleanup.remaining()))
            if Identity.read(cleanup) != identity:
                raise ResourceStop("model", "応答中にモデルまたはサーバーの版が変わりました")
            free = inference_memory(self._env, self._cwd, cleanup.remaining)
            cleanup.remaining()
            self.observed.update(released=True, gpu_free_after_mib=free)
        except WorkerTimeout as error:
            raise ResourceStop("model", "推論後にモデルの解放を確認できません") from error

    def generate(self, request: WorkerRequest, *, timeout_seconds: float) -> WorkerResponse:
        deadline = Deadline.start(timeout_seconds)
        body(request, preload=True)  # 不一致ならロードも通信もしない。
        self.observed.clear()
        identity = self._idle(deadline)
        transcript = Transcript(identity)
        self.observed["released"] = False
        try:
            load_model(request, deadline)
            size = identity.loaded(deadline, request.num_ctx)
            if size is None:
                raise ResourceStop("model", "実験用モデルがロードされていません")
            self.observed["size_vram"] = size
            response = transcript.chat(request, deadline)
            self._released(deadline, identity, request.num_ctx)
        except WorkerTimeout as error:
            partial = transcript.response() if transcript.parts else None
            raise WorkerTimeout(partial=partial) from error
        except ResourceStop as error:
            raise InferenceStop(error, transcript) from error
        if not transcript.complete:
            raise OutputLimit(response)
        return response
