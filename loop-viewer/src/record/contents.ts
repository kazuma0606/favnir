/** step の summary と成果物の中身を読む。形が決まっていない所が多いので、読めない項目は「無い」として扱う。 */

import type { Attempt, Step } from "./history.ts";
import { visible, visibleValue } from "./visible.ts";
import { isObject, type ArtifactRef, type JsonObject } from "./wire.ts";

/**
 * 成果物の名前。precheck.json は DELE v0.4.0 の spec の決まり。
 * ほかは Codex への依頼の時点で未定なので、仮の名前（決まったらここを直す）。
 */
export const ARTIFACT = {
  instruction: "instruction.md",
  response: "response.md",
  patch: "patch.diff",
  precheck: "precheck.json",
  evaluation: "result.json",
} as const;

function text(value: unknown): string | null {
  return typeof value === "string" ? value : null;
}

function number(value: unknown): number | null {
  return typeof value === "number" ? value : null;
}

function objects(value: unknown): JsonObject[] {
  return Array.isArray(value) ? value.filter(isObject) : [];
}

export function stepOf(attempt: Attempt, kind: string): Step | null {
  return attempt.steps.findLast((step) => step.kind === kind) ?? null;
}

export function artifactOf(step: Step | null, name: string): ArtifactRef | null {
  return step?.artifacts.find((item) => item.name === name) ?? null;
}

export interface WorkerInfo {
  readonly worker: string | null;
  readonly model: string | null;
  readonly inputTokens: number | null;
  readonly outputTokens: number | null;
}

export function workerInfo(step: Step): WorkerInfo {
  const { summary } = step;
  return {
    worker: text(summary.worker),
    model: text(summary.model),
    inputTokens: number(summary.input_tokens),
    outputTokens: number(summary.output_tokens),
  };
}

export interface Finding {
  readonly rule: string;
  readonly path: string;
  readonly detail: string;
}

export interface PrecheckSummary {
  readonly rejectRules: readonly string[];
  readonly notes: readonly Finding[];
  readonly notesTotal: number;
}

function finding(item: JsonObject): Finding {
  return { rule: text(item.rule) ?? "", path: text(item.path) ?? "", detail: text(item.detail) ?? "" };
}

export function precheckSummary(step: Step): PrecheckSummary {
  const { reject_rules, notes, notes_total } = step.summary;
  const list = objects(notes).map(finding);
  return {
    rejectRules: Array.isArray(reject_rules) ? reject_rules.filter((rule) => typeof rule === "string") : [],
    notes: list,
    notesTotal: number(notes_total) ?? list.length,
  };
}

function parseJson(content: string): JsonObject | null {
  try {
    const value: unknown = JSON.parse(content);
    return isObject(value) ? visibleValue(value) : null;
  } catch {
    return null;
  }
}

export interface PrecheckReport {
  /** 事前検査が比べた基準のコミット。 */
  readonly base: string | null;
  readonly rejects: readonly Finding[];
  readonly notes: readonly Finding[];
}

/** precheck.json（dele.precheck/2）。 */
export function precheckReport(content: string): PrecheckReport | null {
  const report = parseJson(content);
  if (report === null || !Array.isArray(report.findings)) return null;
  const findings = objects(report.findings);
  return {
    base: text(report.base),
    rejects: findings.filter((item) => item.decision === "reject").map(finding),
    notes: findings.filter((item) => item.decision === "note").map(finding),
  };
}

export type GateState = "pass" | "fail" | "error" | "skipped" | "known_failure" | "running" | "waiting" | "unknown";

export interface Gate {
  readonly id: string;
  readonly state: GateState;
  readonly seconds: number | null;
  readonly reason: string | null;
}

const GATE_RESULTS: readonly string[] = ["pass", "fail", "error", "skipped", "known_failure"] satisfies GateState[];

/** result.json（dele.eval/1）のゲートの一覧。 */
export function evaluationGates(content: string): Gate[] | null {
  const result = parseJson(content);
  if (result === null || !Array.isArray(result.gates)) return null;
  return objects(result.gates).map((gate) => {
    const status = text(gate.status) ?? "";
    return {
      id: text(gate.id) ?? "?",
      state: GATE_RESULTS.includes(status) ? (status as GateState) : "unknown",
      seconds: number(gate.seconds),
      reason: text(gate.reason),
    };
  });
}

export function blockingGates(gates: readonly Gate[]): Gate[] {
  const failed = gates.filter((gate) => gate.state === "fail");
  return failed.length > 0 ? failed : gates.filter((gate) => gate.state === "error");
}

export interface PatchLine {
  readonly type: "hunk" | "add" | "remove" | "context" | "meta";
  readonly text: string;
}

export interface PatchFile {
  path: string;
  added: number;
  removed: number;
  readonly lines: PatchLine[];
}

const HUNK = /^@@ -\d+(?:,(\d+))? \+\d+(?:,(\d+))? @@/;

/** 「--- a/…」「+++ b/…」の行のパス。空白を含むパスでは、git が行の末尾にタブを付ける。 */
function headerPath(line: string): string {
  return line.slice(4).replace(/\t.*$/, "").replace(/^[ab]\//, "");
}

/**
 * unified diff をファイルごとに分ける。Worker の返した壊れたパッチも見せるので、行数が見出しと合わなくても止めない。
 * ファイルの見出しが 1 つも無ければ空の配列（呼ぶ側は元の文字列を見せる）。
 */
export function parsePatch(content: string): PatchFile[] {
  const files: PatchFile[] = [];
  let oldLeft = 0;
  let newLeft = 0;
  // 「diff --git」の行で始めたファイルに、続く「---」「+++」の行を合わせる
  let awaitingNames = false;
  const lines = visible(content)
    .replace(/\r?\n$/, "")
    .split(/\r?\n/);

  for (let index = 0; index < lines.length; index += 1) {
    const line = lines[index] ?? "";
    const next = lines[index + 1] ?? "";
    if (line.startsWith("diff --git ")) {
      files.push({ path: line.slice(line.lastIndexOf(" b/") + 3), added: 0, removed: 0, lines: [] });
      awaitingNames = true;
      oldLeft = newLeft = 0;
      continue;
    }
    const file = files.at(-1);
    const inHunk = oldLeft > 0 || newLeft > 0;
    if (line.startsWith("--- ") && next.startsWith("+++ ")) {
      // 見出しの行数が多すぎる壊れたパッチでは、塊の途中に次のファイルが来る。残りがちょうど 1 行ずつなら、中身の行
      const isContent = inHunk && ((oldLeft === 1 && newLeft === 1) || !HUNK.test(lines[index + 2] ?? ""));
      if (!isContent) {
        const path = headerPath(next);
        const name = path === "/dev/null" ? headerPath(line) : path;
        if (awaitingNames && file !== undefined) file.path = name;
        else files.push({ path: name, added: 0, removed: 0, lines: [] });
        awaitingNames = false;
        oldLeft = newLeft = 0;
        index += 1;
        continue;
      }
    }
    if (file === undefined) continue;
    const hunk = HUNK.exec(line);
    if (hunk !== null) {
      oldLeft = Number(hunk[1] ?? 1);
      newLeft = Number(hunk[2] ?? 1);
      file.lines.push({ type: "hunk", text: line });
    } else if (line.startsWith("+")) {
      newLeft -= 1;
      file.added += 1;
      file.lines.push({ type: "add", text: line });
    } else if (line.startsWith("-")) {
      oldLeft -= 1;
      file.removed += 1;
      file.lines.push({ type: "remove", text: line });
    } else if (inHunk) {
      oldLeft -= 1;
      newLeft -= 1;
      file.lines.push({ type: "context", text: line });
    } else {
      file.lines.push({ type: "meta", text: line });
    }
  }
  return files;
}

/** このファイルで却下の理由になったテストの名前（規則 T1・T2・R4 の説明は「テスト <名前> …」で始まる）。 */
export function blamedTests(path: string, rejects: readonly Finding[]): ReadonlySet<string> {
  const names = rejects.filter((item) => item.path === path).map((item) => /^テスト (\w+) /.exec(item.detail)?.[1]);
  return new Set(names.filter((name) => name !== undefined));
}

/** 却下の理由になったテストの名前を含む、変更された行か。 */
export function isBlamed(line: PatchLine, tests: ReadonlySet<string>): boolean {
  if (tests.size === 0 || (line.type !== "add" && line.type !== "remove")) return false;
  return (line.text.match(/\w+/g) ?? []).some((word) => tests.has(word));
}
