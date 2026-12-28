import type { Feed } from "../src/feed.ts";

/** 記録の出どころ。いまは見本だけ。`dele` のコマンドが決まったら、それを呼ぶものを足す。 */
export interface Source {
  /** `after` 番より後のイベントと、いまの様子。 */
  read(after: number): Promise<Feed>;
  /** 成果物の中身。無ければ null。 */
  artifact(sha256: string): Promise<string | null>;
}
