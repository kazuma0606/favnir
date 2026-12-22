import { useSyncExternalStore } from "react";

export type Route =
  | { readonly screen: "now" }
  | { readonly screen: "attempts"; readonly runId: string | null }
  | { readonly screen: "attempt"; readonly attemptId: string };

export function parseRoute(hash: string): Route {
  const url = new URL(hash.replace(/^#/, "") || "/", "http://viewer");
  if (url.pathname === "/attempts") return { screen: "attempts", runId: url.searchParams.get("run") };
  const attempt = /^\/attempts\/([a-z0-9-]+)$/.exec(url.pathname);
  if (attempt?.[1] !== undefined) return { screen: "attempt", attemptId: attempt[1] };
  return { screen: "now" };
}

export const NOW_HREF = "#/";

export function attemptsHref(runId: string | null = null): string {
  return runId === null ? "#/attempts" : `#/attempts?run=${encodeURIComponent(runId)}`;
}

export function attemptHref(attemptId: string): string {
  return `#/attempts/${encodeURIComponent(attemptId)}`;
}

function subscribe(notify: () => void): () => void {
  window.addEventListener("hashchange", notify);
  return () => window.removeEventListener("hashchange", notify);
}

export function useHash(): string {
  return useSyncExternalStore(subscribe, () => window.location.hash);
}
