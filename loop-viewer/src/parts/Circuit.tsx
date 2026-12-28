import type { Progress } from "../feed.ts";
import { precheckSummary, stepOf } from "../record/contents.ts";
import { hasStumbled, type Attempt, type Step } from "../record/history.ts";
import { duration, isWork, LOOP, stepLook, stepTrouble, stepWords, type Look } from "../words.ts";

type StationState = Look | "skipped" | "waiting";

const WAITING_NOTES: Readonly<Record<string, string>> = {
  commit: "合格したときだけ",
  cleanup: "不合格でも必ず通る",
  report: "人が読むまとめ",
};

function stationState(kind: string, step: Step | null, attempt: Attempt): StationState {
  if (step !== null) return stepLook(step, attempt);
  return attempt.state !== "running" || (isWork(kind) && hasStumbled(attempt)) ? "skipped" : "waiting";
}

function stationNote(kind: string, state: StationState, step: Step | null, now: number, progress: Progress | null): string {
  if (step === null) return state === "skipped" ? "通らない" : (WAITING_NOTES[kind] ?? "まだ");
  if (state === "now") {
    const running = progress?.stepId === step.id ? progress.gates.findIndex((gate) => gate.state === "running") : -1;
    return running >= 0 ? `いまここ。${progress?.gates.length} つのうち ${running + 1} つ目` : `いまここ ${duration(now - step.startedAt)}`;
  }
  const time = duration((step.finishedAt ?? step.startedAt) - step.startedAt);
  // 途中で止まった段の時間には、再開するまで止まっていた時間も入るので出さない
  if (step.state === "abandoned") return stepTrouble(step);
  if (step.state !== "succeeded") return `${stepTrouble(step)} ${time}`;
  if (kind !== "precheck") return `済み ${time}`;
  const { notesTotal } = precheckSummary(step);
  return `通過 ${time}${notesTotal > 0 ? `、印 ${notesTotal} 件` : ""}`;
}

function entered(state: StationState): boolean {
  return state !== "waiting" && state !== "skipped";
}

/** ループを 1 周の路線として見せる図。 */
export function Circuit({ attempt, now, progress, children }: { attempt: Attempt; now: number; progress: Progress | null; children: React.ReactNode }) {
  const stations = LOOP.map((kind) => {
    const step = stepOf(attempt, kind);
    const state = stationState(kind, step, attempt);
    return { kind, state, note: stationNote(kind, state, step, now, progress) };
  });
  return (
    <div className="circuit">
      <ol aria-label="ループの段">
        {stations.map(({ kind, state, note }, index) => {
          const next = stations[index + 1];
          const reached = next !== undefined && entered(state) && entered(next.state);
          return (
            <li key={kind} data-state={state} data-reached={reached} aria-current={state === "now" ? "step" : undefined}>
              <b>{stepWords(kind).name}</b>
              <span>{note}</span>
            </li>
          );
        })}
      </ol>
      <span className="circuit-hint circuit-hint-down" aria-hidden="true">
        通過したら
      </span>
      <span className="circuit-hint circuit-hint-up" aria-hidden="true">
        次の試みへ
      </span>
      <div className="circuit-card">{children}</div>
    </div>
  );
}
