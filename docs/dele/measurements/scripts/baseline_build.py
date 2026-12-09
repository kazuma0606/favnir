"""Baseline measurement for DELE theme 1 (build weight) and gates G1-G8 (ADR-003).

Usage:
  uv run --no-project python baseline_build.py <repo_root> <run_dir> [--clean-builds N] [--incremental N]

Runs `cargo clean` first (deletes fav/target). Writes one log per step and
summary.json / test_names.txt into <run_dir>. Standard library only.
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import re
import shutil
import subprocess
import time
import urllib.request
from pathlib import Path

STEP_TIMEOUT = 3 * 3600


def free_gb(path: Path) -> float:
    return round(shutil.disk_usage(path.anchor).free / 1e9, 2)


def dir_gb(path: Path) -> float:
    total = 0
    for root, _dirs, files in os.walk(path):
        for name in files:
            try:
                total += os.path.getsize(os.path.join(root, name))
            except OSError:
                pass
    return round(total / 1e9, 2)


def capture(cmd: list[str], cwd: Path) -> str:
    return subprocess.run(
        cmd, cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace"
    ).stdout.strip()


def ollama_loaded(url: str) -> list[str] | None:
    try:
        with urllib.request.urlopen(url + "/api/ps", timeout=5) as r:
            return [m.get("name", "?") for m in json.loads(r.read()).get("models", [])]
    except OSError:
        return None  # server not running


class Runner:
    def __init__(self, repo: Path, run_dir: Path) -> None:
        self.repo = repo
        self.fav = repo / "fav"
        self.run_dir = run_dir
        self.steps: list[dict] = []
        self.env = {**os.environ, "CARGO_TERM_COLOR": "never", "PYTHONUTF8": "1"}

    def step(self, name: str, cmd: list[str], cwd: Path | None = None) -> dict:
        cwd = cwd or self.fav
        log = self.run_dir / f"{len(self.steps):02d}-{name}.log"
        t0 = time.perf_counter()
        with open(log, "wb") as f:
            p = subprocess.run(cmd, cwd=cwd, stdout=f, stderr=subprocess.STDOUT,
                               env=self.env, timeout=STEP_TIMEOUT)
        # Record commands without local absolute paths (the repository is public).
        shown = " ".join(cmd).replace(str(self.run_dir), "<run_dir>").replace(str(self.repo), "<repo>")
        rec = {
            "step": name,
            "cmd": shown,
            "exit": p.returncode,
            "seconds": round(time.perf_counter() - t0, 1),
            "target_gb": dir_gb(self.fav / "target"),
            "free_gb": free_gb(self.repo),
            "log": log.name,
        }
        self.steps.append(rec)
        print(json.dumps(rec, ensure_ascii=False), flush=True)
        return rec

    def log_text(self, rec: dict) -> str:
        return (self.run_dir / rec["log"]).read_text(encoding="utf-8", errors="replace")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("repo")
    ap.add_argument("run_dir")
    ap.add_argument("--clean-builds", type=int, default=1)
    ap.add_argument("--incremental", type=int, default=3)
    args = ap.parse_args()

    repo = Path(args.repo).resolve()
    run_dir = Path(args.run_dir).resolve()
    run_dir.mkdir(parents=True, exist_ok=True)
    r = Runner(repo, run_dir)
    fav_exe = str(r.fav / "target" / "debug" / ("fav.exe" if os.name == "nt" else "fav"))

    # ── Preconditions (ADR-004 §5): no LLM loaded on either Ollama server ──
    loaded = {
        "experiment_11435": ollama_loaded("http://127.0.0.1:11435"),
        "wsl_11434": ollama_loaded("http://127.0.0.1:11434"),
    }
    if any(v for v in loaded.values()):
        raise SystemExit(f"abort: LLM models are loaded: {loaded}")

    pre_status = capture(["git", "status", "--porcelain"], repo).splitlines()
    env_info = {
        "commit": capture(["git", "rev-parse", "HEAD"], repo),
        "pre_existing_changes": pre_status,
        "rustc": capture(["rustc", "-V"], repo),
        "cargo": capture(["cargo", "-V"], repo),
        "os": platform.platform(),
        "cpu_count": os.cpu_count(),
        "cargo_lock_packages": (r.fav / "Cargo.lock").read_text(encoding="utf-8").count("[[package]]"),
        "ollama_loaded": loaded,
        "free_gb_start": free_gb(repo),
        "target_gb_start": dir_gb(r.fav / "target"),
        "started": time.strftime("%Y-%m-%d %H:%M:%S"),
    }
    print(json.dumps(env_info, ensure_ascii=False), flush=True)

    # ── Clean build(s) — G1 ──
    for i in range(args.clean_builds):
        r.step(f"cargo-clean-{i + 1}", ["cargo", "clean"])
        r.step(f"G1-clean-build-{i + 1}", ["cargo", "build", "--locked"])

    # ── G2 clippy ──
    r.step("G2-clippy", ["cargo", "clippy", "--locked", "--", "-D", "warnings"])

    # ── G3 tests ──
    r.step("test-build", ["cargo", "test", "--locked", "--no-run"])
    g3 = r.step("G3-test", ["cargo", "test", "--locked"])
    passed = failed = ignored = 0
    for m in re.finditer(r"test result: \w+\. (\d+) passed; (\d+) failed; (\d+) ignored", r.log_text(g3)):
        passed += int(m.group(1))
        failed += int(m.group(2))
        ignored += int(m.group(3))
    lst = r.step("test-list", ["cargo", "test", "--locked", "--", "--list"])
    names = sorted({ln[: -len(": test")] for ln in r.log_text(lst).splitlines() if ln.endswith(": test")})
    (run_dir / "test_names.txt").write_text("\n".join(names) + "\n", encoding="utf-8")

    # ── G4 bootstrap ──
    r.step("G4-bootstrap", ["cargo", "test", "--locked", "bootstrap_full_self_hosting"])

    # ── G5 self-check (same as CI) + known failure ──
    r.step("G5-check-compiler-legacy", [fav_exe, "check", "--legacy-check", "self/compiler.fav"])
    r.step("G5-check-checker", [fav_exe, "check", "self/checker.fav"])
    r.step("G5-check-cli", [fav_exe, "check", "self/cli.fav"])
    known = r.step("known-check-compiler-default", [fav_exe, "check", "self/compiler.fav"])
    e0024 = len(re.findall(r"^error\[E0024\]", r.log_text(known), flags=re.M))

    # ── G6 self-lint / fmt / test (same as CI) ──
    r.step("G6-lint-compiler", [fav_exe, "lint", "--deny-warnings", "--allow", "W017", "--allow", "W018",
                                "--allow", "W019", "self/compiler.fav"])
    r.step("G6-lint-checker", [fav_exe, "lint", "--deny-warnings", "--allow", "W012", "--allow", "W017",
                               "--allow", "W018", "--allow", "W019", "self/checker.fav"])
    r.step("G6-fmt-compiler", [fav_exe, "fmt", "--check", "self/compiler.fav"])
    r.step("G6-fmt-checker", [fav_exe, "fmt", "--check", "self/checker.fav"])
    for f in ("checker", "compiler", "codegen", "lexer", "parser"):
        r.step(f"G6-test-{f}", [fav_exe, "test", f"self/{f}.fav"])

    # ── Incremental rebuild after touching lint.rs ──
    lint_rs = r.fav / "src" / "lint.rs"
    for i in range(args.incremental):
        os.utime(lint_rs, None)
        r.step(f"incremental-{i + 1}", ["cargo", "build", "--locked"])

    # ── G7 WASM (output to run_dir, not site/public/wasm) ──
    g7 = r.step("G7-wasm", ["wasm-pack", "build", "crates/favnir-wasm", "--target", "web",
                            "--out-dir", str(run_dir / "wasm_out"), "--out-name", "favnir", "--release"],
                cwd=repo)
    g7["wasm_target_gb"] = dir_gb(repo / "crates" / "favnir-wasm" / "target")

    # ── G8 working-tree hygiene ──
    post = capture(["git", "status", "--porcelain"], repo).splitlines()
    new_changes = [ln for ln in post if ln not in pre_status]
    known_generated = [ln for ln in new_changes if ln[3:].startswith("fav/tmp/")]
    unexpected = [ln for ln in new_changes if ln not in known_generated]

    target = r.fav / "target"
    exe = Path(fav_exe)
    summary = {
        "env": env_info,
        "tests": {"passed": passed, "failed": failed, "ignored": ignored, "listed": len(names)},
        "known_failure_e0024_count": e0024,
        "g8": {"known_generated": known_generated, "unexpected": unexpected},
        "sizes_gb": {
            "target_total": dir_gb(target),
            "debug_deps": dir_gb(target / "debug" / "deps"),
            "debug_build": dir_gb(target / "debug" / "build"),
            "debug_incremental": dir_gb(target / "debug" / "incremental"),
            "fav_exe": round(exe.stat().st_size / 1e9, 3) if exe.exists() else None,
            "wasm_target": g7["wasm_target_gb"],
        },
        "free_gb_end": free_gb(repo),
        "finished": time.strftime("%Y-%m-%d %H:%M:%S"),
        "steps": r.steps,
    }
    (run_dir / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print("SUMMARY " + json.dumps({k: summary[k] for k in ("tests", "known_failure_e0024_count", "g8",
                                                          "sizes_gb", "free_gb_end")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
