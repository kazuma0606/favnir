import type { Progress } from "../feed.ts";
import { Circuit } from "../parts/Circuit.tsx";
import { DiskBar } from "../parts/DiskBar.tsx";
import { GateGrid, useGates } from "../parts/Gates.tsx";
import { stepOf, type Gate } from "../record/contents.ts";
import { failedCount, hasStumbled, latestAttempt, openStep, type Position, type Run, type Step, type Task } from "../record/history.ts";
import { attemptHref, attemptsHref } from "../route.ts";
import { ATTEMPT_STATE, day, duration, gateName, reasonWords, sentence, stepWords } from "../words.ts";

/** これより長く記録が増えなければ、止まっているかもしれないと知らせる。1 つの段が普通にかかる時間より十分に長くする。 */
const SILENCE_MS = 30 * 60 * 1000;

interface Props {
  readonly run: Run;
  readonly now: number;
  readonly progress: Progress | null;
  readonly freeDiskBytes: number | null;
}

/** プロセスが落ちても run は「実行中」のまま残る（ADR-005 §3）。記録から分かるのは、記録が途絶えたことだけ。 */
function isSilent(run: Run, now: number): boolean {
  return run.state === "running" && now - run.lastAt > SILENCE_MS;
}

function headline(run: Run, position: Position | null, step: Step | null, now: number): string {
  if (run.state === "completed") return "すべてのタスクが終わりました";
  if (run.state === "stopped") {
    if (run.stopReason !== "needs_human") return "止まっています";
    return run.tasks.some((task) => task.state === "needs_human") ? "人の判断を待って、止まっています" : "人の判断は済みました。再開を待っています";
  }
  if (isSilent(run, now)) return "止まっているかもしれません";
  if (position === null) return "まもなく、最初の試みを始めます";
  if (step !== null) return stepWords(step.kind).now(position.attempt.number);
  return position.attempt.state === "running" ? "次の段へ移るところです" : "次の試みへ移るところです";
}

function explanation(run: Run, step: Step | null, gates: readonly Gate[] | null, now: number): string {
  if (run.state === "completed") return `${day(run.endedAt ?? now)} に終わりました。`;
  if (run.state === "stopped") return `${day(run.endedAt ?? now)} に止まりました。理由: ${reasonWords(run.stopReason)}。${sentence(run.detail)}`;
  if (isSilent(run, now)) {
    const place = step === null ? "" : `「${stepWords(step.kind).name}」の段の途中で、`;
    return `${place}${day(run.lastAt)} から ${duration(now - run.lastAt)}、記録が増えていません。`;
  }
  if (step === null) return "";
  const elapsed = duration(now - step.startedAt);
  if (step.kind !== "evaluate") return `この段に入ってから ${elapsed}たちました。`;
  const running = gates?.find((gate) => gate.state === "running");
  const place = running === undefined ? "どのゲートにいるかは、評価が終わるまで分かりません。" : `${gateName(running.id)}（${running.id}）を実行中。`;
  return `${place}評価に入ってから ${elapsed}たちました。`;
}

function tally(task: Task): string {
  const failed = failedCount(task);
  const aborted = task.attempts.filter((attempt) => attempt.state === "aborted").length;
  const parts = [failed > 0 && `不合格 ${failed} 回`, aborted > 0 && `中断 ${aborted} 回`].filter((part) => part !== false);
  return parts.length === 0 ? "不合格なし" : `ここまでに${parts.join("、")}`;
}

export function NowScreen({ run, now, progress, freeDiskBytes }: Props) {
  const position = latestAttempt(run);
  const step = position === null ? null : openStep(position.attempt);
  const evaluation = position === null ? null : stepOf(position.attempt, "evaluate");
  const gates = useGates(evaluation, progress);
  const waitingForHuman = run.tasks.filter((task) => task.state === "needs_human");
  const willEvaluate = position !== null && evaluation === null && position.attempt.state === "running" && !hasStumbled(position.attempt);

  return (
    <>
      <div className="lead">
        <h1>{headline(run, position, step, now)}</h1>
        <p>
          {explanation(run, step, gates.list, now)} <a href={attemptsHref()}>これまでの試みを見る</a>
        </p>
      </div>

      {waitingForHuman.length > 0 && (
        <section className="human">
          <h2>人の判断を待っているタスク</h2>
          <ul>
            {waitingForHuman.map((task) => (
              <li key={task.id}>
                <b>
                  {task.key} {task.title}
                </b>
                <span>
                  不合格 {failedCount(task)} 回。{sentence(task.detail)}
                </span>
              </li>
            ))}
          </ul>
        </section>
      )}

      {position !== null && (
        <Circuit attempt={position.attempt} now={now} progress={progress}>
          <span className="small">{position.attempt.state === "running" ? "いま回っているタスク" : "最後に回したタスク"}</span>
          <b className="circuit-task">
            {position.task.key} {position.task.title}
          </b>
          <span className="small">
            <a href={attemptHref(position.attempt.id)}>
              {position.attempt.number} 回目の試み（{ATTEMPT_STATE[position.attempt.state]}）
            </a>
            。{tally(position.task)}
          </span>
        </Circuit>
      )}

      <div className="columns">
        <section className="column-wide">
          <h2>評価の 8 つのゲート</h2>
          <GateGrid gates={willEvaluate ? { list: null, unknown: "まだ" } : gates} />
        </section>
        {freeDiskBytes !== null && <DiskBar freeBytes={freeDiskBytes} />}
      </div>
    </>
  );
}
