/** 見本の記録を、DELE の出す形（ADR-005 の計画）で書いていく道具。 */

import { createHash } from "node:crypto";

import type { Gate } from "../src/record/contents.ts";
import type { ArtifactRef, EventKind, JsonObject, Payloads, WireEvent } from "../src/record/wire.ts";

export interface Ids {
  readonly run_id: string;
  readonly task_id?: string;
  readonly attempt_id?: string;
  readonly step_id?: string;
}

export type Files = Readonly<Record<string, string>>;

export interface StepContents {
  readonly summary?: JsonObject;
  /** 段を始めるときに付ける成果物。途中で止まっても残る。 */
  readonly given?: Files;
  /** 段が終わったときに付ける成果物。 */
  readonly files?: Files;
}

/** 評価の途中経過の見本。本物では、評価器が書く進み具合にあたる。 */
export interface Evaluation {
  readonly stepId: string;
  readonly startedAt: number;
  readonly gates: readonly Gate[];
}

export interface Recording {
  readonly events: readonly WireEvent[];
  readonly artifacts: ReadonlyMap<string, string>;
  readonly evaluations: readonly Evaluation[];
}

const REPEATED: readonly EventKind[] = ["run.stopped", "run.resumed", "task.started", "task.escalated", "task.reopened"];

export class Recorder implements Recording {
  readonly events: WireEvent[] = [];
  readonly artifacts = new Map<string, string>();
  readonly evaluations: Evaluation[] = [];
  now: number;
  readonly #repeats = new Map<string, number>();
  readonly #ids = new Map<string, number>();

  constructor(start: string) {
    this.now = Date.parse(start);
  }

  at(time: string): void {
    this.now = Date.parse(time);
  }

  wait(seconds: number): void {
    this.now += seconds * 1000;
  }

  newId(prefix: "run" | "task" | "att" | "step"): string {
    const next = (this.#ids.get(prefix) ?? 0) + 1;
    this.#ids.set(prefix, next);
    return `${prefix}-sample-${String(next).padStart(3, "0")}`;
  }

  save(name: string, content: string): ArtifactRef {
    const bytes = Buffer.from(content, "utf8");
    const sha256 = createHash("sha256").update(bytes).digest("hex");
    this.artifacts.set(sha256, content);
    return { name, sha256, size: bytes.length };
  }

  emit<K extends EventKind>(kind: K, ids: Ids, payload: Payloads[K], files: Files = {}): void {
    const target = ids.step_id ?? ids.attempt_id ?? ids.task_id ?? ids.run_id;
    let eventId = `${target}:${kind.slice(kind.indexOf(".") + 1)}`;
    if (REPEATED.includes(kind)) {
      const count = (this.#repeats.get(eventId) ?? 0) + 1;
      this.#repeats.set(eventId, count);
      eventId += `:${count}`;
    }
    this.events.push({
      seq: this.events.length + 1,
      event_id: eventId,
      kind,
      run_id: ids.run_id,
      task_id: ids.task_id ?? null,
      attempt_id: ids.attempt_id ?? null,
      step_id: ids.step_id ?? null,
      payload,
      artifacts: Object.entries(files).map(([name, content]) => this.save(name, content)),
      recorded_at: new Date(this.now).toISOString(),
      // kind と payload の組は、この関数の型の引数で合わせてある
    } as WireEvent);
  }

  /** 1 段を始めて終わらせる。 */
  step(ids: Ids, step: string, seconds: number, status: string, { summary = {}, given = {}, files = {} }: StepContents = {}): string {
    const stepIds = { ...ids, step_id: this.newId("step") };
    this.emit("step.started", stepIds, { step, intent: {} }, given);
    this.wait(seconds);
    this.emit("step.finished", stepIds, { status, summary }, files);
    return stepIds.step_id;
  }
}
