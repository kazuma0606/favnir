/** イベントの列から、画面が使う「run → task → attempt → step」の履歴を組み立てる。 */

import { parseEvent, RecordError, type ArtifactRef, type JsonObject, type WireEvent } from "./wire.ts";

export type StepState = "open" | "succeeded" | "failed" | "error" | "abandoned";
export type AttemptState = "running" | "passed" | "failed" | "aborted";
export type TaskState = "pending" | "in_progress" | "passed" | "needs_human";
export type RunState = "running" | "stopped" | "completed";

export interface Step {
  readonly id: string;
  /** 段の種類。知らない種類が増えても、そのままの名前で見せる。 */
  readonly kind: string;
  state: StepState;
  readonly startedAt: number;
  finishedAt: number | null;
  readonly intent: JsonObject;
  summary: JsonObject;
  detail: string;
  artifacts: readonly ArtifactRef[];
}

export interface Attempt {
  readonly id: string;
  readonly number: number;
  /** 始めたイベントの番号。順番は、戻り得る時刻ではなくこれで決める。 */
  readonly seq: number;
  state: AttemptState;
  reason: string | null;
  detail: string;
  readonly startedAt: number;
  finishedAt: number | null;
  readonly steps: Step[];
}

export interface Task {
  readonly id: string;
  readonly key: string;
  readonly title: string;
  state: TaskState;
  /** 人に回したとき、または戻したときの説明。 */
  detail: string;
  readonly attempts: Attempt[];
}

export interface Run {
  readonly id: string;
  state: RunState;
  stopReason: string | null;
  detail: string;
  readonly baseCommit: string;
  readonly roadmap: string;
  readonly deleVersion: string;
  readonly startedAt: number;
  endedAt: number | null;
  /** 最後の記録の時刻。 */
  lastAt: number;
  readonly tasks: Task[];
}

export interface History {
  readonly runs: readonly Run[];
  /** 読めなかったイベントの説明。1 件でもあれば、画面の内容は欠けているかもしれない。 */
  readonly problems: readonly string[];
}

function isStepResult(status: string): status is StepState {
  return status === "succeeded" || status === "failed" || status === "error";
}

function isOutcome(outcome: string): outcome is AttemptState {
  return outcome === "passed" || outcome === "failed" || outcome === "aborted";
}

function update<T extends object>(record: T, change: Partial<T>): void {
  Object.assign(record, change);
}

export function buildHistory(values: readonly unknown[]): History {
  const runs = new Map<string, Run>();
  const tasks = new Map<string, Task>();
  const attempts = new Map<string, Attempt>();
  const steps = new Map<string, Step>();
  const problems: string[] = [];

  function need<T>(map: Map<string, T>, id: string | null, event: WireEvent): T {
    const found = id === null ? undefined : map.get(id);
    if (found === undefined) throw new RecordError(`${event.seq} 番のイベント（${event.kind}）の対象 ${id} が、それより前の記録にありません`);
    return found;
  }

  function apply(event: WireEvent): void {
    const at = Date.parse(event.recorded_at);
    if (event.kind === "run.started") {
      runs.set(event.run_id, {
        id: event.run_id,
        state: "running",
        stopReason: null,
        detail: "",
        baseCommit: event.payload.base_commit,
        roadmap: event.payload.roadmap,
        deleVersion: event.payload.dele_version,
        startedAt: at,
        endedAt: null,
        lastAt: at,
        tasks: [],
      });
      return;
    }
    const run = need(runs, event.run_id, event);
    run.lastAt = at;
    switch (event.kind) {
      case "run.stopped":
        update(run, { state: "stopped", stopReason: event.payload.reason, detail: event.payload.detail, endedAt: at });
        return;
      case "run.resumed":
        update(run, { state: "running", stopReason: null, detail: event.payload.detail, endedAt: null });
        return;
      case "run.completed":
        update(run, { state: "completed", endedAt: at });
        return;
      case "task.added": {
        const task: Task = {
          id: event.task_id ?? "",
          key: event.payload.key,
          title: event.payload.title,
          state: "pending",
          detail: "",
          attempts: [],
        };
        tasks.set(task.id, task);
        run.tasks.push(task);
        return;
      }
    }
    const task = need(tasks, event.task_id, event);
    switch (event.kind) {
      case "task.started":
        task.state = "in_progress";
        return;
      case "task.passed":
        task.state = "passed";
        return;
      case "task.escalated":
        update(task, { state: "needs_human", detail: event.payload.detail });
        return;
      case "task.reopened":
        update(task, { state: "pending", detail: event.payload.detail });
        return;
      case "attempt.started": {
        const attempt: Attempt = {
          id: event.attempt_id ?? "",
          number: event.payload.number,
          seq: event.seq,
          state: "running",
          reason: null,
          detail: "",
          startedAt: at,
          finishedAt: null,
          steps: [],
        };
        attempts.set(attempt.id, attempt);
        task.attempts.push(attempt);
        return;
      }
    }
    const attempt = need(attempts, event.attempt_id, event);
    switch (event.kind) {
      case "attempt.finished": {
        const { outcome, reason, detail } = event.payload;
        if (!isOutcome(outcome)) throw new RecordError(`${event.seq} 番のイベントの outcome「${outcome}」を知りません`);
        update(attempt, { state: outcome, reason, detail, finishedAt: at });
        return;
      }
      case "step.started": {
        const step: Step = {
          id: event.step_id ?? "",
          kind: event.payload.step,
          state: "open",
          startedAt: at,
          finishedAt: null,
          intent: event.payload.intent,
          summary: {},
          detail: "",
          artifacts: event.artifacts,
        };
        steps.set(step.id, step);
        attempt.steps.push(step);
        return;
      }
    }
    const step = need(steps, event.step_id, event);
    // 指示のように、段を始めるときに付いた成果物も残す
    const artifacts = [...step.artifacts, ...event.artifacts];
    if (event.kind === "step.abandoned") {
      update(step, { state: "abandoned", detail: event.payload.detail, finishedAt: at, artifacts });
      return;
    }
    const { status, summary } = event.payload;
    if (!isStepResult(status)) throw new RecordError(`${event.seq} 番のイベントの status「${status}」を知りません`);
    update(step, { state: status, summary, finishedAt: at, artifacts });
  }

  for (const value of values) {
    try {
      apply(parseEvent(value));
    } catch (error) {
      if (!(error instanceof RecordError)) throw error;
      problems.push(error.message);
    }
  }
  return { runs: [...runs.values()], problems };
}

/** いま見せる run。動いているもの、無ければ最後に始めたもの。 */
export function currentRun(history: History): Run | null {
  return history.runs.find((run) => run.state === "running") ?? history.runs.at(-1) ?? null;
}

export interface Position {
  readonly task: Task;
  readonly attempt: Attempt;
}

/** run の中で最後に始めた試み。動いていれば、いまの試み。 */
export function latestAttempt(run: Run): Position | null {
  let latest: Position | null = null;
  for (const task of run.tasks) {
    const attempt = task.attempts.at(-1);
    if (attempt === undefined) continue;
    if (attempt.state === "running") return { task, attempt };
    if (latest === null || attempt.seq > latest.attempt.seq) latest = { task, attempt };
  }
  return latest;
}

export function openStep(attempt: Attempt): Step | null {
  return attempt.steps.find((step) => step.state === "open") ?? null;
}

export function findAttempt(history: History, attemptId: string): (Position & { readonly run: Run }) | null {
  for (const run of history.runs) {
    for (const task of run.tasks) {
      const attempt = task.attempts.find((item) => item.id === attemptId);
      if (attempt !== undefined) return { run, task, attempt };
    }
  }
  return null;
}

/** `succeeded` 以外で終わった段があるか。あれば、残りは後片づけだけになる（ADR-005 §3 の作業の順の前提）。 */
export function hasStumbled(attempt: Attempt): boolean {
  return attempt.steps.some((step) => step.state !== "open" && step.state !== "succeeded");
}

/** 規定回数に数えるのは不合格だけ（中断は数えない。ADR-005 §3）。 */
export function failedCount(task: Task): number {
  return task.attempts.filter((attempt) => attempt.state === "failed").length;
}
