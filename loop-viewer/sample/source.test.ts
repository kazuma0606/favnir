import { expect, it } from "vitest";

import { runningClock, sampleSource } from "./source.ts";
import { PRESENT, SAMPLE } from "./scenario.ts";

const states = (progress: { gates: readonly { state: string }[] } | null): string[] | undefined => progress?.gates.map((gate) => gate.state);

it("開いたときは、3 回目の評価の G3 にいる", async () => {
  const feed = await sampleSource(SAMPLE, () => Date.parse(PRESENT), "s").read(0);
  expect(states(feed.progress)?.slice(0, 4)).toEqual(["pass", "pass", "running", "waiting"]);
});

it("時計が進むと、続きのイベントが見えて途中経過は消える", async () => {
  let now = Date.parse(PRESENT);
  const source = sampleSource(SAMPLE, () => now, "s");
  const before = await source.read(0);
  now += 67_000;
  const after = await source.read(before.lastSeq);
  expect(after.events[0]).toMatchObject({ kind: "step.finished", payload: { status: "succeeded" } });
  expect(after.progress).toBeNull();
});

it("倍率を掛けて時計を進める", () => {
  let real = 1_000;
  const clock = runningClock(50_000, 20, () => real);
  real += 500;
  expect(clock()).toBe(60_000);
});
