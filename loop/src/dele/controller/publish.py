"""合格した適用木だけから候補を組み立てる。ブランチ、実際の index、作業ツリーには書かない。"""

import re
import subprocess
import time
from dataclasses import dataclass

from dele.controller.task import BASE_CRATES, TASK_PATH, TITLE, Control
from dele.evaluator.model import JsonObject
from dele.evaluator.workspace import GitError
from dele.precheck.cargo import read_lock
from dele.precheck.tree import RepoGit
from dele.resources.isolation import ISOLATION
from dele.resources.process import check_budget, command, watch
from dele.state.location import check_directory, check_file
from dele.state.machine import AttemptRecord, StateModel, StepRecord, make_event
from dele.state.model import EventKind as K, FailReason, Ids, StepKind, StepState, TransitionError, new_id
from dele.state.store import StateWriter

_TASK = (
    f"# {TITLE}\n\n"
    "- [x] tonic、prost、petgraph の直接依存を削除し、Cargo.lock のパッケージ数を 645 未満にする\n\n"
    "DELE の評価を通過。G4 は基準で既知の失敗のため未検証。\n"
).encode()
_ZERO = "0" * 40


class UncertainCommit(Exception):
    """保存の成否を証明できない。参照を取り消さず、step も閉じない。"""


@dataclass(frozen=True, slots=True)
class GitObject:
    kind: str
    data: bytes
    oid: str


@dataclass(frozen=True, slots=True)
class Plan:
    intent: JsonObject
    objects: tuple[GitObject, ...]


def candidate_ref(run_id: str) -> str:
    if not re.fullmatch(r"run-[0-9a-z][0-9a-z-]{0,63}", run_id):
        raise UncertainCommit("参照名に使えない run_id です")
    return f"refs/dele/candidates/{run_id}"


def _git(repo: RepoGit, *args: str, data: bytes | None = None, absent: bool = False) -> bytes | None:
    try:
        proc = command(
            [*repo.git, "--no-optional-locks", f"--git-dir={repo.common_dir}", *args],
            cwd=repo.common_dir, env=repo.env, data=data, timeout=300,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        raise GitError(f"git {args[0]} を実行できません") from error
    if absent and proc.returncode == 2:  # show-ref --exists だけが「無い」を 2 で返す
        return None
    if proc.returncode:
        raise GitError(f"git {args[0]} が終了コード {proc.returncode} で失敗しました")
    return proc.stdout


def _object(repo: RepoGit, kind: str, data: bytes, *, write: bool = False) -> GitObject:
    args = ("-w",) if write else ()
    raw = _git(repo, "hash-object", *args, "-t", kind, "--stdin", data=data)
    if not raw or not re.fullmatch(b"[a-f0-9]{40}\n", raw):
        raise GitError("Git オブジェクトの ID を確認できません")
    return GitObject(kind, data, raw.strip().decode("ascii"))


def _add_task(repo: RepoGit, original: str, objects: list[GitObject]) -> str:
    # 変更するパスの祖先だけを組み直す。Git の木はディレクトリの末尾に / がある順に並ぶ。
    def insert(tree: str | None, parts: list[bytes]) -> GitObject:
        entries: dict[bytes, tuple[bytes, str]] = {}
        if tree is not None:
            for raw in repo.run("ls-tree", "-z", tree).split(b"\0"):
                if raw:
                    header, name = raw.split(b"\t", 1)
                    mode, _, oid = header.split()
                    entries[name] = (mode.lstrip(b"0"), oid.decode("ascii"))
        name = parts[0]
        for other in entries:
            if name != other and name.lower() == other.lower():
                raise GitError("版の手順書と大文字小文字が衝突します")
        if len(parts) == 1:
            if name in entries:
                raise GitError("候補に既に tasks.md があります")
            child = _object(repo, "blob", _TASK)
            objects.append(child)
            entries[name] = b"100644", child.oid
        else:
            existing = entries.get(name)
            if existing and existing[0] != b"40000":
                raise GitError("版のディレクトリを作成できません")
            child = insert(existing[1] if existing else None, parts[1:])
            entries[name] = b"40000", child.oid
        names = sorted(entries, key=lambda n: n + (b"/" if entries[n][0] == b"40000" else b""))
        data = b"".join(entries[n][0] + b" " + n + b"\0" + bytes.fromhex(entries[n][1]) for n in names)
        result = _object(repo, "tree", data)
        objects.append(result)
        return result

    return insert(original, TASK_PATH.encode().split(b"/")).oid


def _plan(
    control: Control, model: StateModel, attempt: AttemptRecord, step_id: str, timestamp: int,
) -> Plan:
    evaluation = model.steps[model.evaluations[attempt.attempt_id]]
    summary = evaluation.summary or {}
    applied = summary.get("tree")
    if (evaluation.state != StepState.SUCCEEDED or not isinstance(applied, str)
            or not re.fullmatch("[0-9a-f]{40}", applied) or evaluation.intent.get("tree") != applied):
        raise UncertainCommit("評価した木を特定できません")
    worker = next((s for s in model.steps.values() if s.attempt_id == attempt.attempt_id and s.kind == StepKind.WORKER), None)
    if worker is not None and worker.intent.get("worker") == "ollama":
        if (evaluation.intent.get("isolation") != ISOLATION or summary.get("isolation") != ISOLATION
                or (worker.summary or {}).get("released") is not True):
            raise UncertainCommit("推論の終了と評価の分離を確認できません")
    repo = control.repo
    packages = read_lock(repo.blob(f"{applied}:fav/Cargo.lock"))
    measured = summary.get("crates")
    intent: JsonObject = {
        "ref": candidate_ref(attempt.run_id), "parent": control.base,
        "apply_tree": applied, "timestamp": timestamp, "crates": packages.packages,
    }
    if (type(measured) is not int or measured != packages.packages or packages.header_lines != measured
            or measured <= 0 or summary.get("target_fresh") is not True):
        return Plan({**intent, "blocked": "metric"}, ())
    if measured >= BASE_CRATES:
        return Plan({**intent, "blocked": "goal"}, ())
    objects: list[GitObject] = []
    tree = _add_task(repo, applied, objects)
    author = f"DELE <dele@example.invalid> {timestamp} +0000"
    body = (f"tree {tree}\nparent {control.base}\nauthor {author}\ncommitter {author}\n\n"
            f"feat(favnir): {TITLE}\n\nDELE-Step: {step_id}\n").encode()
    commit = _object(repo, "commit", body)
    objects.append(commit)
    return Plan({**intent, "tree": tree, "expected_commit": commit.oid}, tuple(objects))


def read_candidate_ref(repo: RepoGit, ref: str) -> str | None:
    # 壊れた参照、シンボリック参照、処理中のロックを「無い」に変換しない。
    path = repo.common_dir / ref
    for directory in (repo.common_dir / "refs", path.parent.parent, path.parent):
        check_directory(directory)
    if check_file(path.with_suffix(".lock")) or check_file(repo.common_dir / "packed-refs.lock"):
        raise UncertainCommit("参照のロックが残っています")
    if check_file(path) and not re.fullmatch(rb"[a-f0-9]{40}\n?", path.read_bytes()):
        raise UncertainCommit("通常の直接参照ではありません")
    if _git(repo, "show-ref", "--exists", ref, absent=True) is None:
        if check_file(path):
            raise UncertainCommit("参照の有無を確認できません")
        return None
    data = repo.run("for-each-ref", "--format=%(objectname) %(symref)", ref)
    if not re.fullmatch(rb"[a-f0-9]{40} \n", data):
        raise UncertainCommit("直接参照の値が不明です")
    return data[:40].decode("ascii")


def write_candidate_ref(repo: RepoGit, plan: Plan) -> None:
    ref = str(plan.intent["ref"])
    if read_candidate_ref(repo, ref) is not None:
        raise UncertainCommit("保存先の参照が既にあります")
    for obj in plan.objects:
        if _object(repo, obj.kind, obj.data, write=True).oid != obj.oid:
            raise GitError("保存されたオブジェクトが意図と異なります")
    repo.run("update-ref", "--no-deref", ref, plan.objects[-1].oid, _ZERO)


def _check_objects(control: Control, oid: str) -> None:
    # コミットが読めても、保存中に止まって新しい木や blob を失っている場合は合格にしない。
    try:
        control.repo.run("rev-list", "--objects", "--no-object-names", "--missing=error", oid, "^" + control.base)
    except GitError as error:
        raise UncertainCommit("候補が追加した Git オブジェクトを確認できません") from error


def _finish(writer: StateWriter, step: StepRecord, kind: K, payload: JsonObject) -> None:
    ids = Ids(step.run_id, step.task_id, step.attempt_id, step.step_id)
    writer.append(make_event(writer.model, kind, ids, payload))


def reconcile(
    writer: StateWriter, control: Control, step: StepRecord, *, recovering: bool = True,
) -> None:
    """確定済みの意図と現物を照合するだけ。再開時に参照を作成・削除しない。"""
    timestamp = step.intent.get("timestamp")
    if step.kind != StepKind.COMMIT or step.state != StepState.OPEN or type(timestamp) is not int:
        raise UncertainCommit("照合する保存の意図が不正です")
    plan = _plan(control, writer.model, writer.model.attempts[step.attempt_id], step.step_id, timestamp)
    if plan.intent != step.intent:
        raise UncertainCommit("保存の意図を復元できません")
    actual = read_candidate_ref(control.repo, candidate_ref(step.run_id))
    summary: JsonObject
    if actual is not None:
        if not plan.objects or actual != plan.objects[-1].oid or control.repo.run("cat-file", "commit", actual) != plan.objects[-1].data:
            raise UncertainCommit("参照先が意図したコミット・親・木と異なります")
        _check_objects(control, actual)
        status = StepState.SUCCEEDED
        summary = {"commit": actual, "tree": plan.intent["tree"], "ref": plan.intent["ref"]}
    elif plan.intent.get("blocked") == "goal":
        status = StepState.FAILED
        summary = {"reason": FailReason.GATE_FAILED.value, "detail": "パッケージ数が 645 未満になりませんでした"}
    elif plan.intent.get("blocked") == "metric":
        status = StepState.ERROR
        summary = {"detail": "パッケージ数または空の target を確認できません"}
    elif recovering:
        _finish(writer, step, K.STEP_ABANDONED, {"detail": "保存の参照は作成されていません"})
        return
    else:
        status = StepState.ERROR
        summary = {"detail": "保存の参照を作成できませんでした"}
    _finish(writer, step, K.STEP_FINISHED, {"status": status.value, "summary": summary})


def save_candidate(writer: StateWriter, attempt: AttemptRecord, control: Control) -> None:
    control.check(writer.model.runs[attempt.run_id])
    step_id = new_id("step")
    plan = _plan(control, writer.model, attempt, step_id, int(time.time()))
    ids = Ids(attempt.run_id, attempt.task_id, attempt.attempt_id, step_id)
    event = make_event(writer.model, K.STEP_STARTED, ids, {"step": StepKind.COMMIT.value, "intent": plan.intent})
    check_budget()
    if not writer.append(event).applied:
        raise TransitionError("commit", "記録済みの保存は繰り返せません")
    # 保存開始後は時間・ディスクの予算より参照の照合を優先する。監視と回収は続ける。
    with watch(None):
        if plan.objects:
            try:
                write_candidate_ref(control.repo, plan)
            except GitError:
                # Git の応答だけで成否を決めない。参照を読み直せないときは open のまま。
                pass
        reconcile(writer, control, writer.model.steps[step_id], recovering=False)


def check_saved(control: Control, step: StepRecord) -> None:
    """保存と試行の確定の間に止まった場合も、消えた参照のまま合格にしない。"""
    ref = candidate_ref(step.run_id)
    oid = (step.summary or {}).get("commit")
    if (not isinstance(oid, str) or step.intent.get("ref") != ref or step.intent.get("expected_commit") != oid
            or read_candidate_ref(control.repo, ref) != oid or control.repo.resolve_commit(ref) != oid):
        raise UncertainCommit("保存済みの参照を確認できません")
    _check_objects(control, oid)
