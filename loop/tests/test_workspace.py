"""評価器のチェックアウトと候補の作業ツリーの検証、G8 のスナップショット。"""

import os
import time
from collections.abc import Callable
from pathlib import Path

import pytest
from support import REPO_FILES, GitHelper, overwrite

from dele.errors import ConfigError
from dele.evaluator.workspace import (
    UNREADABLE,
    CandidateGit,
    ChangeKind,
    GitError,
    Snapshot,
    check_loop_source,
    compare,
    evaluator_at,
    evaluator_state,
    parse_porcelain_z,
    take_snapshot,
    validate_candidate,
)
from dele.paths import find_git_dirs

GENERATED = ("fav/tmp/**",)
KNOWN = ("crates/favnir-wasm/Cargo.lock",)


@pytest.fixture
def repo(tmp_path: Path, git_helper: GitHelper) -> Path:
    return git_helper.init_repo(tmp_path / "repo", REPO_FILES)


def head(git: GitHelper, path: Path) -> str:
    return git.run("rev-parse", "HEAD", cwd=path).strip()


# --- git ディレクトリ ---


def test_git_dirs_of_a_normal_checkout(repo: Path) -> None:
    assert find_git_dirs(repo) == ((repo / ".git").resolve(),)


def test_git_dirs_of_a_linked_worktree(tmp_path: Path, repo: Path, git_helper: GitHelper) -> None:
    worktree = git_helper.add_worktree(repo, tmp_path / "wt")

    git_dir, common_dir = find_git_dirs(worktree)

    assert common_dir == (repo / ".git").resolve()
    assert git_dir.parent == common_dir / "worktrees"
    assert not git_dir.is_relative_to(worktree)  # 本当の git ディレクトリは作業ツリーの外にある


def test_evaluator_protects_root_and_git_dirs(tmp_path: Path, repo: Path, git_helper: GitHelper) -> None:
    worktree = git_helper.add_worktree(repo, tmp_path / "evaluator-wt")

    evaluator = evaluator_at(worktree)

    assert evaluator.root == worktree
    assert evaluator.common_dir == (repo / ".git").resolve()
    assert evaluator.protected == (worktree, *find_git_dirs(worktree))


# --- 候補の検証 ---


def test_linked_worktree_of_the_same_repository_is_accepted(tmp_path: Path, repo: Path, git_helper: GitHelper) -> None:
    candidate = git_helper.add_worktree(repo, tmp_path / "wt")

    validated = validate_candidate(candidate, evaluator_at(repo))

    assert validated.root == candidate
    assert validated.git_dir == find_git_dirs(candidate)[0]
    assert validated.dot_git == (candidate / ".git").read_bytes()


def test_candidate_can_be_checked_by_an_evaluator_that_is_itself_a_worktree(
    tmp_path: Path, repo: Path, git_helper: GitHelper
) -> None:
    evaluator = evaluator_at(git_helper.add_worktree(repo, tmp_path / "evaluator-wt"))
    candidate = git_helper.add_worktree(repo, tmp_path / "wt")

    assert validate_candidate(candidate, evaluator).root == candidate


def test_worktree_of_another_repository_is_rejected(tmp_path: Path, repo: Path, git_helper: GitHelper) -> None:
    other = git_helper.init_repo(tmp_path / "other", {"a.txt": "a\n"})
    candidate = git_helper.add_worktree(other, tmp_path / "wt")

    with pytest.raises(ConfigError, match="同じリポジトリの worktree ではありません"):
        validate_candidate(candidate, evaluator_at(repo))


def test_main_checkout_is_rejected(repo: Path) -> None:
    with pytest.raises(ConfigError, match="評価器のチェックアウトと重なっています"):
        validate_candidate(repo, evaluator_at(repo))


def test_worktree_inside_the_evaluator_checkout_is_rejected(repo: Path, git_helper: GitHelper) -> None:
    candidate = git_helper.add_worktree(repo, repo / "inner-wt")

    with pytest.raises(ConfigError, match="評価器のチェックアウトと重なっています"):
        validate_candidate(candidate, evaluator_at(repo))


def test_plain_clone_is_rejected(tmp_path: Path, repo: Path, git_helper: GitHelper) -> None:
    clone = tmp_path / "clone"
    git_helper.run("clone", "--quiet", str(repo), str(clone), cwd=tmp_path)

    with pytest.raises(ConfigError, match=r"\.git がファイルではありません"):
        validate_candidate(clone.resolve(), evaluator_at(repo))


def test_dot_git_pointing_to_another_worktree_is_rejected(tmp_path: Path, repo: Path, git_helper: GitHelper) -> None:
    first = git_helper.add_worktree(repo, tmp_path / "first")
    second = git_helper.add_worktree(repo, tmp_path / "second")
    overwrite(second / ".git", (first / ".git").read_bytes())

    with pytest.raises(ConfigError, match="別の作業ツリーを指しています"):
        validate_candidate(second, evaluator_at(repo))


@pytest.mark.parametrize("content", [b"", b"not a pointer\n", b"gitdir: \n", b"gitdir: a\ngitdir: b\n", b"\xff\xfe"])
def test_malformed_dot_git_is_rejected(tmp_path: Path, repo: Path, git_helper: GitHelper, content: bytes) -> None:
    candidate = git_helper.add_worktree(repo, tmp_path / "wt")
    overwrite(candidate / ".git", content)

    with pytest.raises(ConfigError):
        validate_candidate(candidate, evaluator_at(repo))


# --- 候補に対する git ---


def test_candidate_git_ignores_a_rewritten_dot_git(tmp_path: Path, repo: Path, git_helper: GitHelper) -> None:
    candidate = validate_candidate(git_helper.add_worktree(repo, tmp_path / "wt"), evaluator_at(repo))
    other = git_helper.init_repo(tmp_path / "other", {"b.txt": "b\n"})
    other_wt = git_helper.add_worktree(other, tmp_path / "other-wt")
    # 評価中に候補のコードが .git を別のリポジトリに向けても、git の実行先は変わらない
    overwrite(candidate.root / ".git", (other_wt / ".git").read_bytes())

    git = CandidateGit(git=("git",), candidate=candidate, common_dir=evaluator_at(repo).common_dir, env=git_helper.env)

    assert git.head() == head(git_helper, repo)
    assert git.head() != head(git_helper, other)


def test_evaluator_state_reports_commit_and_watched_changes(repo: Path, git_helper: GitHelper) -> None:
    (repo / "README.md").write_text("changed\n", encoding="utf-8")
    (repo / "docs" / "dele" / "measurements" / "data" / "names.txt").write_text("x\n", encoding="utf-8")
    (repo / "loop").mkdir()
    (repo / "loop" / "new.py").write_text("x = 1\n", encoding="utf-8")

    commit, dirty = evaluator_state(
        evaluator_at(repo),
        watched=("loop", "docs/dele/measurements/data/names.txt"),
        git=("git",),
        env=git_helper.env,
    )

    assert commit == head(git_helper, repo)
    assert sorted(dirty) == ["docs/dele/measurements/data/names.txt", "loop/new.py"]


def test_parse_porcelain_keeps_undecodable_bytes() -> None:
    entries = parse_porcelain_z(b" M a.txt\0?? caf\xe9.txt\0")

    assert entries == [(" M", "a.txt"), ("??", "caf\udce9.txt")]


def test_parse_porcelain_rejects_malformed_output() -> None:
    with pytest.raises(GitError):
        parse_porcelain_z(b"garbage\0")


# --- G8 のスナップショット ---


@pytest.fixture
def candidate_git(tmp_path: Path, repo: Path, git_helper: GitHelper) -> CandidateGit:
    candidate = validate_candidate(git_helper.add_worktree(repo, tmp_path / "wt"), evaluator_at(repo))
    return CandidateGit(git=("git",), candidate=candidate, common_dir=evaluator_at(repo).common_dir, env=git_helper.env)


def report_of(git: CandidateGit, change: Callable[[], object]) -> dict[str, ChangeKind]:
    before = take_snapshot(git)
    change()
    report = compare(before, take_snapshot(git), generated=GENERATED, known_issues=KNOWN)
    assert not report.dot_git_changed
    return {item.path: item.kind for item in report.changes}



def test_no_change_means_no_report(candidate_git: CandidateGit) -> None:
    assert report_of(candidate_git, lambda: None) == {}


def test_new_untracked_file_is_unexpected(candidate_git: CandidateGit) -> None:
    root = candidate_git.candidate.root

    assert report_of(candidate_git, lambda: (root / "new.txt").write_text("x", encoding="utf-8")) == {
        "new.txt": ChangeKind.UNEXPECTED
    }


def test_generated_and_known_issue_are_classified(candidate_git: CandidateGit) -> None:
    root = candidate_git.candidate.root

    def change() -> None:
        (root / "fav" / "tmp" / "gen.csv").write_text("changed\n", encoding="utf-8")
        (root / "fav" / "tmp" / "deep" / "new.parquet").parent.mkdir()
        (root / "fav" / "tmp" / "deep" / "new.parquet").write_bytes(b"x")
        (root / "crates" / "favnir-wasm" / "Cargo.lock").write_text("rewritten\n", encoding="utf-8")

    assert report_of(candidate_git, change) == {
        "fav/tmp/gen.csv": ChangeKind.GENERATED,
        "fav/tmp/deep/new.parquet": ChangeKind.GENERATED,
        "crates/favnir-wasm/Cargo.lock": ChangeKind.KNOWN_ISSUE,
    }


def test_files_hidden_by_a_new_gitignore_are_detected(candidate_git: CandidateGit) -> None:
    # uv が作る .venv と同じ形（* だけの .gitignore）。git status の既定の出力からはディレクトリごと消える
    hidden = candidate_git.candidate.root / "venv"

    def change() -> None:
        (hidden / "sub").mkdir(parents=True)
        (hidden / ".gitignore").write_text("*\n", encoding="utf-8")
        (hidden / "sub" / "x.py").write_text("x", encoding="utf-8")

    assert report_of(candidate_git, change) == {
        "venv/.gitignore": ChangeKind.UNEXPECTED,
        "venv/sub/x.py": ChangeKind.UNEXPECTED,
    }


def test_change_to_an_already_ignored_file_is_detected(candidate_git: CandidateGit) -> None:
    cache = candidate_git.candidate.root / "cache"
    cache.mkdir()
    (cache / ".gitignore").write_text("*\n", encoding="utf-8")
    data = cache / "data.bin"
    data.write_bytes(b"before")

    assert report_of(candidate_git, lambda: data.write_bytes(b"after")) == {"cache/data.bin": ChangeKind.UNEXPECTED}


def test_second_change_to_an_already_changed_file_is_detected(candidate_git: CandidateGit) -> None:
    # Worker のパッチで既に変わっているファイルを、評価中にさらに書き換える
    readme = candidate_git.candidate.root / "README.md"
    readme.write_text("patched by worker\n", encoding="utf-8")

    assert report_of(candidate_git, lambda: readme.write_text("changed again\n", encoding="utf-8")) == {
        "README.md": ChangeKind.UNEXPECTED
    }


def test_reverting_an_existing_change_is_detected(candidate_git: CandidateGit) -> None:
    readme = candidate_git.candidate.root / "README.md"
    original = readme.read_bytes()
    readme.write_text("patched by worker\n", encoding="utf-8")

    assert report_of(candidate_git, lambda: readme.write_bytes(original)) == {"README.md": ChangeKind.UNEXPECTED}


def test_modification_time_alone_is_not_a_change(candidate_git: CandidateGit) -> None:
    lint = candidate_git.candidate.root / "fav" / "src" / "lint.rs"
    future = time.time() + 120

    assert report_of(candidate_git, lambda: os.utime(lint, (future, future))) == {}


def test_rewriting_dot_git_is_reported(candidate_git: CandidateGit) -> None:
    dot_git = candidate_git.candidate.root / ".git"
    before = take_snapshot(candidate_git)
    overwrite(dot_git, dot_git.read_bytes() + b"\n")

    report = compare(before, take_snapshot(candidate_git), generated=GENERATED, known_issues=KNOWN)

    assert report.dot_git_changed
    assert not report.clean


def test_unreadable_files_are_always_reported() -> None:
    # 読めないファイルは中身を確かめられないので、前後で同じ印でも変更として扱う
    before = Snapshot(entries={"a.txt": (" M", UNREADABLE)}, dot_git=b"gitdir: x\n", git_meta={"worktree/index": UNREADABLE})
    after = Snapshot(entries={"a.txt": (" M", UNREADABLE)}, dot_git=b"gitdir: x\n", git_meta={"worktree/index": UNREADABLE})

    report = compare(before, after, generated=(), known_issues=())

    assert [change.path for change in report.changes] == ["a.txt"]
    assert report.git_meta_changed == ("worktree/index",)
    assert not report.clean


# --- 既知のパターンで許す、評価の後の状態（v0.2.1 の spec 決めること 4） ---


@pytest.mark.parametrize(
    ("before", "after", "kind"),
    [
        (None, " M", ChangeKind.GENERATED),
        (None, "MM", ChangeKind.GENERATED),  # 評価の前から index に入っていた変更（X は見ない）
        (None, "AM", ChangeKind.GENERATED),
        (None, "M ", ChangeKind.GENERATED),
        (None, "??", ChangeKind.GENERATED),
        (None, "!!", ChangeKind.GENERATED),
        (" M", None, ChangeKind.GENERATED),  # 変更が無くなった（元に戻った）
        (None, " D", ChangeKind.UNEXPECTED),  # 追跡中のファイルの削除
        (None, "MD", ChangeKind.UNEXPECTED),
        (None, " T", ChangeKind.UNEXPECTED),  # 種類の変更
        (None, " A", ChangeKind.UNEXPECTED),  # intent-to-add
        (None, "UU", ChangeKind.UNEXPECTED),  # 未マージ
    ],
)
def test_known_patterns_allow_only_some_states_after_evaluation(before: str | None, after: str | None, kind: ChangeKind) -> None:
    def snapshot(status: str | None, digest: str) -> Snapshot:
        entries = {} if status is None else {"fav/tmp/gen.csv": (status, digest)}
        return Snapshot(entries=entries, dot_git=b"gitdir: x\n", git_meta={})

    report = compare(snapshot(before, "old"), snapshot(after, "new"), generated=GENERATED, known_issues=KNOWN)

    assert [(change.path, change.kind) for change in report.changes] == [("fav/tmp/gen.csv", kind)]


def test_deleting_a_tracked_generated_or_known_file_is_unexpected(candidate_git: CandidateGit) -> None:
    root = candidate_git.candidate.root

    def change() -> None:
        (root / "fav" / "tmp" / "gen.csv").unlink()
        (root / "crates" / "favnir-wasm" / "Cargo.lock").unlink()

    assert report_of(candidate_git, change) == {
        "fav/tmp/gen.csv": ChangeKind.UNEXPECTED,
        "crates/favnir-wasm/Cargo.lock": ChangeKind.UNEXPECTED,
    }


def test_refresh_does_not_update_candidate_index(candidate_git: CandidateGit) -> None:
    index = candidate_git.candidate.git_dir / "index"
    file = candidate_git.candidate.root / "README.md"
    data = index.read_bytes()
    stamp = index.stat().st_mtime_ns
    os.utime(file, (10000, 10000))
    assert take_snapshot(candidate_git).entries == {}
    assert (index.read_bytes(), index.stat().st_mtime_ns) == (data, stamp)


def test_same_stat_change_is_detected_even_if_status_is_empty(candidate_git: CandidateGit, monkeypatch: pytest.MonkeyPatch) -> None:
    file = candidate_git.candidate.root / "README.md"
    original = file.stat()

    def empty_status(_self: CandidateGit) -> list[tuple[str, str]]:
        return []

    def change() -> None:
        file.write_bytes(b"x" * original.st_size)
        os.utime(file, ns=(original.st_atime_ns, original.st_mtime_ns))

    monkeypatch.setattr(CandidateGit, "status_entries", empty_status)
    assert report_of(candidate_git, change) == {"README.md": ChangeKind.UNEXPECTED}


@pytest.mark.parametrize("relative", ["refs/dele/deep/new", "packed-refs"])
def test_shared_refs_are_protected(candidate_git: CandidateGit, relative: str) -> None:
    before = take_snapshot(candidate_git)
    path = candidate_git.common_dir / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    oid = candidate_git.head()
    body = f"{oid} refs/dele/other" if relative == "packed-refs" else oid
    path.write_bytes(f"{body}\n".encode())
    report = compare(before, take_snapshot(candidate_git), generated=GENERATED, known_issues=KNOWN)
    assert f"common/{relative}" in report.git_meta_changed
    assert not report.clean


def test_control_rejects_wheel_nested_under_checkout(repo: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    evaluator = evaluator_at(repo)
    relative = Path("dele/evaluator/workspace.py")
    monkeypatch.setattr("dele.evaluator.workspace.__file__", str(repo / "loop/.venv/site-packages" / relative))
    with pytest.raises(ConfigError, match="loop/src"):
        check_loop_source(evaluator)
    monkeypatch.setattr("dele.evaluator.workspace.__file__", str(repo / "loop/src" / relative))
    check_loop_source(evaluator)
