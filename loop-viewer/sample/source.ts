/** 見本の記録を、時計に合わせて少しずつ見せる。ループが動いている様子を、本物が無くても見られるようにする。 */

import type { Source } from "../server/source.ts";
import type { Feed, Progress } from "../src/feed.ts";
import type { Gate } from "../src/record/contents.ts";
import type { Evaluation, Recording } from "./recorder.ts";

/** いまの時刻（ミリ秒）を返す。 */
export type Clock = () => number;

/** `start` から始めて、実際の `speed` 倍の速さで進む時計。0 なら止まったまま。 */
export function runningClock(start: number, speed: number, real: Clock = Date.now): Clock {
  const origin = real();
  return () => start + (real() - origin) * speed;
}

export function progressAt(evaluation: Evaluation, now: number): Progress {
  let startsAt = evaluation.startedAt;
  const gates = evaluation.gates.map((gate): Gate => {
    const start = startsAt;
    startsAt += (gate.seconds ?? 0) * 1000;
    if (now >= startsAt) return gate;
    if (now < start) return { ...gate, state: "waiting", seconds: null, reason: null };
    return { ...gate, state: "running", seconds: (now - start) / 1000, reason: null };
  });
  return { stepId: evaluation.stepId, gates };
}

export function sampleSource(recording: Recording, clock: Clock, id: string): Source {
  return {
    async read(after): Promise<Feed> {
      const now = clock();
      const visible = recording.events.filter((event) => Date.parse(event.recorded_at) <= now);
      // 終わった評価の結果は result.json にあるので、途中経過は開いている評価にだけ付ける
      const finished = new Set(visible.filter((event) => event.kind === "step.finished").map((event) => event.step_id));
      const open = recording.evaluations.find((item) => item.startedAt <= now && !finished.has(item.stepId));
      return {
        source: { kind: "sample", id },
        now: new Date(now).toISOString(),
        lastSeq: visible.at(-1)?.seq ?? 0,
        events: visible.filter((event) => event.seq > after),
        progress: open === undefined ? null : progressAt(open, now),
        freeDiskBytes: 52.6e9,
      };
    },
    async artifact(sha256): Promise<string | null> {
      return recording.artifacts.get(sha256) ?? null;
    },
  };
}
