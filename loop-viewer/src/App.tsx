import { useEffect, useMemo } from "react";

import { buildHistory, currentRun, findAttempt, type Run } from "./record/history.ts";
import { attemptsHref, NOW_HREF, parseRoute, useHash, type Route } from "./route.ts";
import { AttemptScreen } from "./screens/AttemptScreen.tsx";
import { AttemptsScreen } from "./screens/AttemptsScreen.tsx";
import { NowScreen } from "./screens/NowScreen.tsx";
import { useFeed } from "./useFeed.ts";
import { runName, RUN_STATE } from "./words.ts";

const NO_EVENTS: readonly unknown[] = [];
const TITLES = { now: "いま", attempts: "試み", attempt: "1 回の試み" } as const;

export function App() {
  const { received, error } = useFeed();
  const events = received?.events ?? NO_EVENTS;
  const history = useMemo(() => buildHistory(events), [events]);
  const hash = useHash();
  const route = parseRoute(hash);

  useEffect(() => {
    document.title = `${TITLES[route.screen]} - DELE`;
    window.scrollTo(0, 0);
  }, [hash, route.screen]);

  const shown = route.screen === "attempt" ? findAttempt(history, route.attemptId) : null;
  const listed = route.screen === "attempts" ? history.runs.find((run) => run.id === route.runId) : undefined;
  const run = shown?.run ?? listed ?? currentRun(history);

  let body;
  if (received === null) {
    body = <p className="empty">{error === null ? "記録を読んでいます…" : "まだ記録を読めていません。"}</p>;
  } else if (run === null) {
    body = <p className="empty">まだ run がありません。ループを始めると、ここに出ます。</p>;
  } else if (route.screen === "attempts") {
    body = <AttemptsScreen run={run} runs={history.runs} now={received.now} progress={received.progress} />;
  } else if (route.screen === "attempt") {
    body =
      shown === null ? (
        <p className="empty">
          この試みは記録にありません。<a href={attemptsHref()}>試みの一覧へ</a>
        </p>
      ) : (
        <AttemptScreen key={shown.attempt.id} {...shown} now={received.now} progress={received.progress} />
      );
  } else {
    body = <NowScreen run={run} now={received.now} progress={received.progress} freeDiskBytes={received.freeDiskBytes} />;
  }

  return (
    <>
      <Header route={route} run={run} sample={received?.source.kind === "sample"} />
      {error !== null && (
        <p className="notice" role="alert">
          {error}
          {received !== null && "。下は、最後に読めたときの様子です"}
        </p>
      )}
      {history.problems.length > 0 && (
        <details className="notice">
          <summary>読めないイベントが {history.problems.length} 件あります。画面の内容が欠けているかもしれません</summary>
          <ul>
            {history.problems.slice(0, 20).map((problem, index) => (
              <li key={index}>{problem}</li>
            ))}
          </ul>
        </details>
      )}
      <main>{body}</main>
    </>
  );
}

function Header({ route, run, sample }: { route: Route; run: Run | null; sample: boolean }) {
  return (
    <header className="top">
      <b className="top-name">DELE</b>
      <nav aria-label="画面">
        <a href={NOW_HREF} aria-current={route.screen === "now" ? "page" : undefined}>
          いま
        </a>
        <a href={attemptsHref()} aria-current={route.screen === "now" ? undefined : "page"}>
          試み
        </a>
      </nav>
      {run !== null && (
        <span className="top-run">
          {runName(run)} <b data-state={run.state}>{RUN_STATE[run.state]}</b>
        </span>
      )}
      {sample && <span className="top-sample">見本の記録です。出来事も数字も作りもの</span>}
    </header>
  );
}
