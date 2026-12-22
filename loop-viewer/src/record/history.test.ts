import { describe, expect, it } from "vitest";

import { Recorder, type Ids } from "../../sample/recorder.ts";
import { buildHistory, currentRun, failedCount, findAttempt, latestAttempt, openStep } from "./history.ts";

function started(): { r: Recorder; run: Ids; task: Ids } {
  const r = new Recorder("2026-12-22T00:00:00.000Z");
  const run = { run_id: r.newId("run") };
  const task = { ...run, task_id: r.newId("task") };
  r.emit("run.started", run, { base_commit: "0".repeat(40), roadmap: "roadmap.md", dele_version: "0.6.0" });
  r.emit("task.added", task, { key: "favnir v1", title: "題" });
  r.emit("task.started", task, {});
  return { r, run, task };
}

function attempt(r: Recorder, task: Ids, number: number): Ids {
  const ids = { ...task, attempt_id: r.newId("att") };
  r.emit("attempt.started", ids, { number });
  return ids;
}

describe("buildHistory", () => {
  it("段の始まりと終わりを組にして、状態・時間・成果物を持たせる", () => {
    const { r, task } = started();
    const ids = attempt(r, task, 1);
    r.step(ids, "worker", 107, "succeeded", { summary: { model: "m" }, given: { "instruction.md": "i" }, files: { "patch.diff": "x" } });
    r.emit("step.started", { ...ids, step_id: r.newId("step") }, { step: "apply", intent: {} });

    const history = buildHistory(r.events);
    const position = latestAttempt(history.runs[0]!);
    const [worker, apply] = position!.attempt.steps;
    expect(worker).toMatchObject({ kind: "worker", state: "succeeded", summary: { model: "m" }, artifacts: [{ name: "instruction.md" }, { name: "patch.diff" }] });
    expect(worker!.finishedAt! - worker!.startedAt).toBe(107_000);
    expect(openStep(position!.attempt)).toBe(apply);
    expect(history.problems).toEqual([]);
  });

  it("途中で止まった段は、不合格とは別の状態で閉じる", () => {
    const { r, task } = started();
    const step = { ...attempt(r, task, 1), step_id: r.newId("step") };
    r.emit("step.started", step, { step: "worker", intent: {} });
    r.emit("step.abandoned", step, { detail: "止まった" });
    expect(latestAttempt(buildHistory(r.events).runs[0]!)!.attempt.steps[0]).toMatchObject({ state: "abandoned", detail: "止まった" });
  });

  it("中断は、規定回数に数えない", () => {
    const { r, task } = started();
    for (const [index, outcome] of (["failed", "aborted", "failed"] as const).entries()) {
      r.emit("attempt.finished", attempt(r, task, index + 1), { outcome, reason: outcome === "failed" ? "no_change" : "manual", detail: "" });
    }
    expect(failedCount(buildHistory(r.events).runs[0]!.tasks[0]!)).toBe(2);
  });

  it("人に回したタスクを戻すと、待ちが解ける", () => {
    const { r, task } = started();
    r.emit("task.escalated", task, { detail: "3 回落ちた" });
    expect(buildHistory(r.events).runs[0]!.tasks[0]).toMatchObject({ state: "needs_human", detail: "3 回落ちた" });
    r.emit("task.reopened", task, { detail: "題を直した" });
    expect(buildHistory(r.events).runs[0]!.tasks[0]).toMatchObject({ state: "pending", detail: "題を直した" });
  });

  it("止めた run を再開すると、止めた理由が消えて動いている扱いになる", () => {
    const { r, run } = started();
    r.emit("run.stopped", run, { reason: "limit", detail: "時間切れ" });
    expect(buildHistory(r.events).runs[0]).toMatchObject({ state: "stopped", stopReason: "limit" });
    r.emit("run.resumed", run, { detail: "続き" });
    expect(buildHistory(r.events).runs[0]).toMatchObject({ state: "running", stopReason: null, endedAt: null });
  });

  it("読めないイベントは飛ばして知らせ、残りは組み立てる", () => {
    const { r, task } = started();
    const ids = attempt(r, task, 1);
    const broken = { ...r.events.at(-1), seq: 99, kind: "attempt.renamed" };
    r.step(ids, "worktree", 4, "succeeded");
    const history = buildHistory([...r.events.slice(0, 4), broken, ...r.events.slice(4)]);
    expect(history.problems).toHaveLength(1);
    expect(history.problems[0]).toContain("99 番");
    expect(latestAttempt(history.runs[0]!)!.attempt.steps).toHaveLength(1);
  });

  it("対象の始まりが読めなかったイベントも、止まらずに知らせる", () => {
    const { r, task } = started();
    const ids = attempt(r, task, 1);
    r.step(ids, "worktree", 4, "succeeded");
    const history = buildHistory(r.events.filter((event) => event.kind !== "attempt.started"));
    expect(history.problems).toHaveLength(2);
  });
});

describe("どれを見せるか", () => {
  it("動いている run を、後から始めて止まった run より先に選ぶ", () => {
    const { r, run } = started();
    const second = { run_id: r.newId("run") };
    r.emit("run.started", second, { base_commit: "0".repeat(40), roadmap: "second.md", dele_version: "0.6.0" });
    expect(currentRun(buildHistory(r.events))!.id).toBe(run.run_id);
    r.emit("run.stopped", run, { reason: "manual", detail: "" });
    r.emit("run.stopped", second, { reason: "manual", detail: "" });
    expect(currentRun(buildHistory(r.events))!.id).toBe(second.run_id);
  });

  it("時計が戻っても、後から始めた試みを最後の試みとみなす", () => {
    const { r, run, task } = started();
    r.emit("attempt.finished", attempt(r, task, 1), { outcome: "aborted", reason: "manual", detail: "" });
    r.emit("task.escalated", task, { detail: "" });
    const second = { ...run, task_id: r.newId("task") };
    r.emit("task.added", second, { key: "favnir v2", title: "次" });
    r.emit("task.started", second, {});
    r.wait(-3600);
    r.emit("attempt.finished", attempt(r, second, 1), { outcome: "aborted", reason: "manual", detail: "" });
    expect(latestAttempt(buildHistory(r.events).runs[0]!)!.task.key).toBe("favnir v2");
  });

  it("前の run の試みも、ID で引ける", () => {
    const { r, run, task } = started();
    const ids = attempt(r, task, 1);
    r.emit("attempt.finished", ids, { outcome: "aborted", reason: "manual", detail: "" });
    r.emit("run.stopped", run, { reason: "manual", detail: "" });
    r.emit("run.started", { run_id: r.newId("run") }, { base_commit: "0".repeat(40), roadmap: "second.md", dele_version: "0.6.0" });
    const history = buildHistory(r.events);
    expect(findAttempt(history, ids.attempt_id!)!.run.id).toBe(run.run_id);
    expect(findAttempt(history, "att-none")).toBeNull();
  });
});
