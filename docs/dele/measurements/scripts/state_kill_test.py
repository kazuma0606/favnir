"""同じ置き場の書き手を繰り返し強制終了し、確定通知と再生結果を照合する。

リポジトリのルートから uv run --locked --project loop python で実行する。
引数には未作成の試験専用ディレクトリを指定する。結果は標準出力、進み具合は標準エラー。
"""

import argparse
import json
import os
import random
import shutil
import sqlite3
import sys
import time
from collections import Counter
from contextlib import closing
from dataclasses import asdict, dataclass
from pathlib import Path

from dele import __version__
from dele.config import load_config
from dele.state.init import init_store
from dele.state.location import StateLocation, check_location, default_state_context, open_location
from dele.state.model import EventKind

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "loop" / "tests"))
from state_child import reopen, stop_child


@dataclass(frozen=True)
class Trial:
    round: int
    seed: int
    trigger: str
    delay_ms: int
    ready: bool
    different_pid: bool | None
    before: int
    last_reported: int
    last_seq: int
    committed: int
    lost: int
    verify_ok: bool
    unreferenced: int
    temporary: int
    lock_seconds: float
    open_seconds: float
    total_seconds: float
    ok: bool


def trial(location: StateLocation, rng: random.Random, number: int, before: int) -> Trial:
    trigger = "start" if number % 10 == 0 else "ready"
    delay = rng.randint(0, 300 if trigger == "start" else 1000)
    seed = rng.getrandbits(32)
    observation = stop_child(location.path, seed=seed, trigger=trigger, delay=delay / 1000)
    result = reopen(location, before, observation)
    return Trial(
        number, seed, trigger, delay, observation.ready, observation.different_pid,
        before, result.last_reported, result.last_seq, result.last_seq - before, result.lost,
        result.report.ok, result.report.unreferenced, result.report.temporary,
        round(result.lock_seconds, 6), round(result.open_seconds, 6), round(result.total_seconds, 6), result.ok,
    )


def measure(location: StateLocation, rounds: int, seed: int) -> bool:
    rng = random.Random(seed)
    trials: list[Trial] = []
    started = time.perf_counter()
    last = 0
    for i in range(1, rounds + 1):
        row = trial(location, rng, i, last)
        trials.append(row)
        last = row.last_seq
        print(f"{i}/{rounds} {row.trigger} ready={row.ready} seq={last} +{row.committed} "
              f"RTO={row.total_seconds:.3f}s ok={row.ok}", file=sys.stderr, flush=True)
        if not row.ok:
            break

    with closing(sqlite3.connect(location.database.as_uri() + "?mode=ro", uri=True, autocommit=True)) as db:
        counts = dict(db.execute("SELECT kind, count(*) FROM events GROUP BY kind ORDER BY kind"))
    delta = Counter(t.last_seq - t.last_reported for t in trials)
    longest = max(trials, key=lambda t: t.total_seconds)
    # 起動から時間を測った回は、たとえ ready が届いていても 150 回の条件には数えない。
    active = sum(t.trigger == "ready" and t.ready and t.committed > 0 for t in trials)
    required = ((rounds - rounds // 10) * 5 + 5) // 6  # 本計測は 180 回のうち 150 回
    ok = (len(trials) == rounds and all(t.ok for t in trials) and active >= required
          and sum(counts.values()) == last)
    data = {
        "schema": "dele.state.kill/1", "dele": __version__, "platform": sys.platform,
        "python": sys.version.split()[0], "sqlite": sqlite3.sqlite_version, "seed": seed,
        "requested_rounds": rounds, "rounds": len(trials), "ok": ok,
        "elapsed_seconds": round(time.perf_counter() - started, 6),
        "start_rounds": sum(t.trigger == "start" for t in trials),
        "ready_rounds": sum(t.trigger == "ready" for t in trials),
        "before_ready": sum(not t.ready for t in trials),
        "ready_with_commits": active, "required_ready_with_commits": required,
        "failed_rounds": sum(not t.ok for t in trials),
        "verify_failures": sum(not t.verify_ok for t in trials),
        "lost": sum(t.lost for t in trials),
        "last_seq_minus_reported": {str(k): delta[k] for k in sorted({0, 1, *delta})},
        "different_pid": sum(t.different_pid is True for t in trials),
        "unknown_pid": sum(t.different_pid is None for t in trials),
        "unreferenced": trials[-1].unreferenced, "temporary": trials[-1].temporary,
        "max_rto": {"round": longest.round, "seconds": longest.total_seconds, "events": longest.last_seq},
        "events": last, "by_kind": {kind.value: counts.get(kind.value, 0) for kind in EventKind},
        "trials": [asdict(t) for t in trials],
    }
    print(json.dumps(data, indent=2, allow_nan=False), flush=True)
    return ok


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path)
    parser.add_argument("--rounds", type=int, default=200)
    parser.add_argument("--seed", type=int, required=True)
    args = parser.parse_args()
    if args.rounds < 1:
        parser.error("--rounds は 1 以上を指定してください")
    context = default_state_context()
    config = load_config(state_dir=str(args.path), config_path=None)
    check_location(config, context)
    path = config.state_dir
    # 既存の空ディレクトリも使わない。片づけは自分が作った置き場に限る。
    try:
        path.mkdir(mode=0o700)
    except FileExistsError:
        parser.error("未作成の試験専用ディレクトリを指定してください")
    created = path.lstat()
    location = init_store(config, context).location
    try:
        return 0 if measure(location, args.rounds, args.seed) else 1
    finally:
        if open_location(config, context) != location or not os.path.samestat(path.lstat(), created):
            raise RuntimeError("試験の置き場が変わったため消しません")
        shutil.rmtree(path)


if __name__ == "__main__":
    raise SystemExit(main())
