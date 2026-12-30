"""分離に渡す範囲と、ホストが評価中に再び読む領域。"""

import os
import shutil
import subprocess
import sys
import time
from collections.abc import Mapping, Sequence
from dataclasses import replace
from pathlib import Path

import pytest
from controller_support import experiment
from support import FAKE_TOOL, EvalSetup, FakeScenario, GitHelper, baseline_toml, cargo_test_run

from dele.evaluator.gates import Tools
from dele.evaluator.model import GateId, GateStatus
from dele.evaluator.run import evaluate, prepare
from dele.resources.budget import ResourceStop
from dele.resources.isolation import LinuxTools, Sandbox, check_namespace, check_output
from dele.resources.process import UnconfirmedProcess, command, ensure_idle, monitor
from dele.resources.readiness import check_offline

pytestmark = pytest.mark.skipif(sys.platform != "linux", reason="Linux の名前空間専用")


def make_box(root: Path, bwrap: Path = Path("/usr/bin/bwrap")) -> Sandbox:
    candidate, target, temporary = root / "w/task", root / "e/target", root / "e/tmp"
    for path in (candidate / "fav/tmp", candidate / "crates/favnir-wasm/src", target, temporary):
        path.mkdir(parents=True)
    for path in (candidate / "fav/tmp/initial", candidate / "crates/favnir-wasm/Cargo.lock",
                 candidate / "crates/favnir-wasm/Cargo.toml", candidate / ".git", target / ".dele-owner",
                 temporary / ".dele-owner", candidate / ".claude/settings.local.json", candidate / "loop/secret"):
        path.parent.mkdir(exist_ok=True)
        path.write_bytes(b"test")
    return Sandbox.create(LinuxTools(bwrap, ()), candidate, target, temporary)


def test_writable_mounts_are_limited_and_argv_has_no_host_workspace(tmp_path: Path) -> None:
    box = make_box(tmp_path)
    target = box.target
    env = {"MY_SECRET": "do-not-leak", "CARGO_TARGET_DIR": str(target / "wasm"), "RUSTFLAGS": "unsafe"}
    args, outputs = box.prepare(["wasm-pack", "build", "--out-dir", str(target / "wasm-pkg")], box.candidate, env)
    assert "do-not-leak" not in args and "unsafe" not in args
    assert str(target) not in args and str(tmp_path / "e/tmp") not in args and str(box.candidate) not in args
    assert all(".git" not in value and ".claude" not in value and "secret" not in value for value in args)
    assert args[args.index("--")+1:] == ["/tools/wasm-pack", "build", "--out-dir", "/target/wasm-pkg"]
    assert set(outputs) == {
        box.scratch / "tmp", box.scratch / "home", box.scratch / "cargo", box.candidate / "fav/tmp",
        box.candidate / "crates/favnir-wasm", target / "wasm", target / "wasm-pkg",
    }
    assert (box.candidate / "fav/tmp/initial").read_bytes() == b"test"
    args, readonly = box.prepare(["cargo", "test"], box.candidate / "fav", {})
    assert box.candidate / "crates/favnir-wasm" not in readonly
    assert "CARGO_NET_OFFLINE" in args
    assert args[-1] == "test"
    for source in ("../bad", ".dele-owner", "somewhere"):
        with pytest.raises(ResourceStop):
            box.prepare(["cargo"], box.candidate, {"CARGO_TARGET_DIR": str(target / source)})
    with pytest.raises(ResourceStop):
        box.prepare(["cargo", str(tmp_path / "input")], box.candidate, {})
    with pytest.raises(ResourceStop):
        box.prepare(["unlisted"], box.candidate, {})


@pytest.mark.parametrize("name", ["fifo", "symlink", "hardlink", "git", "config"])
def test_unsafe_outputs_are_rejected_before_metrics_and_git(tmp_path: Path, name: str) -> None:
    box = make_box(tmp_path)
    _, outputs = box.prepare(["cargo", "build"], box.candidate / "fav", {})
    outside = box.target / ".dele-owner"
    path = box.target / "fav/result"
    if name == "fifo":
        getattr(os, "mkfifo")(path)
    elif name == "symlink":
        path.symlink_to(outside)
    elif name == "hardlink":
        path.hardlink_to(outside)
    elif name == "git":
        (box.candidate / "fav/tmp/.gitattributes").write_bytes(b"* filter=bad")
    else:
        (box.scratch / "cargo/config.toml").write_bytes(b"")
    with pytest.raises(ResourceStop):
        box.check(outputs)
    assert outside.read_bytes() == b"test"


def test_cargo_links_inside_the_same_mount_are_permitted(tmp_path: Path) -> None:
    src = tmp_path / "fav"
    src.write_bytes(b"compiled")
    (tmp_path / "second").hardlink_to(src)
    check_output(tmp_path)


def test_exclusive_scratch_no_reuse_even_after_failure(tmp_path: Path) -> None:
    box = make_box(tmp_path)
    with pytest.raises(ResourceStop):
        Sandbox.create(box.tools, box.candidate, box.target, box.scratch.parent)


@pytest.fixture
def real_box(tmp_path: Path) -> Sandbox:
    binary = shutil.which("bwrap")
    require = os.environ.get("DELE_TEST_REQUIRE_BWRAP") == "1"
    if binary is None:
        if require:
            pytest.fail("bubblewrap がありません")
        pytest.skip("bubblewrap がありません")
    box = make_box(tmp_path, Path(binary))
    probe = command([*box.tools.base(), "--", "/usr/bin/true"], cwd=tmp_path, env={}, timeout=10, merge=True)
    if probe.returncode:
        if require:
            pytest.fail("この実行環境で bubblewrap を開始できません")
        pytest.skip("この実行環境では利用者の名前空間を作れません")
    return box


def test_failed_sandbox_cannot_claim_a_command_verdict(tmp_path: Path) -> None:
    with pytest.raises(ResourceStop, match="bubblewrap"):
        command(["/usr/bin/false"], cwd=tmp_path, env={}, timeout=5, isolated=True, merge=True)


def test_real_namespace_probe_reports_io_failure_separately(real_box: Sandbox) -> None:
    try:
        check_namespace(real_box.tools)
    except ResourceStop as error:
        assert error.code == "io_uring"


def executable(box: Sandbox, body: str) -> Path:
    exe = box.target / "fav/debug/fav"
    exe.parent.mkdir(exist_ok=True)
    exe.write_text("#!/bin/sh\nset -eu\n" + body, encoding="utf-8", newline="\n")
    exe.chmod(0o700)
    return exe


def test_real_command_has_no_control_files_or_log_handle(real_box: Sandbox) -> None:
    box = real_box
    exe = executable(box, r"""
test "$PWD" = /src/fav
test -z "${SAMPLE_CREDENTIAL-}"
test -p /proc/self/fd/1 && test -p /proc/self/fd/2
test ! -e ../.git && test ! -e ../.claude && test ! -e ../loop
test ! -e /target/.dele-owner && test ! -e /tmp/.dele-owner
test ! -e /run/docker.sock && test ! -e /dev/nvidiactl
test -f tmp/initial
if (echo no > protected) 2>/dev/null; then exit 14; fi
echo YES > tmp/allowed
echo success
echo stderr >&2
exit 1
""")
    log_path = box.target.parent / "private.log"
    with log_path.open("wb") as log:
        result = box.run([str(exe)], cwd=box.candidate / "fav", env={"SAMPLE_CREDENTIAL": "hidden"}, timeout=10, log=log)
    assert result.returncode == 1
    assert log_path.read_bytes() == b"success\nstderr\n"
    assert (box.candidate / "fav/tmp/allowed").read_bytes() == b"YES\n"
    assert not (box.candidate / "fav/protected").exists()
    exe.unlink()
    with pytest.raises(ResourceStop, match="bubblewrap"):
        box.run([str(exe)], cwd=box.candidate / "fav", env={}, timeout=10)


def test_real_timeout_stops_descendants_and_releases_monitor(real_box: Sandbox) -> None:
    box = real_box
    exe = executable(box, "(while true; do echo tick >> tmp/beats; sleep 0.02; done) &\nwait\n")
    with monitor(box.target.parent), pytest.raises(ResourceStop) as caught:
        box.run([str(exe)], cwd=box.candidate / "fav", env={}, timeout=1.5)
    assert caught.value.limit
    ensure_idle(box.target.parent)
    heartbeat = box.candidate / "fav/tmp/beats"
    before = heartbeat.read_bytes()
    time.sleep(0.2)
    assert before and heartbeat.read_bytes() == before


def test_real_process_is_not_allowed_to_exhaust_the_reader(real_box: Sandbox) -> None:
    box = real_box
    exe = executable(box, "head -c 1048577 /dev/zero\n")
    with pytest.raises(ResourceStop) as caught:
        box.run([str(exe)], cwd=box.candidate / "fav", env={}, timeout=10)
    assert caught.value.limit and caught.value.code == "output" and not box.commands
    with pytest.raises(ResourceStop) as memory:
        command([*box.tools.base(), "--", "/usr/bin/sleep", "3"], cwd=box.target, env={}, isolated=True,
                merge=True, memory=1, timeout=5)
    assert memory.value.limit and memory.value.code == "memory"


def test_real_completed_parent_leaves_no_background_process(real_box: Sandbox) -> None:
    box = real_box
    exe = executable(box, "(while true; do echo tick >> tmp/beats; sleep 0.02; done) &\nsleep 0.2\n")
    with monitor(box.target.parent):
        result = box.run([str(exe)], cwd=box.candidate / "fav", env={}, timeout=6)
    assert result.returncode == 0
    ensure_idle(box.target.parent)
    beats = box.candidate / "fav/tmp/beats"
    after = beats.read_bytes()
    time.sleep(0.2)
    assert after and beats.read_bytes() == after


@pytest.mark.parametrize("failure", ["fav", "crates/favnir-wasm", None])
def test_offline_check_uses_disposable_baseline_files_and_g7_lock_policy(
    tmp_path: Path, git_helper: GitHelper, monkeypatch: pytest.MonkeyPatch, failure: str | None,
) -> None:
    wasm = "crates/favnir-wasm"
    target = "wasm32-unknown-unknown"
    originals = {f"{project}/Cargo.{ext}": f"{project} {ext}\n" for project in ("fav", wasm) for ext in ("toml", "lock")}
    control = experiment(tmp_path, git_helper, files=originals).control
    calls: list[str] = []
    work = tmp_path / "staging"
    work.mkdir()

    def resolve(
        self: Sandbox, argv: Sequence[str], *, cwd: Path, env: Mapping[str, str], timeout: float,
    ) -> subprocess.CompletedProcess[bytes]:
        cmd, writable = self.prepare(argv, cwd, env)
        assert list(argv[:3]) == ["cargo", "tree", "--offline"] and "CARGO_NET_OFFLINE" in cmd
        assert self.candidate.is_relative_to(work)
        for name, contents in originals.items():
            assert (self.candidate / name).read_bytes() == contents.encode()
        project = wasm if target in argv else "fav"
        calls.append(project)
        assert (self.candidate / wasm in writable) == (project == wasm)
        assert (project == "fav") == ("--locked" in argv)
        assert f"{project}/Cargo.toml" in argv
        if project == wasm:
            (self.candidate / wasm / "Cargo.lock").write_bytes(b"temporary")
        return subprocess.CompletedProcess(argv, int(project == failure), b"dependency")

    monkeypatch.setattr(Sandbox, "run", resolve)
    tools = LinuxTools(Path("unused"), ())
    if failure is None:
        check_offline(tools, control.repo, control.base, work)
    else:
        with pytest.raises(ResourceStop, match="オフライン") as error:
            check_offline(tools, control.repo, control.base, work)
        assert error.value.code == "offline" and not error.value.limit
    assert calls == (["fav"] if failure == "fav" else ["fav", wasm])
    assert not list(work.iterdir())
    assert (control.evaluator.root / wasm / "Cargo.lock").read_bytes() == originals[f"{wasm}/Cargo.lock"].encode()


@pytest.mark.parametrize("reason", ["unconfirmed", "replaced"])
def test_offline_check_preserves_files_when_cleanup_is_unsafe(
    tmp_path: Path, git_helper: GitHelper, monkeypatch: pytest.MonkeyPatch, reason: str,
) -> None:
    files = {f"{p}/Cargo.{ext}": "source" for p in ("fav", "crates/favnir-wasm") for ext in ("toml", "lock")}
    control = experiment(tmp_path, git_helper, files=files).control
    work = tmp_path / "staging"
    work.mkdir()

    def interrupted(self: Sandbox, *_: object, **__: object) -> None:
        root = self.candidate.parent
        if reason == "unconfirmed":
            raise UnconfirmedProcess("終了記録が読めません")
        root.rename(work / "saved")
        root.mkdir()
        (root / "someone-else").write_bytes(b"keep")
        raise OSError

    monkeypatch.setattr(Sandbox, "run", interrupted)
    tools = LinuxTools(Path("unused"), ())
    if reason == "unconfirmed":
        with pytest.raises(UnconfirmedProcess):
            check_offline(tools, control.repo, control.base, work)
        saved, = work.iterdir()
    else:
        with pytest.raises(ResourceStop, match="所有"):
            check_offline(tools, control.repo, control.base, work)
        saved = work / "saved"
        other, = work.glob("dele-offline-*")
        assert (other / "someone-else").read_bytes() == b"keep"
    assert (saved / "source/fav/Cargo.lock").read_bytes() == b"source"


def test_build_variables_only_carry_the_expected_values(tmp_path: Path) -> None:
    box = make_box(tmp_path)
    args, _ = box.prepare(["cargo", "build"], box.candidate / "fav", {
        "CARGO_BUILD_JOBS": "3", "RUST_MIN_STACK": "4194304", "RUST_PROFILE": "private",
        "CARGO_PROFILE_TEST_DEBUG": "line-tables-only", "CARGO_NET_OFFLINE": "false",
    })
    assert "private" not in args and args[args.index("CARGO_NET_OFFLINE") + 1] == "true"
    assert "4194304" in args and "line-tables-only" in args
    with pytest.raises(ResourceStop, match="設定") as error:
        box.prepare(["cargo", "build"], box.candidate, {"CARGO_BUILD_JOBS": "private"})
    assert "private" not in str(error.value)


def test_mounted_system_paths_must_not_contain_protected_files(tmp_path: Path) -> None:
    with pytest.raises(ResourceStop, match="保護領域"):
        LinuxTools.discover({}, tmp_path, (Path("/usr/bin/private"),))


def test_real_bubblewrap_carries_every_gate_and_rebuild_and_g8_sees_actual_writes(
    tmp_path: Path, real_box: Sandbox, eval_setup: EvalSetup,
) -> None:
    # ゲートの呼び出しとログの試験。ツールは小さい代替物。実評価用の事前検査や判定の証跡は作らない。
    ctx = eval_setup.context(baseline_text=baseline_toml(known_failures={"G4": "skip"}), tools=Tools())
    req = prepare(eval_setup.options(rebuilds=3), ctx)
    wasm = eval_setup.candidate / "crates/favnir-wasm"
    (wasm / "Cargo.toml").write_bytes(b"# test\n")
    (wasm / "src").mkdir()
    runtime = Path(sys.base_prefix).resolve()
    interpreter = Path(sys.executable).resolve().relative_to(runtime)
    mounts = [(runtime, "/runtime"), (FAKE_TOOL, "/tool.py")]
    for tool in ("rustc", "cargo", "wasm-pack", "git", "fav"):
        wrapper = tmp_path / f"wrap-{tool}"
        script = (f"#!/bin/sh\nset -eu\n/runtime/{interpreter} -I -B /tool.py /home/scenario.json {tool} \"$@\"\n")
        if tool == "cargo":
            script += 'if [ "$1" = build ]; then cp /tools/fav "$CARGO_TARGET_DIR/debug/fav"\n'
            script += 'chmod u+x "$CARGO_TARGET_DIR/debug/fav"\nfi\n'
        wrapper.write_text(script, encoding="utf-8", newline="\n")
        wrapper.chmod(0o700)
        mounts.append((wrapper, ("/rust/bin/" if tool in ("cargo", "rustc") else "/tools/") + tool))
    toolkit = LinuxTools(real_box.tools.bwrap, tuple(mounts))
    tmp = tmp_path / "gate-temp"
    tmp.mkdir()
    box = Sandbox.create(toolkit, eval_setup.candidate, eval_setup.target, tmp)
    scenario = FakeScenario.all_pass(box.scratch / "home/scenario.json", Path("/src"))
    scenario.set("cargo:test_run", output=cargo_test_run(3), write_files={"fav/tmp/gen.csv": "new"})
    scenario.set("wasm-pack:build", write_files={"crates/favnir-wasm/Cargo.lock": "relocked"})
    scenario.save()
    result = evaluate(req, replace(ctx, sandbox=box))
    assert [g.status for g in result.gates] == [
        GateStatus.KNOWN_FAILURE if g.id == GateId.G4 else GateStatus.PASS for g in result.gates
    ]
    assert result.gates[-1].details["changes"] == [
        {"path": "crates/favnir-wasm/Cargo.lock", "kind": "known_issue", "before": None, "after": " M"},
        {"path": "fav/tmp/gen.csv", "kind": "generated", "before": None, "after": " M"},
    ]
    assert (wasm / "Cargo.lock").read_bytes() == b"relocked"
    assert (eval_setup.candidate / "fav/tmp/gen.csv").read_bytes() == b"new"
    calls = scenario.calls()
    assert len(calls) == len(box.commands)
    assert all(call["cwd"] in ("/src", "/src/fav") for call in calls)
    assert [call["key"] for call in calls].count("build") == 5  # G1、再ビルド 3 回、G7
    assert calls[-1]["target"] == "/target/wasm" and "no-install" in calls[-1]["args"]
    assert "/target/wasm-pkg" in calls[-1]["args"]
    assert sum("metric-rebuild-" in name for name in box.commands) == 3
    assert all((eval_setup.out / name).is_file() for name in box.commands if name.startswith("logs/"))
