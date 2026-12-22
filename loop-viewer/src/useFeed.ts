import { useEffect, useState } from "react";

import type { Feed } from "./feed.ts";
import { receive, type Received } from "./received.ts";

const INTERVAL_MS = 1000;

async function fetchFeed(after: number): Promise<Feed> {
  let response: Response;
  try {
    response = await fetch(`/api/events?after=${after}`);
  } catch {
    throw new Error("読み取り口につながりません。起動しているか確かめてください");
  }
  const body: unknown = await response.json().catch(() => null);
  if (!response.ok || body === null) {
    throw new Error((body as { error?: string } | null)?.error ?? `読み取り口が ${response.status} を返しました`);
  }
  return body as Feed;
}

export interface FeedState {
  readonly received: Received | null;
  /** 直近の読み取りが失敗した理由。成功していれば null。 */
  readonly error: string | null;
}

/** 記録の続きを 1 秒ごとに読む。失敗しても、最後に読めた内容は残す。 */
export function useFeed(): FeedState {
  const [state, setState] = useState<FeedState>({ received: null, error: null });
  useEffect(() => {
    let stopped = false;
    let timer: ReturnType<typeof setTimeout> | undefined;
    let current: Received | null = null;

    async function poll(): Promise<void> {
      let next: FeedState;
      try {
        current = receive(current, await fetchFeed(current?.lastSeq ?? 0)) ?? receive(null, await fetchFeed(0));
        next = { received: current, error: null };
      } catch (error) {
        next = { received: current, error: error instanceof Error ? error.message : String(error) };
      }
      if (stopped) return;
      setState(next);
      timer = setTimeout(() => void poll(), INTERVAL_MS);
    }

    void poll();
    return () => {
      stopped = true;
      clearTimeout(timer);
    };
  }, []);
  return state;
}
