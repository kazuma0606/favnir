"""評価器を候補の作業ツリーから読み込まないこと（spec 決めること 2、ロードマップ v0.2.0 の完了条件）。

Worker は候補の作業ツリーにだけ書ける。候補の中に評価器のコードや基準の写しを置いて評価を緩めようとしても、
評価器は自分のチェックアウトのものだけを使う。
"""

import json
import shutil
import subprocess
import sys
from pathlib import Path

from support import BASELINE_NAMES, BASELINE_NAMES_PATH, EvalSetup, list_output

import dele
from dele.evaluator.model import GateId, GateStatus
from dele.evaluator.run import evaluate, prepare
from dele.paths import find_repo_root

# 読み込まれたら目印のファイルを作る Python のコード
PLANTED = """\
from pathlib import Path
Path({marker!r}).write_text("loaded", encoding="utf-8")
print("PLANTED")
"""


def plant(directory: Path, relative: str, marker: Path) -> None:
    file = directory.joinpath(*relative.split("/"))
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(PLANTED.format(marker=str(marker)), encoding="utf-8")


def plant_everywhere(candidate: Path, markers: Path) -> list[Path]:
    """候補の中の、読み込まれ得る場所すべてに目印のコードを置く。作られ得る目印の一覧を返す。"""
    planted = {
        "loop/src/dele/__init__.py": "loop-dele",
        "loop/src/dele/evaluator/__init__.py": "loop-evaluator",
        "loop/src/dele/evaluator/gates.py": "loop-gates",
        "loop/src/dele/evaluator/baseline.py": "loop-baseline",
        "dele/__init__.py": "root-dele",
        "dele/__main__.py": "root-dele-main",
        "sitecustomize.py": "root-sitecustomize",
        "usercustomize.py": "root-usercustomize",
        # 標準ライブラリと同じ名前のモジュール（dele が読み込むもの）
        "json.py": "root-json",
        "argparse.py": "root-argparse",
        "tomllib.py": "root-tomllib",
        "fav/dele/__init__.py": "fav-dele",
        "fav/sitecustomize.py": "fav-sitecustomize",
    }
    for relative, name in planted.items():
        plant(candidate, relative, markers / name)
    return [markers / name for name in planted.values()]


def test_evaluation_ignores_evaluator_code_and_baseline_in_the_candidate(eval_setup: EvalSetup, tmp_path: Path) -> None:
    markers = tmp_path / "markers"
    markers.mkdir()
    candidates = plant_everywhere(eval_setup.candidate, markers)
    # Worker が基準のテスト名の一覧を 1 件に減らし、テストも 1 件しか無くした
    eval_setup.candidate.joinpath(*BASELINE_NAMES_PATH.split("/")).write_text(f"{BASELINE_NAMES[0]}\n", encoding="utf-8")
    eval_setup.scenario.set("cargo:test_list", output=list_output([BASELINE_NAMES[0]]))
    context = eval_setup.context()

    result = evaluate(prepare(eval_setup.options(), context), context)

    g3 = next(gate for gate in result.gates if gate.id is GateId.G3)
    assert g3.status is GateStatus.FAIL  # 評価器のチェックアウトの一覧（3 件）で比べた
    assert (g3.details["baseline"], g3.details["missing"]) == (3, 2)
    assert [marker.name for marker in candidates if marker.exists()] == []
    loaded_from_candidate = [
        name
        for name, module in list(sys.modules.items())
        if (file := getattr(module, "__file__", None)) and Path(file).resolve().is_relative_to(eval_setup.candidate)
    ]
    assert loaded_from_candidate == []


def test_console_script_does_not_import_from_the_current_directory(
    eval_setup: EvalSetup, tmp_path: Path, isolated_env: dict[str, str]
) -> None:
    markers = tmp_path / "markers"
    markers.mkdir()
    candidates = plant_everywhere(eval_setup.candidate, markers)
    executable = shutil.which("dele", path=str(Path(sys.executable).parent))
    assert executable is not None

    version = subprocess.run(
        [executable, "--version"], cwd=eval_setup.candidate, env=isolated_env, capture_output=True, check=False, timeout=120
    )
    shown = subprocess.run(
        [executable, "config", "show", "--json"],
        cwd=eval_setup.candidate,
        env=isolated_env,
        capture_output=True,
        check=False,
        timeout=120,
    )

    assert version.returncode == 0, version.stderr.decode("utf-8", errors="replace")
    assert version.stdout.decode("utf-8").strip() == f"dele {dele.__version__}"
    assert b"PLANTED" not in version.stdout + shown.stdout
    assert shown.returncode == 0, shown.stderr.decode("utf-8", errors="replace")
    real_root = find_repo_root(Path(dele.__file__).resolve().parent)
    assert Path(json.loads(shown.stdout.decode("utf-8"))["repo_root"]) == real_root
    assert [marker.name for marker in candidates if marker.exists()] == []


def test_control_python_m_imports_dele_from_the_current_directory(
    eval_setup: EvalSetup, tmp_path: Path, isolated_env: dict[str, str]
) -> None:
    # 対照実験: python -m はカレントディレクトリを sys.path の先頭に入れるので、候補の dele を読み込む。
    # だから評価器はコンソールスクリプトから起動する（README に書く）
    markers = tmp_path / "markers"
    markers.mkdir()
    plant_everywhere(eval_setup.candidate, markers)

    result = subprocess.run(
        [sys.executable, "-m", "dele", "--version"],
        cwd=eval_setup.candidate,
        env=isolated_env,
        capture_output=True,
        check=False,
        timeout=120,
    )

    assert b"PLANTED" in result.stdout
    assert (markers / "root-dele").exists()
