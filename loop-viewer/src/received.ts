import type { Feed } from "./feed.ts";

/** これまでに受け取った記録。 */
export interface Received extends Omit<Feed, "now"> {
  readonly now: number;
}

/**
 * 届いた続きを、手元の記録につなぐ。
 * 記録の置き場が変わった、または番号が戻ったときは null（最初から読み直す）。
 */
export function receive(previous: Received | null, feed: Feed): Received | null {
  const now = Date.parse(feed.now);
  if (previous === null) return { ...feed, now };
  if (feed.source.id !== previous.source.id || feed.lastSeq < previous.lastSeq) return null;
  // 新しいイベントが無ければ同じ配列のままにして、履歴を組み立て直さない
  const events = feed.events.length === 0 ? previous.events : [...previous.events, ...feed.events];
  return { ...feed, now, events };
}
