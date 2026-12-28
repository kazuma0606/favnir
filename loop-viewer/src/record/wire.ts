/**
 * DELE が出す記録の形。項目の名前を知っているのは、この src/record/ だけにする。
 *
 * まだ `dele state events --json` は無いので、ADR-005 §3・§4 と DELE v0.4.0 の spec「決めること 2」の計画の形で書いてある。
 * 実装で名前が変わったら、このファイルを直し、`npm run check` のエラーを追う。
 */

import { visibleValue } from "./visible.ts";

export type JsonObject = { readonly [key: string]: unknown };

export interface ArtifactRef {
  readonly name: string;
  readonly sha256: string;
  readonly size: number;
}

/** イベントの種類ごとの中身（payload）。 */
export interface Payloads {
  "run.started": { base_commit: string; roadmap: string; dele_version: string; evaluator_commit?: string };
  "run.stopped": { reason: string; detail: string };
  "run.resumed": { detail: string };
  "run.completed": Record<never, never>;
  "task.added": { key: string; title: string };
  "task.started": Record<never, never>;
  "task.passed": Record<never, never>;
  "task.escalated": { detail: string };
  "task.reopened": { detail: string };
  "attempt.started": { number: number };
  "attempt.finished": { outcome: string; reason: string | null; detail: string };
  "step.started": { step: string; intent: JsonObject };
  "step.finished": { status: string; summary: JsonObject };
  "step.abandoned": { detail: string };
}

export type EventKind = keyof Payloads;

interface Envelope {
  readonly seq: number;
  readonly event_id: string;
  readonly run_id: string;
  readonly task_id: string | null;
  readonly attempt_id: string | null;
  readonly step_id: string | null;
  readonly artifacts: readonly ArtifactRef[];
  readonly recorded_at: string;
}

export type WireEvent = {
  [K in EventKind]: Envelope & { readonly kind: K; readonly payload: Readonly<Payloads[K]> };
}[EventKind];

type FieldType = "string" | "number" | "object" | "string|null";

/** 必須の項目。書き忘れと打ち間違いは型で見つかる。 */
const REQUIRED: { [K in EventKind]: { [F in RequiredKeys<Payloads[K]>]: FieldType } } = {
  "run.started": { base_commit: "string", roadmap: "string", dele_version: "string" },
  "run.stopped": { reason: "string", detail: "string" },
  "run.resumed": { detail: "string" },
  "run.completed": {},
  "task.added": { key: "string", title: "string" },
  "task.started": {},
  "task.passed": {},
  "task.escalated": { detail: "string" },
  "task.reopened": { detail: "string" },
  "attempt.started": { number: "number" },
  "attempt.finished": { outcome: "string", reason: "string|null", detail: "string" },
  "step.started": { step: "string", intent: "object" },
  "step.finished": { status: "string", summary: "object" },
  "step.abandoned": { detail: "string" },
};

type RequiredKeys<T> = { [K in keyof T]-?: undefined extends T[K] ? never : K }[keyof T];

/** 種類の前半ごとに要る ID。 */
const REQUIRED_IDS = {
  run: ["run_id"],
  task: ["run_id", "task_id"],
  attempt: ["run_id", "task_id", "attempt_id"],
  step: ["run_id", "task_id", "attempt_id", "step_id"],
} as const;

/** 1 つのイベントを読めないときの誤り。画面は止めず、読めなかったことを知らせる。 */
export class RecordError extends Error {}

export function isObject(value: unknown): value is JsonObject {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function matches(value: unknown, type: FieldType): boolean {
  switch (type) {
    case "object":
      return isObject(value);
    case "string|null":
      return value === null || typeof value === "string";
    default:
      return typeof value === type;
  }
}

function isKind(kind: string): kind is EventKind {
  return Object.hasOwn(REQUIRED, kind);
}

function parseArtifacts(value: unknown, where: string): ArtifactRef[] {
  if (!Array.isArray(value)) throw new RecordError(`${where} に artifacts がありません`);
  return value.map((item: unknown) => {
    if (!isObject(item) || typeof item.name !== "string" || typeof item.sha256 !== "string" || typeof item.size !== "number") {
      throw new RecordError(`${where} の成果物の参照を読めません`);
    }
    return { name: item.name, sha256: item.sha256, size: item.size };
  });
}

/** 外から来た 1 件を確かめて {@link WireEvent} にする。知らない項目は無視する（任意の項目が増えても動くように）。 */
export function parseEvent(value: unknown): WireEvent {
  if (!isObject(value)) throw new RecordError("object でないイベントがあります");
  if (typeof value.seq !== "number") throw new RecordError("seq の無いイベントがあります");
  const kind = value.kind;
  if (typeof kind !== "string") throw new RecordError(`${value.seq} 番のイベントに kind がありません`);
  const where = `${value.seq} 番のイベント（${kind}）`;
  if (!isKind(kind)) throw new RecordError(`${where} は、この画面の知らない種類です`);

  if (typeof value.recorded_at !== "string" || Number.isNaN(Date.parse(value.recorded_at))) {
    throw new RecordError(`${where} の recorded_at を読めません`);
  }
  for (const id of REQUIRED_IDS[kind.split(".")[0] as keyof typeof REQUIRED_IDS]) {
    if (typeof value[id] !== "string") throw new RecordError(`${where} に ${id} がありません`);
  }
  const payload = value.payload;
  if (!isObject(payload)) throw new RecordError(`${where} に payload がありません`);
  for (const [field, type] of Object.entries<FieldType>(REQUIRED[kind])) {
    if (!matches(payload[field], type)) throw new RecordError(`${where} の ${field} を読めません`);
  }
  return {
    seq: value.seq,
    event_id: typeof value.event_id === "string" ? value.event_id : "",
    kind,
    run_id: value.run_id,
    task_id: value.task_id ?? null,
    attempt_id: value.attempt_id ?? null,
    step_id: value.step_id ?? null,
    payload: visibleValue(payload),
    artifacts: parseArtifacts(value.artifacts, where),
    recorded_at: value.recorded_at,
    // 上で種類ごとの ID と項目を確かめてある
  } as WireEvent;
}
