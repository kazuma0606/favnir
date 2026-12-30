"""実モデルに渡す入力の根拠と、実ファイルに反映する前の制限。"""

import re
from pathlib import Path

import pytest
from ollama_support import ollama_experiment
from support import GitHelper
from worker_support import PATCH, REQUEST, add_file

from dele.controller.task import ROADMAP
from dele.errors import ConfigError
from dele.precheck.cargo import ManifestError
from dele.state.model import FailReason, new_id
from dele.worker import FakeWorker
from dele.worker.dependencies import LOCK, MANIFEST, MODEL, DependencyTask
from dele.worker.patch import PatchRejected, apply_patch, verify_applied
from dele.worker.worktree import create_worktree


def test_context_only_uses_baseline_and_includes_all_old_lines_of_control(tmp_path: Path, git_helper: GitHelper) -> None:
    c = ollama_experiment(tmp_path, git_helper).control
    task = c.dependencies()
    request = task.request(ROADMAP, c.task_text(), None)
    assert request.files == (ROADMAP, MANIFEST, LOCK)
    assert (request.model_id, request.max_tokens, request.num_ctx) == (MODEL, 8192, 32768)
    message = request.messages[-1].content
    assert "not the source" not in message and "v110.2.0" not in message
    assert "パッケージ数が 645 より減る" in message and "diff --git" not in message
    assert task.manifest.encode() == c.repo.blob(f"{c.base}:{MANIFEST}")
    original = c.repo.blob(f"{c.base}:{LOCK}").decode().splitlines()
    locations: set[int] = set()
    segments = re.split(r"--- fav/Cargo.lock L(\d+)-L(\d+) ---\n", task.excerpt)
    for start, end, block in zip(segments[1::3], segments[2::3], segments[3::3], strict=True):
        assert block.splitlines() == original[int(start)-1:int(end)]
        locations.update(range(int(start), int(end) + 1))
    assert len(locations) == 869 < len(original)
    control = FakeWorker("correct").generate(REQUEST, timeout_seconds=1).text
    for start, count in re.findall(r"^@@ -(\d+),(\d+) ", control.partition("diff --git a/fav/Cargo.toml")[0], re.M):
        assert set(range(int(start), int(start) + int(count))) <= locations
    retry = task.request(ROADMAP, c.task_text(), FailReason.PATCH_FAILED)
    assert retry.messages[-1].content.startswith(message) and "patch_failed" in retry.messages[-1].content


def test_unresolvable_reference_prevents_inference(tmp_path: Path, git_helper: GitHelper) -> None:
    c = ollama_experiment(tmp_path, git_helper).control
    lock = c.repo.blob(f"{c.base}:{LOCK}")
    for bad in (b"indexmap", b"other 2.14.0"):
        with pytest.raises(ConfigError):
            DependencyTask.from_base(c.repo.blob(f"{c.base}:{MANIFEST}"), lock.replace(b'"indexmap 2.14.0"', b'"'+bad+b'"'), 645)


def test_only_the_two_checked_blobs_are_applied(tmp_path: Path, git_helper: GitHelper) -> None:
    env = ollama_experiment(tmp_path, git_helper)
    c = env.control
    task = c.dependencies()
    tree = create_worktree(env.location, c.evaluator, c.base, new_id("step"))
    root = tree.candidate.root
    correct = FakeWorker("correct").generate(REQUEST, timeout_seconds=1).text.encode()
    original = git_helper.run("write-tree", cwd=root)
    for bad in (
        correct.split(b"diff --git a/fav/Cargo.toml")[0],
        correct + PATCH,
        correct + add_file("fav/src/unwanted.rs"),
        correct + add_file("fav/.cargo/config"),
        correct.replace(b'+ "indexmap",', b'+ "anyhow",', 1),
        correct.replace(b"+ \"indexmap\",", b"+ \"indexmap 1.0\",", 1),
        correct.replace(b"--- a/fav/Cargo.toml", b"old mode 100644\nnew mode 100755\n--- a/fav/Cargo.toml"),
    ):
        with pytest.raises(PatchRejected) as caught:
            apply_patch(tree, bad, task=task)
        assert caught.value.reason == FailReason.PATCH_FAILED
        assert git_helper.run("write-tree", cwd=root) == original
        assert not git_helper.run("status", "--short", cwd=root)
    verified = apply_patch(tree, correct, task=task)
    verify_applied(tree, verified)
    manifest = (root / MANIFEST).read_bytes()
    lock = (root / LOCK).read_bytes()
    assert lock.count(b"[[package]]") == 619
    task.check(manifest + b"\n# another spelling\n", lock.replace(b'"indexmap",', b'"indexmap 2.14.0",'))
    for old, new in ((b"debug = 0", b"debug = false"), (b'h2 = "0.3"', b'h2 = "1"'), (b"transport-tls", b"other")):
        assert old in manifest
        with pytest.raises(ManifestError):
            task.check(manifest.replace(old, new), lock)
    for old, new in ((b'checksum = "', b'checksum = "0'), (b'registry+', b'git+'), (b'version = 4', b'version = 4.0')):
        with pytest.raises(ManifestError):
            task.check(manifest, lock.replace(old, new, 1))
    tree.remove()
