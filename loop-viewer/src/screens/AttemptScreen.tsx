import { useMemo } from "react";

import type { Progress } from "../feed.ts";
import { gateText, useGates } from "../parts/Gates.tsx";
import { LongText } from "../parts/LongText.tsx";
import { PatchView } from "../parts/PatchView.tsx";
import { ARTIFACT, artifactOf, blockingGates, parsePatch, precheckReport, precheckSummary, stepOf, workerInfo, type Finding, type Gate, type PatchFile, type PrecheckReport } from "../record/contents.ts";
import type { Attempt, Position, Run, Step } from "../record/history.ts";
import { attemptsHref } from "../route.ts";
import { useArtifact, type Artifact } from "../useArtifact.ts";
import { attemptHeadline, ATTEMPT_STATE, clock, day, duration, gateName, ruleName, sentence, stepLook, stepWords, troubleTitle } from "../words.ts";

const NO_FINDINGS: readonly Finding[] = [];

interface Props extends Position {
  readonly run: Run;
  readonly now: number;
  readonly progress: Progress | null;
}

export function AttemptScreen({ run, task, attempt, now, progress }: Props) {
  const worker = stepOf(attempt, "worker");
  const precheck = stepOf(attempt, "precheck");
  const evaluation = stepOf(attempt, "evaluate");
  const instruction = useArtifact(artifactOf(worker, ARTIFACT.instruction));
  const response = useArtifact(artifactOf(worker, ARTIFACT.response));
  const patch = useArtifact(artifactOf(worker, ARTIFACT.patch));
  const checked = useArtifact(artifactOf(precheck, ARTIFACT.precheck));
  const gates = useGates(evaluation, progress).list;
  const files = useMemo(() => (patch.content === null ? null : parsePatch(patch.content)), [patch.content]);
  const report = useMemo(() => (checked.content === null ? null : precheckReport(checked.content)), [checked.content]);

  return (
    <>
      <div className="lead">
        <p className="small">
          <a href={attemptsHref(run.id)}>試みの一覧</a> ／ {task.key} {task.title} ／ {attempt.number} 回目 ／{" "}
          <b data-state={attempt.state}>{ATTEMPT_STATE[attempt.state]}</b>
        </p>
        <h1>{attemptHeadline(attempt)}</h1>
        <p>
          {sentence(attempt.detail)}
          {attempt.state !== "running" && evaluation === null && "評価はしていません。"}
          {day(attempt.startedAt)} から、{attempt.state === "running" ? "ここまで" : "全体で"} {duration((attempt.finishedAt ?? now) - attempt.startedAt)}。
        </p>
      </div>

      <div className="columns">
        <section className="column-log">
          <h2>起きたこと</h2>
          <Log run={run} attempt={attempt} now={now} base={report?.base ?? null} files={files} gates={gates} />
        </section>
        <div className="column-wide sections">
          <Verdict attempt={attempt} precheck={precheck} report={report} gates={gates} />
          <section>
            <h2>Worker に渡した指示</h2>
            <Contents artifact={instruction} missing={attempt.state === "running" ? "まだありません。" : "指示は記録に残っていません。"}>
              {(content) => <LongText content={content} label="指示" />}
            </Contents>
            {worker !== null && <WorkerLine step={worker} />}
          </section>
          <section>
            <h2>返ってきたパッチ</h2>
            <Contents artifact={patch} missing={attempt.state === "running" ? "まだありません。" : "パッチは記録に残っていません。"}>
              {(content) => (files !== null && files.length > 0 ? <PatchView files={files} rejects={report?.rejects ?? NO_FINDINGS} /> : <LongText content={content} label="パッチ" />)}
            </Contents>
          </section>
          {response.content !== null && (
            <details className="response">
              <summary>Worker の返答の全文</summary>
              <LongText content={response.content} label="返答" />
            </details>
          )}
        </div>
      </div>
    </>
  );
}

function Contents({ artifact, missing, children }: { artifact: Artifact; missing: string; children: (content: string) => React.ReactNode }) {
  switch (artifact.state) {
    case "ready":
      return children(artifact.content);
    case "loading":
      return <p className="box">読んでいます…</p>;
    case "missing":
      return <p className="box">記録には参照がありますが、中身を読めませんでした。</p>;
    default:
      return <p className="box">{missing}</p>;
  }
}

function WorkerLine({ step }: { step: Step }) {
  const { worker, model, inputTokens, outputTokens } = workerInfo(step);
  const parts = [
    worker !== null && `Worker ${worker}`,
    model !== null && `モデル ${model}`,
    inputTokens !== null && `渡した量 ${inputTokens.toLocaleString("ja-JP")} トークン`,
    outputTokens !== null && `返答 ${outputTokens.toLocaleString("ja-JP")} トークン`,
  ].filter((part) => part !== false);
  return parts.length === 0 ? null : <p className="small">{parts.join(" ／ ")}</p>;
}

function patchSize(files: readonly PatchFile[]): string {
  const added = files.reduce((sum, file) => sum + file.added, 0);
  const removed = files.reduce((sum, file) => sum + file.removed, 0);
  return `${files.length} ファイル、${added} 行追加、${removed} 行削除`;
}

interface Entry {
  readonly key: string;
  readonly at: number;
  readonly look: "plain" | "now" | "failed" | "aborted";
  readonly title: string;
  readonly note: string;
}

interface LogProps {
  readonly run: Run;
  readonly attempt: Attempt;
  readonly now: number;
  /** この試みの基準のコミット。前のタスクがコミットされると変わるので、run を始めたときのものとは限らない。 */
  readonly base: string | null;
  readonly files: readonly PatchFile[] | null;
  readonly gates: readonly Gate[] | null;
}

function Log({ run, attempt, now, base, files, gates }: LogProps) {
  const start = base === null ? `run を始めたときの基準のコミットは ${run.baseCommit.slice(0, 7)}` : `基準のコミットは ${base.slice(0, 7)}`;
  const entries: Entry[] = [{ key: "start", at: attempt.startedAt, look: "plain", title: `${attempt.number} 回目の試みを始めた`, note: start }];
  const lastWorker = stepOf(attempt, "worker");
  for (const step of attempt.steps) {
    const words = stepWords(step.kind);
    if (step.kind === "worker") entries.push({ key: `${step.id}-asked`, at: step.startedAt, look: "plain", title: "Worker に頼んだ", note: "" });
    if (step.state === "open") {
      entries.push({ key: step.id, at: step.startedAt, look: "now", title: words.now(attempt.number), note: `ここまで ${duration(now - step.startedAt)}` });
      continue;
    }
    const at = step.finishedAt ?? step.startedAt;
    const notes = [duration(at - step.startedAt)];
    const look = stepLook(step, attempt);
    if (step.state === "abandoned") {
      entries.push({ key: step.id, at, look: "aborted", title: troubleTitle(step, attempt), note: step.detail });
      continue;
    }
    if (step === lastWorker && files !== null && files.length > 0) notes.push(patchSize(files));
    if (step.kind === "precheck") {
      const { rejectRules, notesTotal } = precheckSummary(step);
      notes.push(...rejectRules.map(ruleName));
      if (notesTotal > 0) notes.push(`印 ${notesTotal} 件`);
    }
    if (step.kind === "evaluate" && step.state !== "succeeded" && gates !== null) {
      notes.push(...blockingGates(gates).map((gate) => `${gate.id} ${gateName(gate.id)}`));
    }
    const title = step.state === "succeeded" ? words.done : troubleTitle(step, attempt);
    entries.push({ key: step.id, at, look: look === "done" ? "plain" : look, title, note: notes.join("。") });
  }
  if (attempt.finishedAt !== null) {
    const note = attempt.state === "failed" ? "規定回数に 1 回と数える" : attempt.state === "aborted" ? "規定回数には数えない" : "";
    entries.push({ key: "end", at: attempt.finishedAt, look: "plain", title: `${ATTEMPT_STATE[attempt.state]}として閉じた`, note });
  }
  return (
    <ol className="log">
      {entries.map((entry) => (
        <li key={entry.key} data-look={entry.look}>
          <time dateTime={new Date(entry.at).toISOString()}>{clock(entry.at)}</time>
          <div>
            <b>{entry.title}</b>
            {entry.note !== "" && <span>{entry.note}</span>}
          </div>
        </li>
      ))}
    </ol>
  );
}

/** なぜその結果になったか。却下の根拠、落ちたゲート、通過しても人に見てほしい印。 */
function Verdict({ attempt, precheck, report, gates }: { attempt: Attempt; precheck: Step | null; report: PrecheckReport | null; gates: readonly Gate[] | null }) {
  const summary = precheck === null ? null : precheckSummary(precheck);
  // summary の印は 20 件までなので、全部が入っている precheck.json の方を使う
  const notes = report?.notes ?? summary?.notes ?? NO_FINDINGS;
  const hidden = (summary?.notesTotal ?? 0) - notes.length;
  const rejected = precheck?.state === "failed";
  const explained = gates?.some((gate) => gate.reason !== null);
  if (!rejected && gates === null && notes.length === 0) return null;
  return (
    <section>
      <h2>{attempt.state === "running" ? "ここまでの判定" : "判定の根拠"}</h2>
      {rejected && <Findings title="却下" findings={report?.rejects ?? summary?.rejectRules.map((rule) => ({ rule, path: "", detail: "" })) ?? NO_FINDINGS} />}
      {gates !== null && (
        <table className="gate-table">
          <thead>
            <tr>
              <th scope="col">ゲート</th>
              <th scope="col">結果</th>
              {explained && <th scope="col">理由</th>}
            </tr>
          </thead>
          <tbody>
            {gates.map((gate) => (
              <tr key={gate.id} data-state={gate.state}>
                <th scope="row">
                  {gate.id} {gateName(gate.id)}
                </th>
                <td>{gateText(gate)}</td>
                {explained && <td>{gate.reason}</td>}
              </tr>
            ))}
          </tbody>
        </table>
      )}
      {notes.length > 0 && <Findings title="印（マージの前に人が見る）" findings={notes} />}
      {hidden > 0 && <p className="small">印はほかに {hidden} 件あります（precheck.json を読めないので、ここには出せません）</p>}
    </section>
  );
}

function Findings({ title, findings }: { title: string; findings: readonly Finding[] }) {
  return (
    <ul className="findings" aria-label={title}>
      {findings.map((item, index) => (
        <li key={index}>
          <b>{ruleName(item.rule)}</b> <span className="small">{title}</span>
          {item.detail !== "" && <span>{item.detail}</span>}
          {item.path !== "" && <span className="mono">{item.path}</span>}
        </li>
      ))}
    </ul>
  );
}
