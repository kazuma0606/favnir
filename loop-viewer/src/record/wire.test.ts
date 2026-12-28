import { describe, expect, it } from "vitest";

import { SAMPLE } from "../../sample/scenario.ts";
import { parseEvent } from "./wire.ts";

const event = {
  seq: 7,
  event_id: "att-1:started",
  kind: "attempt.started",
  run_id: "run-1",
  task_id: "task-1",
  attempt_id: "att-1",
  step_id: null,
  payload: { number: 1 },
  artifacts: [],
  recorded_at: "2026-12-22T01:02:11.000Z",
};

describe("parseEvent", () => {
  it("計画の形のイベントを、そのまま読む", () => {
    expect(parseEvent(event)).toEqual(event);
  });

  it("任意の項目が増えていても読む", () => {
    expect(parseEvent({ ...event, note: "x", payload: { number: 1, budget: 3 } }).kind).toBe("attempt.started");
  });

  it.each([
    ["項目の名前が変わった", { payload: { attempt_number: 1 } }, "7 番のイベント（attempt.started） の number を読めません"],
    ["知らない種類", { kind: "attempt.paused" }, "7 番のイベント（attempt.paused） は、この画面の知らない種類です"],
    ["オブジェクトの元からある名前の種類", { kind: "toString" }, "知らない種類"],
    ["要る ID が無い", { attempt_id: null }, "attempt_id がありません"],
    ["時刻が読めない", { recorded_at: "きのう" }, "recorded_at を読めません"],
    ["成果物の参照が壊れている", { artifacts: [{ name: "patch.diff" }] }, "成果物の参照を読めません"],
  ])("%s ときは、どのイベントかを言って断る", (_, change, message) => {
    expect(() => parseEvent({ ...event, ...change })).toThrow(message);
  });

  it("見本の記録は、すべて読める", () => {
    expect(SAMPLE.events.map(parseEvent)).toEqual(SAMPLE.events);
  });
});
