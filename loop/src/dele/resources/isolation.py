"""ADR-008 の Linux 用マウント。ホスト上のパスを候補の引数や環境に持ち込まない。"""

import os
import re
import stat
import subprocess
import sys
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path

from dele.evaluator.environ import find_executable
from dele.resources.budget import ResourceStop
from dele.resources.process import command
from dele.resources.supervisor import Stream

ISOLATION = "bubblewrap"
# Cargo のビルド時の include とテスト時の読み込み先。リポジトリの根、Git と制御のファイルは共有しない。
_INPUTS = (
    "fav", "benchmarks", "editors", "examples", "extensions", "infra/e2e-demo", "infra/registry/lambda.tf",
    "runes", "site", ".github/workflows/bench.yml", ".github/actions/setup-fav/action.yml",
    "versions/roadmap/roadmap-v29.1-v30.0.md", "versions/roadmap/roadmap-v35.1-v36.0.md",
    "versions/roadmap/roadmap-v69.1-v70.0.md", "CHANGELOG.md", "COMMUNITY.md", "CONTRIBUTING.md",
    "MIGRATION.md", "MILESTONE.md", "README.md", "SECURITY.md", "SECURITY_MODEL.md", "STABILITY.md",
)
_WASM = "crates/favnir-wasm"
_TOOLS = ("wasm-pack", "wasm-opt", "wasm-bindgen", "openssl", "git")
_REGISTRY = "index.crates.io-1949cf8c6b5b557f"
_DEBUG = "0|1|2|true|false|none|line-directives-only|line-tables-only|limited|full"
_SETTINGS = {
    "CARGO_INCREMENTAL": "[01]", "CARGO_BUILD_JOBS": "default|-?[1-9][0-9]{0,8}",
    "CARGO_PROFILE_DEV_DEBUG": _DEBUG, "CARGO_PROFILE_TEST_DEBUG": _DEBUG,
    "RUST_TEST_THREADS": "[1-9][0-9]{0,8}", "RUST_MIN_STACK": "[0-9]{1,19}",
    "CARGO_TERM_COLOR": "never", "CARGO_TERM_QUIET": "false", "CARGO_TERM_VERBOSE": "false",
    "CARGO_TERM_PROGRESS_WHEN": "never",
}
_FLAGS = (
    "--unshare-user", "--unshare-pid", "--unshare-ipc", "--unshare-net", "--unshare-uts",
    "--disable-userns", "--assert-userns-disabled", "--clearenv", "--new-session", "--die-with-parent",
    "--cap-drop", "ALL", "--hostname", "dele", "--proc", "/proc", "--dev", "/dev",
)


def isolation_error(detail: str) -> ResourceStop:
    return ResourceStop("isolation", detail)


def _build_settings(env: Mapping[str, str]) -> dict[str, str]:
    settings = {key: env[key] for key in _SETTINGS if key in env}
    if any(not re.fullmatch(_SETTINGS[key], value) for key, value in settings.items()):
        raise isolation_error("分離内に渡すビルド設定の値を確認できません")
    return settings


def _system() -> Iterator[tuple[str, str, str]]:
    for part in ("bin", "lib", "lib64", "libexec", "include", "share"):
        path = f"/usr/{part}"
        if Path(path).is_dir():
            yield "--ro-bind", path, path
    for name in ("bin", "lib", "lib64"):
        path = f"/{name}"
        if Path(path).is_symlink() and Path(path).resolve() == Path("/usr", name):
            yield "--symlink", f"usr/{name}", path
    # Debian 系の cc / c++ は alternatives を経由する。設定全体を公開しない。
    for name in ("cc", "c++"):
        link = Path("/etc/alternatives", name)
        if link.is_symlink() and (tool := link.resolve()).is_relative_to("/usr/bin"):
            yield "--symlink", str(tool), str(link)
    for path in ("/etc/ld.so.cache", "/etc/ssl/openssl.cnf"):
        if Path(path).is_file():
            yield "--ro-bind", path, path


@dataclass(frozen=True)
class LinuxTools:
    bwrap: Path
    readonly: tuple[tuple[Path, str], ...]

    @classmethod
    def discover(cls, env: Mapping[str, str], cwd: Path, protected: Sequence[Path]) -> "LinuxTools":
        if sys.platform != "linux":
            raise isolation_error("Ollama の評価には Linux が必要です")

        def safe(path: Path) -> Path:
            if not path.is_absolute():
                raise isolation_error("分離用のツールまたはキャッシュの位置を確認できません")
            resolved = path.resolve(strict=True)
            if any(resolved.is_relative_to(p) or p.is_relative_to(resolved) for p in protected):
                raise isolation_error("分離用の入力が保護領域と重なります")
            return resolved

        def tool(name: str) -> Path:
            result = find_executable(name, env, platform="linux")
            if result is None:
                raise isolation_error(f"分離に必要な {name} が見つかりません")
            safe(result)
            return result

        try:
            _build_settings(env)
            for mode, source, _ in _system():
                if mode == "--ro-bind":
                    safe(Path(source))
            bwrap = tool("bwrap")
            if bwrap.stat().st_mode & (stat.S_ISUID | stat.S_ISGID):
                raise isolation_error("特権付きの bubblewrap は使えません")
            # rustup のプロキシから、使われる toolchain の bin と lib に限定する。
            probe = command([str(tool("rustc")), "--print", "sysroot"], cwd=cwd, timeout=15,
                            env={**env, "RUSTUP_AUTO_INSTALL": "0", "CARGO_NET_OFFLINE": "true"})
            if probe.returncode or not (sysroot := probe.stdout.decode("utf-8").strip()):
                raise isolation_error("Rust の toolchain を特定できません")
            rust = safe(Path(sysroot))
            if not (rust / "lib/rustlib/wasm32-unknown-unknown/lib").is_dir():
                raise isolation_error("Rust の WASM ターゲットがありません")
            bindings = [(safe(rust / name), f"/rust/{name}") for name in ("bin", "lib")]
            bindings.extend((safe(tool(name)), f"/tools/{name}") for name in _TOOLS)
            registry = Path(env["CARGO_HOME"]) if "CARGO_HOME" in env else Path(env["HOME"]) / ".cargo"
            # 取得済みの公開インデックスとアーカイブだけを渡す。展開先と管理 DB は専用にする。
            for part in ("index", "cache"):
                relative = f"registry/{part}/{_REGISTRY}"
                location = safe(registry / relative)
                if location != registry / relative or not location.is_dir():
                    raise isolation_error("オフライン用の Cargo キャッシュの位置が不正です")
                bindings.append((location, f"/cargo/{relative}"))
            return cls(bwrap.resolve(strict=True), tuple(bindings))
        except (KeyError, OSError, ValueError, subprocess.TimeoutExpired) as error:
            raise isolation_error("分離用のツールとオフライン依存を確認できません") from error

    def base(self) -> list[str]:
        return [str(self.bwrap), *_FLAGS, *(arg for group in _system() for arg in group)]

    def probe(self, name: str, *options: str) -> str:
        """試行前のツール確認。モデルの呼び出しも候補のマウントも行わない。"""
        if name not in (*_TOOLS, "cargo", "rustc"):
            raise isolation_error("未知のツールです")
        exe = f"/tools/{name}" if name in _TOOLS else f"/rust/bin/{name}"
        args = [*self.base(), "--tmpfs", "/tmp", "--tmpfs", "/home", "--tmpfs", "/cargo"]
        for source, dest in self.readonly:
            args.extend(("--ro-bind", str(source), dest))
        args.extend(("--setenv", "HOME", "/home", "--setenv", "PATH", "/rust/bin:/tools:/usr/bin",
                     "--setenv", "CARGO_HOME", "/cargo", "--setenv", "CARGO_NET_OFFLINE", "true",
                     "--remount-ro", "/", "--chdir", "/", "--", exe, *options))
        try:
            result = command(args, cwd=Path("/"), env={}, merge=True, timeout=15, isolated=True)
        except (OSError, subprocess.TimeoutExpired) as error:
            raise isolation_error(f"分離内で {name} を確認できません") from error
        if result.returncode or not result.stdout.strip():
            raise isolation_error(f"分離内で {name} を起動できません")
        return result.stdout.decode("utf-8", errors="replace").strip()


def check_namespace(tools: LinuxTools) -> None:
    """現在の uv の Python で、候補もツール用のキャッシュも無い分離内を調べる。"""
    try:
        runtime = Path(sys.base_prefix).resolve(strict=True)
        exe = Path(sys.executable).resolve(strict=True).relative_to(runtime)
        probe = Path(__file__).with_name("namespace_probe.py").resolve(strict=True)
        args = [
            *tools.base(), "--ro-bind", str(runtime), "/runtime", "--ro-bind", str(probe), "/probe.py",
            "--remount-ro", "/", "--chdir", "/", "--", f"/runtime/{exe}", "-I", "-B", "-S",
            "/probe.py", str(os.stat("/proc/self/ns/user").st_ino),
        ]
        status = command(args, cwd=Path("/"), env={}, merge=True, timeout=15, isolated=True)
    except (OSError, ValueError, subprocess.TimeoutExpired) as error:
        raise isolation_error("分離内の名前空間と io_uring の事前確認に失敗しました") from error
    if status.returncode == 0 and status.stdout == b"io_uring\n":
        raise ResourceStop("io_uring", "分離内で G3 に必要な io_uring を初期化できません")
    if status.returncode or status.stdout != b"ready\n":
        raise isolation_error("分離内の権限、ループバックまたは実行環境を確認できません")


def _check_dir(path: Path) -> None:
    if not path.is_absolute() or not path.is_dir() or path.resolve(strict=True) != path or path.is_mount():
        raise isolation_error("分離用の領域がディレクトリでないか、別の場所を指しています")


def check_output(path: Path, *, candidate: bool = False) -> None:
    """全子孫の終了後に確認する。Cargo のハードリンクは同じ書き込み先で完結した場合だけ認める。"""
    try:
        _check_dir(path)
        device = path.stat().st_dev
        pending = [path]
        links: dict[int, int] = {}
        while pending:
            current = pending.pop()
            with os.scandir(current) as entries:
                for entry in entries:
                    info = entry.stat(follow_symlinks=False)
                    if info.st_dev != device or (
                        candidate and entry.name.casefold() in {".git", ".gitattributes", ".gitmodules", ".gitignore"}
                    ):
                        raise isolation_error("分離内の出力に別の領域か Git の設定があります")
                    if stat.S_ISDIR(info.st_mode):
                        pending.append(Path(entry.path))
                    elif not stat.S_ISREG(info.st_mode):
                        raise isolation_error("分離内の出力にリンクまたは特殊ファイルがあります")
                    elif info.st_nlink > 1:
                        links[info.st_ino] = links.get(info.st_ino, info.st_nlink) - 1
        if any(links.values()):
            raise isolation_error("分離内の出力に領域外とのハードリンクがあります")
    except OSError as error:
        raise isolation_error("分離内の出力を検査できません") from error


@dataclass(frozen=True)
class Sandbox:
    tools: LinuxTools
    candidate: Path
    target: Path
    scratch: Path
    # 監視役が分離・終了を確認した呼び出しだけを信頼側で記録する。
    commands: list[str] = field(default_factory=list, compare=False)

    @classmethod
    def create(cls, tools: LinuxTools, candidate: Path, target: Path, temporary: Path) -> "Sandbox":
        try:
            for directory in (candidate, target, temporary):
                _check_dir(directory)
            for parent in (candidate, target, temporary):
                if sum(p.is_relative_to(parent) for p in (candidate, target, temporary)) != 1:
                    raise isolation_error("分離用の領域が重なっています")
            scratch = temporary / "isolated"
            scratch.mkdir(mode=0o700)
            for name in ("tmp", "home", "cargo"):
                (scratch / name).mkdir(mode=0o700)
            for name in ("fav", "wasm", "wasm-pkg"):
                (target / name).mkdir(mode=0o700)
            box = cls(tools, candidate, target, scratch)
            for name in (*_INPUTS, _WASM, "fav/tmp", f"{_WASM}/Cargo.toml", f"{_WASM}/src"):
                path = candidate / name
                if path.exists() and path.resolve(strict=True) != path:
                    raise isolation_error("分離する入力にリンクがあります")
            for path in (candidate / "fav/tmp", candidate / _WASM):
                check_output(path, candidate=True)
            return box
        except OSError as error:
            raise isolation_error("専用の分離領域を用意できません") from error

    def _mounts(self, *, wasm: bool, target: Path | None) -> Iterator[tuple[Path, str, bool]]:
        for name in ("tmp", "home", "cargo"):
            yield self.scratch / name, f"/{name}", True
        for name in _INPUTS:
            path = self.candidate / name
            if path.exists():
                yield path, f"/src/{name}", False
        yield self.candidate / "fav/tmp", "/src/fav/tmp", True
        yield self.candidate / _WASM, f"/src/{_WASM}", wasm
        if wasm:
            for part in ("Cargo.toml", "src"):
                yield self.candidate / _WASM / part, f"/src/{_WASM}/{part}", False
        targets = [target] if target else [self.target / "fav"]
        if wasm:
            targets.append(self.target / "wasm-pkg")
        for directory in targets:
            if directory.parent != self.target or not (
                directory.name in ("fav", "wasm", "wasm-pkg") or directory.name.startswith("clean-")
            ):
                raise isolation_error("想定外の target が指定されました")
            yield directory, f"/target/{directory.name}", True

    def prepare(
        self, argv: Sequence[str], cwd: Path, env: Mapping[str, str],
    ) -> tuple[list[str], tuple[Path, ...]]:
        """評価器が選んだ外部コマンドだけを分離内のパスに変換する。"""
        target = Path(env["CARGO_TARGET_DIR"]) if "CARGO_TARGET_DIR" in env else None
        binary = Path(argv[0])
        if binary == self.target / "fav/debug/fav":
            program = "/target/fav/debug/fav"
        elif binary.name in {"cargo", "rustc"}:
            program = f"/rust/bin/{binary.name}"
        elif binary.name in _TOOLS:
            program = f"/tools/{binary.name}"
        else:
            raise isolation_error("分離内で起動できないコマンドです")
        if cwd not in (self.candidate, self.candidate / "fav"):
            raise isolation_error("分離内の作業場所が不正です")
        wasm = (binary.name == "wasm-pack" and "build" in argv) or (
            binary.name == "cargo" and list(argv[1:3]) == ["tree", "--offline"]
            and f"{_WASM}/Cargo.toml" in argv and target == self.target / "wasm"
        )
        # 書き込み可能な Cargo ホームの上から index と cache だけを読み取り専用で重ねる。
        args = self.tools.base()
        outputs: list[Path] = []
        for source, dest, writable in self._mounts(wasm=wasm, target=target):
            if writable:
                _check_dir(source)
                outputs.append(source)
            args.extend(("--bind" if writable else "--ro-bind", str(source), dest))
        for source, dest in self.tools.readonly:
            args.extend(("--ro-bind", str(source), dest))
        settings = {
            **_build_settings(env),
            "PATH": "/rust/bin:/tools:/usr/bin", "HOME": "/home", "TMPDIR": "/tmp", "CARGO_HOME": "/cargo",
            "CARGO_NET_OFFLINE": "true", "CXXFLAGS": "", "RUSTUP_AUTO_INSTALL": "0", "LC_ALL": "C.UTF-8",
            "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_TERMINAL_PROMPT": "0",
        }
        if target:
            settings["CARGO_TARGET_DIR"] = f"/target/{target.name}"
        for name, value in sorted(settings.items()):
            args.extend(("--setenv", name, value))
        args.extend(("--remount-ro", "/", "--chdir", "/src" if cwd == self.candidate else "/src/fav", "--", program))
        for value in argv[1:]:
            if value == str(self.target / "wasm-pkg"):
                value = "/target/wasm-pkg"
            elif Path(value).is_absolute():
                raise isolation_error("想定外の絶対パスが引数に含まれています")
            args.append(value)
        return args, tuple(outputs)

    def run(
        self, argv: Sequence[str], *, cwd: Path, env: Mapping[str, str], timeout: float, log: Stream | None = None,
        label: str | None = None,
    ) -> subprocess.CompletedProcess[bytes]:
        try:
            args, outputs = self.prepare(argv, cwd, env)
            result = command(args, cwd=Path("/"), env={"TMPDIR": str(self.scratch.parent)},
                             merge=True, timeout=timeout, log=log, isolated=True)
            self.check(outputs)
            self.commands.append(label or f"probe/{Path(argv[0]).name}")
        except subprocess.TimeoutExpired as error:
            raise ResourceStop("time", "分離内のコマンドの時間上限に達しました", limit=True) from error
        except OSError as error:
            raise isolation_error("分離用の入出力を確認できません") from error
        return result

    def check(self, outputs: Sequence[Path]) -> None:
        for path in outputs:
            check_output(path, candidate=path.is_relative_to(self.candidate))
        if any((self.scratch / "cargo" / name).exists() for name in ("config", "config.toml", "credentials", "credentials.toml")):
            raise isolation_error("分離内に新しい Cargo の設定があります")
