import type { Progress } from "../feed.ts";
import { useGates } from "../parts/Gates.tsx";
import { blockingGates } from "../record/contents.ts";
import { failedCount, type Attempt, type Run, type Step, type Task } from "../record/history.ts";
import { attemptHref, attemptsHref } from "../route.ts";
import { day, duration, gateName, LOOP, reasonWords, runName, RUN_STATE, stepLook, stepTrouble, stepWords, TASK_STATE, type Look } from "../words.ts";

interface Live {
  readonly now: number;
  readonly progress: Progress | null;
}

export function AttemptsScreen({ run, runs, now, progress }: { run: Run; runs: readonly Run[] } & Live) {
  const tried = run.tasks.filter((task) => task.attempts.length > 0).toSorted((a, b) => lastSeq(b) - lastSeq(a));
  const untried = run.tasks.filter((task) => task.attempts.length === 0);
  const attempts = tried.reduce((sum, task) => sum + task.attempts.length, 0);
  const passed = run.tasks.filter((task) => task.state === "passed").length;

  return (
    <>
      <div className="lead-row">
        <div className="lead">
          <h1>{attempts === 0 ? "まだ何も試していません" : `${attempts} 回試して、合格は ${passed} 件`}</h1>
          <p>帯の長さが、候補の進めた所。色の付いた所で止まりました。</p>
        </div>
        <ul className="legend" aria-label="帯の色">
          <li data-look="done">済み</li>
          <li data-look="now">いま</li>
          <li data-look="failed">不合格（回数に数える）</li>
          <li data-look="aborted">中断など（数えない）</li>
        </ul>
      </div>

      {runs.length > 1 && (
        <label className="run-picker">
          見る run
          <select value={run.id} onChange={(event) => (window.location.hash = attemptsHref(event.target.value))}>
            {runs.toReversed().map((item) => (
              <option key={item.id} value={item.id}>
                {day(item.startedAt)} {runName(item)}（{RUN_STATE[item.state]}）
              </option>
            ))}
          </select>
        </label>
      )}

      {tried.map((task) => (
        <TaskAttempts key={task.id} task={task} now={now} progress={progress} />
      ))}

      {untried.length > 0 && (
        <section>
          <h2>このあとのタスク</h2>
          <ul className="untried">
            {untried.map((task) => (
              <li key={task.id}>
                {task.key} {task.title}
              </li>
            ))}
          </ul>
        </section>
      )}
    </>
  );
}

function lastSeq(task: Task): number {
  return task.attempts.at(-1)?.seq ?? 0;
}

function TaskAttempts({ task, now, progress }: { task: Task } & Live) {
  const failed = failedCount(task);
  // 知らない種類の段が増えても、列を足して見せる
  const known: readonly string[] = LOOP;
  const extra = new Set(task.attempts.flatMap((attempt) => attempt.steps.map((step) => step.kind)).filter((kind) => !known.includes(kind)));
  const kinds = [...known, ...extra];
  const title = `${task.key} ${task.title}`;
  return (
    <section>
      <div className="task-head">
        <h2>{title}</h2>
        <b data-state={task.state}>{TASK_STATE[task.state]}</b>
        <span className="small">{failed === 0 ? "不合格なし" : `不合格 ${failed} 回`}</span>
      </div>
      {task.detail !== "" && <p className="task-detail">{task.detail}</p>}
      <div className="table-frame" role="region" aria-label={`${title} の試みの表`} tabIndex={0}>
        <table>
          <colgroup>
            <col className="col-attempt" />
            {kinds.map((kind) => (
              <col key={kind} className={kind === "evaluate" ? "col-evaluate" : undefined} />
            ))}
            <col className="col-result" />
          </colgroup>
          <thead>
            <tr>
              <th scope="col">試み</th>
              {kinds.map((kind) => (
                <th key={kind} scope="col">
                  {stepWords(kind).short}
                </th>
              ))}
              <th scope="col">結果</th>
            </tr>
          </thead>
          <tbody>
            {task.attempts.toReversed().map((attempt) => (
              <tr key={attempt.id}>
                <th scope="row">
                  <a href={attemptHref(attempt.id)}>{attempt.number} 回目</a>
                </th>
                {kinds.map((kind) => (
                  <td key={kind}>
                    <StepCell attempt={attempt} steps={attempt.steps.filter((step) => step.kind === kind)} now={now} progress={progress} />
                  </td>
                ))}
                <td className="result">
                  <Result attempt={attempt} />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

function StepCell({ attempt, steps, now, progress }: { attempt: Attempt; steps: readonly Step[] } & Live) {
  const step = steps.at(-1);
  if (step === undefined) return null;
  const again = steps.length > 1 ? ` ×${steps.length}` : "";
  const look = stepLook(step, attempt);
  const label = look === "done" || look === "now" ? duration((step.finishedAt ?? now) - step.startedAt) : step.state === "abandoned" ? "中断" : stepTrouble(step);
  if (step.kind === "evaluate" && (look === "now" || look === "failed")) {
    return (
      <Bar look={look}>
        <EvaluateLabel step={step} progress={progress} fallback={label} />
      </Bar>
    );
  }
  return <Bar look={look}>{label + again}</Bar>;
}

function Bar({ look, children }: { look: Look; children: React.ReactNode }) {
  return (
    <div className="bar" data-look={look}>
      {children}
    </div>
  );
}

/** 評価のどのゲートにいるか、またはどのゲートで落ちたか。 */
function EvaluateLabel({ step, progress, fallback }: { step: Step; progress: Progress | null; fallback: string }) {
  const gates = useGates(step, progress).list ?? [];
  const shown = step.state === "open" ? gates.filter((gate) => gate.state === "running") : blockingGates(gates);
  const first = shown[0];
  if (first === undefined) return fallback;
  return `${first.id} ${gateName(first.id)}${shown.length > 1 ? ` ほか ${shown.length - 1}` : ""}`;
}

function Result({ attempt }: { attempt: Attempt }) {
  if (attempt.state === "running") return <b className="now">実行中</b>;
  if (attempt.state === "passed") {
    return (
      <>
        <b>合格</b>
        {attempt.detail !== "" && <span>{attempt.detail}</span>}
      </>
    );
  }
  return <span>{attempt.detail || reasonWords(attempt.reason)}</span>;
}
