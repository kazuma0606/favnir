"""Worker の試験用の入力と、使い捨てるリポジトリとストア。"""

from dataclasses import dataclass
from pathlib import Path

from support import GitHelper

from dele.config import load_config
from dele.evaluator.workspace import Evaluator, evaluator_at
from dele.state.init import init_store
from dele.state.location import StateLocation, default_state_context
from dele.state.model import new_id
from dele.worker.model import Message, WorkerRequest
from dele.worker.worktree import OwnedWorktree, create_worktree

REQUEST = WorkerRequest("実装", "local", (Message("system", "規則"), Message("user", "変更\n")), 32768, 2048, 0.0, 1)


@dataclass(frozen=True)
class Setup:
    evaluator: Evaluator
    location: StateLocation
    base: str

    def create(self) -> OwnedWorktree:
        return create_worktree(self.location, self.evaluator, self.base, new_id("step"))


def setup(tmp_path: Path, git: GitHelper) -> Setup:
    root = git.init_repo(tmp_path / "repo", {
        ".gitignore": "ignored\n", "a.txt": "before\n", "fav/tmp/gen.csv": "a,b\n",
    })
    base = git.run("rev-parse", "HEAD", cwd=root).strip()
    config = load_config(state_dir=str(tmp_path / "state"), config_path=None)
    location = init_store(config, default_state_context()).location
    return Setup(evaluator_at(root), location, base)


PATCH = b"--- a/a.txt\n+++ b/a.txt\n@@ -1 +1 @@\n-before\n+after\n"


def add_file(path: str, *, mode: str = "100644") -> bytes:
    return (
        f"diff --git a/{path} b/{path}\nnew file mode {mode}\n"
        f"--- /dev/null\n+++ b/{path}\n@@ -0,0 +1 @@\n+new\n"
    ).encode()
