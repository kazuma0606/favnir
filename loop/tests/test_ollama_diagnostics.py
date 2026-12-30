"""実験機の診断。小さな Git 以外の外部コマンド、GPU と Ollama は代役を使う。"""

import json
import runpy
import sys
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from typing import Any, cast

import pytest
from controller_support import Experiment, experiment
from ollama_support import DIGEST, Service
from support import GitHelper

from dele.controller.task import Control
from dele.errors import ConfigError
from dele.resources.budget import ABORT_BYTES, START_BYTES, Budget, ResourceStop
from dele.resources.isolation import LinuxTools
from dele.resources.process import ACTIVE, UnconfirmedProcess
from dele.resources.readiness import MIN_GPU_MIB
from dele.state.location import StateLocation, read_marker
from dele.state.lock import WriterLock
from dele.state.store import read_state
from dele.worker.dependencies import MODEL
from dele.worker.worktree import control_repo

SCRIPT = Path(__file__).resolve().parents[2] / "docs/dele/measurements/scripts/check_ollama_baseline.py"
QUERIES = ["/api/version", "/api/tags", "/api/ps"]


class Machine:
    def __init__(
        self, env: Experiment, patch: pytest.MonkeyPatch, capture: pytest.CaptureFixture[str],
    ) -> None:
        self.env = env
        self.state = env.location.path.parent / "pending"
        self.capture = capture
        self.patch = patch
        self.service = Service(patch)
        self.calls: list[str] = []
        self.roots: list[Path] = []
        self.space = START_BYTES
        self.main = cast(Callable[[], int], runpy.run_path(str(SCRIPT))["main"])
        self.replace("locate_evaluator", lambda: env.control.evaluator)
        self.replace("default_control", self.pin)
        self.replace("inference_memory", self.gpu)
        self.replace("check_inference_settings", self.settings)
        self.replace("check_namespace", self.namespace)
        self.replace("check_isolated_tools", self.tools)
        self.replace("check_offline", self.offline)
        patch.setattr(LinuxTools, "discover", self.discover)

    def replace(self, name: str, operation: Callable[..., object]) -> None:
        self.patch.setitem(self.main.__globals__, name, operation)

    def pin(self, location: StateLocation) -> Control:
        assert location == read_marker(location.path)
        if location.path != self.state:
            assert not location.database.exists()
            self.roots.append(location.path)
        original = self.env.control
        return replace(original, repo=control_repo(original.evaluator, location), new_budget=self.budget)

    def budget(self, state: Path, git: Path) -> Budget:
        return Budget(state, git, available=lambda path: self.space if path == state else START_BYTES)

    def gpu(self, *_: object) -> int:
        self.calls.append("gpu")
        return MIN_GPU_MIB

    def settings(self, control: Control, path: Path) -> None:
        assert control.base == self.env.control.base and path == self.roots[-1]
        self.calls.append("settings")

    def discover(self, *_: object) -> LinuxTools:
        self.calls.append("toolchain")
        return LinuxTools(Path("unused"), ())

    def namespace(self, _: LinuxTools) -> None:
        self.calls.append("namespace")

    def tools(self, _: LinuxTools, lock: bytes) -> None:
        assert lock == b"wasm-lock\n"
        self.calls.append("tools")

    def offline(self, *args: object) -> None:
        assert args[-2:] == (self.env.control.base, self.roots[-1])
        self.calls.append("offline")

    def run(self, status: int = 3, *, diagnose: bool = True) -> dict[str, Any]:
        args = [str(SCRIPT), "--state-dir", str(self.state)]
        self.patch.setattr(sys, "argv", args + (["--diagnose"] if diagnose else []))
        assert self.main() == status
        output = self.capture.readouterr()
        assert not output.err and "SECRET" not in output.out and str(self.state.parent) not in output.out
        data = cast(dict[str, Any], json.loads(output.out))
        if diagnose:
            assert data["ready"] is (status == 0)
        assert not self.service.chats
        return data


@pytest.fixture
def machine(
    tmp_path: Path, git_helper: GitHelper, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> Machine:
    env = experiment(tmp_path, git_helper, files={"crates/favnir-wasm/Cargo.lock": "wasm-lock\n"})
    return Machine(env, monkeypatch, capsys)


def test_diagnose_multiple_shortages_preserves_unmeasured_checks(machine: Machine) -> None:
    def unavailable(*_: object) -> int:
        raise ResourceStop("gpu", "GPU 不足")

    def no_ring(_: LinuxTools) -> None:
        raise ResourceStop("io_uring", "分離内で初期化できません")

    machine.replace("inference_memory", unavailable)
    machine.replace("check_namespace", no_ring)
    machine.space -= 1
    report = machine.run()
    assert report["start_bytes"] == START_BYTES and report["gpu_min_mib"] == MIN_GPU_MIB
    checks = report["checks"]
    assert checks["disk"]["free_bytes"] == {"state": START_BYTES - 1, "git": START_BYTES}
    assert [checks[key]["resource"] for key in ("disk", "gpu", "namespace")] == ["disk", "gpu", "io_uring"]
    assert machine.calls == ["settings", "toolchain", "tools"]
    assert checks["tools"] == {"status": "ok"}
    assert checks["offline"] == checks["ollama"] == {"status": "skipped"}
    assert not machine.state.exists() and not machine.service.calls
    assert not any(p.exists() for p in machine.roots)


def test_diagnose_repeats_without_spending_measurement_path_and_rechecks_on_start(machine: Machine) -> None:
    for _ in range(2):
        data = machine.run(0)
        assert data["base_commit"] == machine.env.control.base and data["evaluator_commit"] == machine.env.control.commit
        assert data["model_id"] == MODEL and data["checks"]["gpu"]["free_mib"] == MIN_GPU_MIB
        assert data["checks"]["ollama"] == {
            "status": "ok", "model_digest": DIGEST, "server_version": machine.service.version,
        }
        assert not machine.state.exists()
    assert len(set(machine.roots)) == 2 and all(p.parent == machine.state.parent for p in machine.roots)
    assert not any(p.exists() for p in machine.roots)
    assert machine.service.calls == QUERIES * 2
    assert machine.calls == ["gpu", "settings", "toolchain", "namespace", "tools", "offline"] * 2
    machine.space -= 1
    assert machine.run(diagnose=False) == {"stop_reason": "limit", "resource": "disk"}
    assert read_state(read_marker(machine.state)).last_seq == 0
    assert not machine.env.control.repo.run("for-each-ref", "refs/dele/candidates")
    assert machine.service.calls == QUERIES * 2


def test_baseline_rechecks_capacity_after_the_offline_probe(machine: Machine) -> None:
    def shrink(*_: object) -> None:
        machine.space -= 1

    machine.replace("check_inference", shrink)
    assert machine.run(diagnose=False) == {"stop_reason": "limit", "resource": "disk"}
    assert not machine.service.calls and read_state(read_marker(machine.state)).last_seq == 0


def test_diagnose_stops_before_query_if_space_drops_during_resolution(machine: Machine) -> None:
    def shrink(*_: object) -> None:
        machine.space -= 1

    machine.replace("check_offline", shrink)
    checks = machine.run()["checks"]
    assert checks["offline"]["status"] == "ok" and checks["disk"]["resource"] == "disk"
    assert checks["ollama"]["status"] == "skipped" and not machine.service.calls


def test_diagnose_does_not_blame_unchecked_devices_below_abort_limit(machine: Machine) -> None:
    machine.space = ABORT_BYTES - 1
    checks = machine.run()["checks"]
    assert checks["disk"]["resource"] == "disk"
    assert all(checks[name]["status"] == "skipped" for name in ("gpu", "toolchain", "namespace", "tools", "offline"))
    assert not machine.service.calls and not machine.calls


def test_diagnose_no_unisolated_fallback_or_os_error_text(machine: Machine) -> None:
    def blocked(_: LinuxTools) -> None:
        raise OSError("SECRET")

    machine.replace("check_namespace", blocked)
    checks = machine.run()["checks"]
    assert checks["namespace"] == {"status": "blocked", "resource": "unavailable"}
    assert checks["tools"] == checks["offline"] == checks["ollama"] == {"status": "skipped"}
    assert machine.calls == ["gpu", "settings", "toolchain"] and not machine.service.calls


def test_diagnose_never_unloads_a_running_model(machine: Machine) -> None:
    machine.service.loaded = True
    checks = machine.run()["checks"]
    assert checks["ollama"]["resource"] == "model" and checks["ollama"]["status"] == "blocked"
    assert machine.service.loaded and machine.service.calls == QUERIES


def test_diagnose_respects_existing_store_and_other_evaluation(machine: Machine) -> None:
    with WriterLock.for_evaluation(machine.env.control.evaluator.common_dir):
        assert machine.run()["checks"]["setup"]["resource"] == "busy"
    assert not machine.state.exists() and not any(p.exists() for p in machine.roots)
    machine.state = machine.state / "nested"
    assert machine.run()["checks"]["setup"]["resource"] == "location"
    assert not machine.state.parent.exists()
    machine.state = machine.env.location.path
    before = machine.env.location.database.read_bytes()
    assert machine.run()["checks"]["setup"]["resource"] == "location"
    assert machine.env.location.database.read_bytes() == before and read_marker(machine.state) == machine.env.location
    assert not machine.calls and not machine.service.calls


def test_diagnose_cannot_pin_evaluator_and_does_not_report_command_text(machine: Machine) -> None:
    def dirty(_: StateLocation) -> Control:
        raise ConfigError("SECRET")

    machine.replace("default_control", dirty)
    assert machine.run()["checks"]["setup"]["resource"] == "checkout"
    assert not machine.calls and not machine.service.calls and not machine.state.exists()
    assert not list(machine.state.parent.glob(".dele-diagnose-*"))


@pytest.mark.parametrize("active", [True, False])
def test_diagnose_preserves_unconfirmed_process_and_owned_files(machine: Machine, active: bool) -> None:
    def interrupted(*_: object) -> None:
        if active:
            (machine.roots[-1] / ACTIVE).write_bytes(b"active")
        raise UnconfirmedProcess("SECRET")

    machine.replace("check_offline", interrupted)
    assert machine.run()["checks"]["setup"]["resource"] == "process"
    root, = machine.roots
    assert read_marker(root).path == root and (root / ACTIVE).exists() == active
    assert not machine.service.calls and not machine.state.exists()
