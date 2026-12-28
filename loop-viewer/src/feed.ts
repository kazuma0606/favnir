/** 読み取り口と画面の間でやり取りする形。イベントは DELE の出したまま渡し、読むのは画面の側（src/record/）だけにする。 */

import type { Gate } from "./record/contents.ts";

export interface Feed {
  readonly source: {
    readonly kind: "sample" | "dele";
    /** 記録の置き場ごとに違う値。変わったら、画面は最初から読み直す。 */
    readonly id: string;
  };
  /** 読み取り口の時計。経過の時間はこれで測る。 */
  readonly now: string;
  readonly lastSeq: number;
  /** 求められた番号より後のイベント。 */
  readonly events: readonly unknown[];
  /** 評価の途中経過。分からなければ null。 */
  readonly progress: Progress | null;
  readonly freeDiskBytes: number | null;
}

export interface Progress {
  readonly stepId: string;
  readonly gates: readonly Gate[];
}

export interface FeedError {
  readonly error: string;
}
