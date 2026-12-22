import { useMemo } from "react";

import type { Progress } from "../feed.ts";
import { ARTIFACT, artifactOf, evaluationGates, type Gate, type GateState } from "../record/contents.ts";
import type { Step } from "../record/history.ts";
import { useArtifact } from "../useArtifact.ts";
import { gateDuration, GATE_IDS, gateName } from "../words.ts";

const LABELS: Readonly<Record<GateState, string>> = {
  pass: "通過",
  fail: "不合格",
  error: "判定できない",
  skipped: "実行しない",
  known_failure: "既知の失敗、実行しない",
  running: "実行中",
  waiting: "まだ",
  unknown: "不明",
};

export type Gates = { readonly list: readonly Gate[]; readonly unknown: null } | { readonly list: null; /** 分からない理由。 */ readonly unknown: string };

/** 評価のゲートの様子。終わっていれば結果、途中なら進み具合。 */
export function useGates(step: Step | null, progress: Progress | null): Gates {
  const { state, content } = useArtifact(artifactOf(step, ARTIFACT.evaluation));
  const result = useMemo(() => (content === null ? null : evaluationGates(content)), [content]);
  if (step === null) return { list: null, unknown: "評価していない" };
  if (result !== null) return { list: result, unknown: null };
  if (progress?.stepId === step.id) return { list: progress.gates, unknown: null };
  if (step.state === "open") return { list: null, unknown: "結果待ち" };
  if (step.state === "abandoned") return { list: null, unknown: "途中で止まった" };
  return { list: null, unknown: state === "loading" ? "読んでいます…" : "記録に無い" };
}

export function gateText(gate: Gate): string {
  const timed = gate.state === "pass" || gate.state === "fail" || gate.state === "error" || gate.state === "running";
  return timed && gate.seconds !== null ? `${LABELS[gate.state]} ${gateDuration(gate.seconds)}` : LABELS[gate.state];
}

export function GateGrid({ gates }: { gates: Gates }) {
  const shown = gates.list ?? GATE_IDS.map((id): Gate => ({ id, state: "waiting", seconds: null, reason: null }));
  return (
    <ul className="gates" aria-label="ゲート">
      {shown.map((gate) => (
        <li key={gate.id} data-state={gate.state}>
          <b>
            {gate.id} {gateName(gate.id)}
          </b>
          <span>{gates.unknown ?? gateText(gate)}</span>
        </li>
      ))}
    </ul>
  );
}
