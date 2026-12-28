import { expect, it } from "vitest";

import { duration, reasonWords, ruleName, stepWords } from "./words.ts";

it.each([
  [-5_000, "0 秒"],
  [59_400, "59 秒"],
  [59_600, "1 分 00 秒"],
  [185_000, "3 分 05 秒"],
  [3_725_000, "1 時間 02 分"],
])("経過 %d ミリ秒は「%s」", (milliseconds, expected) => {
  expect(duration(milliseconds)).toBe(expected);
});

it("知らない名前は、隠さずそのまま見せる", () => {
  expect(reasonWords("flaky_test")).toBe("flaky_test");
  expect(ruleName("R9")).toBe("R9");
  expect(stepWords("audit").short).toBe("audit");
});
