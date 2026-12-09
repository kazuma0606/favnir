"""Local LLM benchmark for the DELE experiment (stdlib only).

Usage: uv run --no-project python ollama_bench.py <repo_root> <out_jsonl> [model] [host]
Measures prompt-processing and generation speed at several context sizes,
VRAM usage and GPU offload ratio, then runs one code-understanding probe.
"""
import json
import subprocess
import sys
import time
import urllib.request

REPO = sys.argv[1]
OUT = sys.argv[2]
MODEL = sys.argv[3] if len(sys.argv) > 3 else "qwen2.5-coder:14b"
HOST = sys.argv[4] if len(sys.argv) > 4 else "http://127.0.0.1:11435"


def post(path, body, timeout=900):
    req = urllib.request.Request(
        HOST + path, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def get(path):
    with urllib.request.urlopen(HOST + path, timeout=30) as r:
        return json.loads(r.read())


def vram_used_mib():
    out = subprocess.run(
        ["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
        capture_output=True, text=True,
    ).stdout.strip()
    return int(out.splitlines()[0]) if out else None


def gpu_ratio():
    ps = get("/api/ps").get("models", [])
    for m in ps:
        if m.get("name", "").startswith(MODEL.split(":")[0]):
            size, vram = m.get("size", 0), m.get("size_vram", 0)
            return round(vram / size, 3) if size else None
    return None


def run(label, prompt, num_ctx, num_predict):
    t0 = time.time()
    r = post("/api/generate", {
        "model": MODEL, "prompt": prompt, "stream": False,
        "options": {"num_ctx": num_ctx, "num_predict": num_predict, "temperature": 0, "seed": 42},
    })
    wall = time.time() - t0
    ns = 1e9
    rec = {
        "label": label, "model": MODEL, "num_ctx": num_ctx,
        "prompt_tokens": r.get("prompt_eval_count"),
        "gen_tokens": r.get("eval_count"),
        "load_s": round(r.get("load_duration", 0) / ns, 2),
        "prompt_tok_per_s": round(r["prompt_eval_count"] / (r["prompt_eval_duration"] / ns), 1)
        if r.get("prompt_eval_duration") else None,
        "gen_tok_per_s": round(r["eval_count"] / (r["eval_duration"] / ns), 1)
        if r.get("eval_duration") else None,
        "wall_s": round(wall, 1),
        "vram_used_mib": vram_used_mib(),
        "gpu_ratio": gpu_ratio(),
        "truncated_hint": r.get("prompt_eval_count", 0) >= num_ctx - 8,
    }
    with open(OUT, "a", encoding="utf-8") as f:
        f.write(json.dumps({**rec, "response": r.get("response", "")}, ensure_ascii=False) + "\n")
    print(json.dumps(rec, ensure_ascii=False), flush=True)
    return r


def main():
    src = open(f"{REPO}/fav/src/lint.rs", encoding="utf-8").read()
    question = (
        "\n\n---\nAbove is part of a Rust source file. "
        "In at most 3 short lines, name three functions defined above and what each does."
    )
    # ~3.3 chars/token for this code; fill ~75% of each window.
    for num_ctx in (4096, 16384, 32768):
        chars = int(num_ctx * 0.75 * 3.3)
        prompt = src[:chars] + question
        run(f"ctx{num_ctx}-cold", prompt, num_ctx, 128)
        run(f"ctx{num_ctx}-warm", prompt[: len(prompt) - 1] + "?", num_ctx, 128)

    # Code-understanding probe: the E0024 false positive found on 2026-12-08.
    lines = src.splitlines()
    start = next(i for i, l in enumerate(lines) if "E0024: type state mismatch" in l)
    snippet = "\n".join(lines[start:start + 240])
    probe = (
        "You are reviewing a Rust lint pass for a small programming language.\n\n"
        f"```rust\n{snippet}\n```\n\n"
        "This lint reports a false positive on this source code of the language:\n\n"
        "```\n"
        "fn pattern_bind_locals(pat: Pat, ctx: CodegenCtx) -> CodegenCtx {\n"
        "    match pat {\n"
        "        PVar(name) => local_add(ctx, name)\n"
        "        PVariantP(parts) => pattern_bind_locals(parts._1, ctx)\n"
        "        _ => ctx\n"
        "    }\n"
        "}\n"
        "```\n\n"
        "Error: E0024 type state mismatch — `pattern_bind_locals` expected `Pat`, got `CodegenCtx`.\n"
        "`Pat` and `CodegenCtx` are both declared with `type` in the same file, and "
        "`parts._1` really has type `Pat`.\n\n"
        "Explain the root cause in the lint code (cite the exact lines) and propose a minimal fix."
    )
    run("probe-e0024", probe, 16384, 700)


if __name__ == "__main__":
    main()
