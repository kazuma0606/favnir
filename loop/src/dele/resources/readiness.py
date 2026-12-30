"""実際にテストを動かす環境を候補の実行前に調べる。ゲートの結果は書き換えない。"""

import os
import re
import shutil
import stat
import sys
import tempfile
import tomllib
from collections.abc import Callable, Generator, Mapping
from contextlib import contextmanager
from pathlib import Path
from typing import cast

from dele.evaluator.environ import find_executable
from dele.evaluator.gates import EvalContext, EvalRequest
from dele.evaluator.model import GateId, JsonObject, JsonValue
from dele.evaluator.process import capture
from dele.evaluator.workspace import GitError
from dele.precheck.tree import RepoGit
from dele.resources.budget import ResourceStop
from dele.resources.isolation import ISOLATION, LinuxTools, Sandbox, check_namespace
from dele.resources.namespace_probe import ring
from dele.resources.process import UnconfirmedProcess, ensure_idle

_SETTINGS = ("fav.toml", "clippy.toml", ".clippy.toml", "rust-toolchain", "rust-toolchain.toml")
_MAX_CONFIG = 4 * 1024 * 1024


def _present(path: Path) -> bool:
    try:
        path.lstat()
    except FileNotFoundError:
        return False
    return True


def _check_cargo_config(directory: Path) -> None:
    if _present(directory) and (directory.is_symlink() or directory.is_junction() or not directory.is_dir()):
        raise ResourceStop("settings", "Cargo の設定の置き場を確認できません")
    if any(_present(directory / name) for name in ("config", "config.toml")):
        raise ResourceStop("settings", "候補の外に Cargo の設定があります")


def check_ancestors(candidate: Path, cargo_home: Path) -> None:
    """候補内は事前検査の範囲。外側はボリュームのルートまで確認する。"""
    try:
        _check_cargo_config(cargo_home)
        for directory in candidate.parents:
            _check_cargo_config(directory / ".cargo")
            for name in _SETTINGS:
                if _present(directory / name):
                    raise ResourceStop("settings", f"候補の上位に {name} があります")
            manifest = directory / "Cargo.toml"
            if _present(manifest):
                info = manifest.lstat()
                if not stat.S_ISREG(info.st_mode) or info.st_size > _MAX_CONFIG:
                    raise ResourceStop("settings", "上位の Cargo.toml を確認できません")
                with manifest.open("rb") as stream:
                    if "workspace" in tomllib.load(stream):
                        raise ResourceStop("settings", "候補の上位に Cargo の workspace があります")
    except (OSError, ValueError, RecursionError) as error:
        raise ResourceStop("settings", "上位の設定を確認できません") from error


def check_writable(directory: Path) -> None:
    try:
        with tempfile.NamedTemporaryFile(dir=directory, prefix=".dele-probe-") as probe:
            probe.write(b"ok")
            probe.flush()
            os.fsync(probe.fileno())
    except OSError as error:
        raise ResourceStop("write", "評価やキャッシュの置き場に書き込めません") from error


def check_bindgen(lock: bytes, actual: str | None) -> str:
    try:
        doc = cast(dict[str, object], tomllib.loads(lock.decode("utf-8")))
        packages = doc.get("package")
        if not isinstance(packages, list):
            raise ValueError
        versions: list[object] = []
        for item in cast(list[object], packages):
            if isinstance(item, dict):
                package = cast(dict[str, object], item)
                if package.get("name") == "wasm-bindgen":
                    versions.append(package.get("version"))
        version, = versions
        if not isinstance(version, str) or not re.fullmatch(r"\d+\.\d+\.\d+", version):
            raise ValueError
    except (ValueError, RecursionError) as error:
        raise ResourceStop("wasm", "基準の WASM の lock から版を確定できません") from error
    if actual != f"wasm-bindgen {version}":
        raise ResourceStop("wasm", f"基準の WASM には wasm-bindgen {version} が必要です")
    return version


def check_io(create: Callable[[], int] = ring) -> None:
    try:
        fd = create()
        if fd < 0:
            raise OSError
        os.close(fd)
    except OSError as error:
        raise ResourceStop("io_uring", "この Linux では G3 に必要な io_uring を初期化できません") from error


def gpu_state(present: bool, apps: str | None) -> str:
    if not present:
        return "absent"
    if apps is None or apps.strip():
        raise ResourceStop("gpu", "GPU の計算利用があるか、利用状況を確認できません")
    return "idle"


def _gpu_present() -> bool:
    if sys.platform == "win32":
        # ディスプレイに接続していない計算専用 GPU もあり得る。照会できない場合は安全側に倒す。
        return True
    if any(_present(Path(path)) for path in ("/dev/nvidiactl", "/dev/dxg", "/dev/kfd")):
        return True
    if any(Path("/dev/dri").glob("renderD*")):
        return True
    for device in Path("/sys/bus/pci/devices").iterdir():
        if (device / "class").read_bytes().startswith(b"0x03"):
            return True
    return False


MIN_GPU_MIB = 12 * 1024


def _gpu_free(env: Mapping[str, str], cwd: Path, remaining: Callable[[], float]) -> tuple[int, ...]:
    try:
        if not _gpu_present():
            return ()
        smi = find_executable("nvidia-smi", env, platform=sys.platform)
        if smi is None:
            raise ResourceStop("gpu", "GPU の状態を OS から照会できません")
        options = "--format=csv,noheader,nounits"
        free = capture([str(smi), "--query-gpu=memory.free", options], cwd=cwd, env=env, timeout=min(10, remaining()))
        if not free or any(not line.isdecimal() or int(line) <= 0 for line in free.splitlines()):
            raise ResourceStop("gpu", "GPU の空き容量を確認できません")
        gpu_state(True, capture(
            [str(smi), "--query-compute-apps=pid", options], cwd=cwd, env=env, timeout=min(10, remaining()),
        ))
        return tuple(int(line) for line in free.splitlines())
    except TimeoutError:
        raise
    except (OSError, ValueError) as error:
        raise ResourceStop("gpu", "GPU の搭載状況を確認できません") from error


def check_gpu(env: Mapping[str, str], cwd: Path) -> str:
    return "idle" if _gpu_free(env, cwd, lambda: 10) else "absent"


def inference_memory(env: Mapping[str, str], cwd: Path, remaining: Callable[[], float]) -> int:
    free = _gpu_free(env, cwd, remaining)
    if len(free) != 1 or free[0] < MIN_GPU_MIB:
        raise ResourceStop("gpu", "推論には競合のない NVIDIA GPU 1 台と 12 GiB 以上の空きが必要です")
    return free[0]


def _check_cache(cache: Path) -> None:
    # 存在しない場合、ツール自身が作成する直近の既存の親で調べる。
    if not cache.is_absolute():
        raise ResourceStop("write", "キャッシュの置き場を絶対パスで指定してください")
    try:
        while not _present(cache) and cache != cache.parent:
            cache = cache.parent
    except OSError as error:
        raise ResourceStop("write", "キャッシュの置き場を確認できません") from error
    check_writable(cache)


def check_isolated_tools(tools: LinuxTools, lock: bytes) -> None:
    for name in ("git", "cargo", "rustc", "wasm-pack", "wasm-opt"):
        tools.probe(name, "--version")
    tools.probe("cargo", "clippy", "--version")
    tools.probe("openssl", "version")
    check_bindgen(lock, tools.probe("wasm-bindgen", "--version"))


@contextmanager
def _offline_area(parent: Path) -> Generator[Path]:
    """監視役の終了記録が読めない場合も、使い捨ての写しを保全する。"""
    root = Path(tempfile.mkdtemp(prefix="dele-offline-", dir=parent))
    owner = root.lstat()
    try:
        yield root
    finally:
        if not isinstance(sys.exception(), UnconfirmedProcess):
            ensure_idle(parent)
            if not os.path.samestat(owner, root.lstat()):
                raise ResourceStop("offline", "依存確認用の一時領域の所有を確認できません")
            shutil.rmtree(root)


def check_offline(tools: LinuxTools, repo: RepoGit, base: str, parent: Path) -> None:
    """基準の 2 組の manifest と lock だけで解決する。ビルドや候補のコードの実行はしない。"""
    try:
        with _offline_area(parent) as root:
            src, target, tmp = root / "source", root / "target", root / "tmp"
            wasm = "crates/favnir-wasm"
            for path in (src / "fav/tmp", src / "fav/src/bin", src / wasm / "src", target, tmp):
                path.mkdir(parents=True)
            for project in ("fav", wasm):
                for name in ("Cargo.toml", "Cargo.lock"):
                    (src / project / name).write_bytes(repo.blob(f"{base}:{project}/{name}"))
            # Cargo が実行対象を見つけるための空ファイル。基準のソースやビルドスクリプトは不要。
            for name in ("fav/src/lib.rs", "fav/src/main.rs", "fav/src/bin/rvm.rs", f"{wasm}/src/lib.rs"):
                (src / name).touch()
            box = Sandbox.create(tools, src, target, tmp)
            for project in ("fav", wasm):
                args = ["cargo", "tree", "--offline", "--depth", "0", "--manifest-path", f"{project}/Cargo.toml"]
                # G7 は基準の古い WASM の lock を更新する。ここで更新できるのは使い捨ての写しだけ。
                args += ["--target", "wasm32-unknown-unknown"] if project == wasm else ["--locked"]
                dest = target / ("wasm" if project == wasm else "fav")
                result = box.run(args, cwd=src, env={"CARGO_TARGET_DIR": str(dest)}, timeout=120)
                if result.returncode or not result.stdout.strip():
                    raise ResourceStop("offline", f"分離内で {project} の基準の依存をオフラインで解決できません")
    except (OSError, GitError) as error:
        raise ResourceStop("offline", "分離内のオフライン依存を確認できません") from error


def inspect_environment(request: EvalRequest, context: EvalContext) -> JsonObject:
    env, cwd = context.env, context.evaluator.root
    home = context.home()
    cargo_home = Path(env.get("CARGO_HOME", home / ".cargo"))
    check_ancestors(request.candidate.root, cargo_home)
    for path in (request.out_dir, request.target_root, Path(tempfile.gettempdir())):
        check_writable(path)
    statuses: JsonObject = {}
    box = context.sandbox
    if box is not None:
        check_namespace(box.tools)
        statuses["isolation"] = ISOLATION
        repo = RepoGit(context.tools.git, context.evaluator.common_dir, env)
        check_offline(box.tools, repo, context.baseline.commit, box.scratch.parent)
        statuses["offline"] = "resolved"
    else:
        _check_cache(cargo_home)
    gates = set(request.gates)
    tools: list[JsonValue] = []
    if GateId.G3 in gates and context.platform == "linux":
        if box is None:
            check_io()
        statuses["io_uring"] = "available"
    if GateId.G3 in gates and box is None:
        # 基準の incremental/cache.rs は HOME を先に調べ、どちらも無ければ候補内に書く。
        profile = env.get("HOME", env.get("USERPROFILE", ""))
        _check_cache(Path(profile) / ".fav" / "cache")
    if box is not None:
        statuses["gpu_free_mib"] = inference_memory(env, cwd, lambda: 10)
        statuses["gpu"] = "idle"
    elif gates - {GateId.G8}:
        statuses["gpu"] = check_gpu(env, cwd)

    def probe(name: str, *args: str) -> str:
        path = find_executable(name, env, platform=context.platform)
        if path is None:
            raise ResourceStop("tool", f"評価に必要な {name} がありません")
        value = capture([str(path), *args], cwd=request.candidate.root if box else cwd, env=env, sandbox=box)
        if not value:
            raise ResourceStop("tool", f"{name} の起動を確認できません")
        tools.append(name)
        return value

    probe("git", "--version")
    if gates - {GateId.G8}:
        probe("cargo", "--version")
        probe("rustc", "--version")
    if GateId.G2 in gates:
        probe("cargo", "clippy", "--version")
    if GateId.G3 in gates:
        probe("openssl", "version")
    if GateId.G7 in gates:
        cache = (Path(env.get("LOCALAPPDATA", home)) if context.platform == "win32"
                 else Path(env.get("XDG_CACHE_HOME", home / ".cache")))
        if box is None:
            _check_cache(cache / ".wasm-pack")
            _check_cache(home / ".wasm-pack")
        probe("wasm-pack", "--version")
        probe("wasm-opt", "--version")
        repo = RepoGit(context.tools.git, context.evaluator.common_dir, env)
        lock = repo.blob(f"{context.baseline.commit}:crates/favnir-wasm/Cargo.lock")
        statuses["wasm_bindgen"] = check_bindgen(lock, probe("wasm-bindgen", "--version"))
    return {**statuses, "checked_tools": tools}
