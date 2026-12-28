import { expect, it } from "vitest";

import type { Feed } from "./feed.ts";
import { receive } from "./received.ts";

function feed(change: Partial<Feed>): Feed {
  return { source: { kind: "dele", id: "store-1" }, now: "2026-12-22T00:00:00.000Z", lastSeq: 0, events: [], progress: null, freeDiskBytes: null, ...change };
}

it("続きのイベントを後ろにつなぐ", () => {
  const first = receive(null, feed({ lastSeq: 2, events: ["a", "b"] }))!;
  expect(receive(first, feed({ lastSeq: 3, events: ["c"] }))!.events).toEqual(["a", "b", "c"]);
});

it("新しいイベントが無ければ、時計だけを進める", () => {
  const first = receive(null, feed({ lastSeq: 1, events: ["a"] }))!;
  const next = receive(first, feed({ lastSeq: 1, now: "2026-12-22T00:00:01.000Z" }))!;
  expect(next.events).toBe(first.events);
  expect(next.now - first.now).toBe(1000);
});

it("置き場が変わるか番号が戻ったら、つながずに読み直させる", () => {
  const first = receive(null, feed({ lastSeq: 5, events: ["a"] }))!;
  expect(receive(first, feed({ source: { kind: "dele", id: "store-2" }, lastSeq: 9 }))).toBeNull();
  expect(receive(first, feed({ lastSeq: 4 }))).toBeNull();
});
