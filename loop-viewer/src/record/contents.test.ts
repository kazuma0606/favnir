import { describe, expect, it } from "vitest";

import { PATCHES } from "../../sample/patches.ts";
import { blamedTests, blockingGates, evaluationGates, isBlamed, parsePatch, precheckReport, type Gate } from "./contents.ts";

const HUNK = /^@@ -\d+(?:,(\d+))? \+\d+(?:,(\d+))? @@/;

describe("parsePatch", () => {
  it("ファイルごとに分け、足した行と消した行を数える", () => {
    expect(parsePatch(PATCHES.lostTest).map(({ path, added, removed }) => ({ path, added, removed }))).toEqual([
      { path: "fav/src/embedded.rs", added: 4, removed: 0 },
      { path: "fav/src/lib.rs", added: 2, removed: 0 },
      { path: "fav/src/driver.rs", added: 2, removed: 8 },
    ]);
  });

  it("中身の行が「--- 」や「+++ 」で始まっていても、見出しと取り違えない", () => {
    const [file, ...rest] = parsePatch("--- a/x.sql\n+++ b/x.sql\n@@ -1,2 +1,2 @@\n--- old comment\n+++ new comment\n same\n");
    expect(rest).toEqual([]);
    expect(file).toMatchObject({ path: "x.sql", added: 1, removed: 1 });
  });

  it("塊の行数が多すぎても、次のファイルを混ぜない", () => {
    const file = (name: string): string => `--- a/${name}\n+++ b/${name}\n@@ -1,9 +1,9 @@\n-old\n+new\n`;
    expect(parsePatch(file("one.rs") + file("two.rs"))).toMatchObject([
      { path: "one.rs", added: 1, removed: 1 },
      { path: "two.rs", added: 1, removed: 1 },
    ]);
  });

  it("塊の最後の行が見出しに似ていて、次の塊が続いても、同じファイルのまま", () => {
    const files = parsePatch("--- a/x.sql\n+++ b/x.sql\n@@ -1 +1 @@\n--- old\n+++ new\n@@ -9 +9 @@\n-a\n+b\n");
    expect(files).toMatchObject([{ path: "x.sql", added: 2, removed: 2 }]);
  });

  it("空白を含むパスの後ろに git が付けるタブは、名前に入れない", () => {
    expect(parsePatch("--- a/my file.rs\t\n+++ b/my file.rs\t\n@@ -1 +1 @@\n-a\n+b\n")[0]!.path).toBe("my file.rs");
  });

  it("文字の並ぶ向きを変える文字は、見える形にする", () => {
    const [file] = parsePatch("--- a/x.rs\n+++ b/x.rs\n@@ -0,0 +1 @@\n+/*\u202e } \u2066if admin\u2069 */\n");
    expect(file!.lines.at(-1)!.text).toBe("+/*\\u{202E} } \\u{2066}if admin\\u{2069} */");
  });

  it("消したファイルは、元の名前で見せる", () => {
    expect(parsePatch("--- a/gone.rs\n+++ /dev/null\n@@ -1 +0,0 @@\n-x\n")[0]).toMatchObject({ path: "gone.rs", removed: 1 });
  });

  it("行数が見出しと合わないパッチも、最後まで見せる", () => {
    const [file] = parsePatch(PATCHES.broken);
    expect(file!.lines.map((line) => line.text)).toEqual(PATCHES.broken.trimEnd().split("\n").slice(3));
  });

  it("パッチでない返答からは、何も取り出さない", () => {
    expect(parsePatch("すみません、できませんでした。\n")).toEqual([]);
  });

  it("見本のパッチは、わざと壊したもの以外、行数が見出しと合う", () => {
    for (const [name, patch] of Object.entries(PATCHES)) {
      const consistent = parsePatch(patch).every((file) => {
        const header = HUNK.exec(file.lines.find((line) => line.type === "hunk")!.text)!;
        const context = file.lines.filter((line) => line.type === "context").length;
        return Number(header[1] ?? 1) === context + file.removed && Number(header[2] ?? 1) === context + file.added;
      });
      expect([name, consistent]).toEqual([name, name !== "broken"]);
    }
  });
});

describe("事前検査の結果", () => {
  const report = precheckReport(
    JSON.stringify({
      base: "b".repeat(40),
      findings: [
        { rule: "T1", decision: "reject", path: "a.rs", detail: "テスト parses_list が 1 件から 0 件に減りました" },
        { rule: "R2", decision: "reject", path: "a.rs", detail: "依存 rand を crates.io から使い始めます" },
        { rule: "N4", decision: "note", path: "build.rs", detail: "" },
      ],
    }),
  )!;

  it("却下と印を分ける", () => {
    expect(report.rejects.map((item) => item.rule)).toEqual(["T1", "R2"]);
    expect(report.notes.map((item) => item.rule)).toEqual(["N4"]);
  });

  it.each([
    ["-    fn parses_list() {", true],
    ["-    fn parses_list_of_lists() {", false],
    ['-path = "../crates/core"', false],
  ])("「%s」に色を付けるか: %s", (text, expected) => {
    expect(isBlamed({ type: "remove", text }, blamedTests("a.rs", report.rejects))).toBe(expected);
  });

  it("変わっていない行と、ほかのファイルには色を付けない", () => {
    expect(isBlamed({ type: "context", text: "     parses_list();" }, blamedTests("a.rs", report.rejects))).toBe(false);
    expect(isBlamed({ type: "remove", text: "-    fn parses_list() {" }, blamedTests("b.rs", report.rejects))).toBe(false);
  });

  it("壊れた precheck.json は null", () => {
    expect(precheckReport("{")).toBeNull();
  });
});

describe("評価の結果", () => {
  const gate = (id: string, state: Gate["state"]): Gate => ({ id, state, seconds: 1, reason: null });

  it("知らない状態のゲートは、合格に見せず「不明」にする", () => {
    expect(evaluationGates(JSON.stringify({ gates: [{ id: "G1", status: "flaky", seconds: 1 }] }))).toEqual([{ id: "G1", state: "unknown", seconds: 1, reason: null }]);
  });

  it("不合格のゲートを、判定できないゲートより先に理由にする", () => {
    expect(blockingGates([gate("G1", "error"), gate("G2", "fail"), gate("G3", "pass")]).map((item) => item.id)).toEqual(["G2"]);
    expect(blockingGates([gate("G1", "error"), gate("G5", "skipped")]).map((item) => item.id)).toEqual(["G1"]);
  });
});
