/** 記録の中の名前を、画面の言葉にする。知らない名前は、隠さずそのまま見せる。 */

import type { Attempt, AttemptState, Run, RunState, Step, TaskState } from "./record/history.ts";

/** ループの段の順（ADR-005 §3）。 */
export const LOOP = ["worktree", "worker", "apply", "precheck", "evaluate", "commit", "cleanup", "report"] as const;

interface StepWords {
  /** 図の駅の名前。 */
  readonly name: string;
  /** 表の見出し。 */
  readonly short: string;
  /** 「いま」の見出し。 */
  readonly now: (nth: number) => string;
  /** 1 回の試みの記録で、できたとき。 */
  readonly done: string;
  readonly failed: string;
}

const STEPS: Readonly<Record<string, StepWords>> = {
  worktree: {
    name: "作業ツリーを作る",
    short: "作業ツリー",
    now: (nth) => `いま、${nth} 回目の作業ツリーを作っています`,
    done: "作業ツリーを作った",
    failed: "作業ツリーを作れなかった",
  },
  worker: {
    name: "Worker が書く",
    short: "Worker",
    now: (nth) => `いま、Worker が ${nth} 回目の候補を書いています`,
    done: "Worker がパッチを返した",
    failed: "Worker の段が失敗で終わった",
  },
  apply: {
    name: "パッチを当てる",
    short: "適用",
    now: (nth) => `いま、${nth} 回目の候補を当てています`,
    done: "パッチを当てた",
    failed: "パッチの適用が失敗で終わった",
  },
  precheck: {
    name: "事前検査",
    short: "事前検査",
    now: (nth) => `いま、${nth} 回目の候補を事前検査しています`,
    done: "事前検査を通過した",
    failed: "事前検査が却下した",
  },
  evaluate: {
    name: "評価",
    short: "評価",
    now: (nth) => `いま、${nth} 回目の候補を評価しています`,
    done: "評価に合格した",
    failed: "評価で不合格になった",
  },
  commit: {
    name: "コミット",
    short: "コミット",
    now: (nth) => `いま、合格した ${nth} 回目の候補をコミットしています`,
    done: "コミットした",
    failed: "コミットできなかった",
  },
  cleanup: {
    name: "後片づけ",
    short: "後片づけ",
    now: (nth) => `いま、${nth} 回目の後片づけをしています`,
    done: "作業ツリーを片づけた",
    failed: "作業ツリーを片づけられなかった",
  },
  report: {
    name: "報告",
    short: "報告",
    now: (nth) => `いま、${nth} 回目の報告を書いています`,
    done: "報告を書いた",
    failed: "報告を書けなかった",
  },
};

export function stepWords(kind: string): StepWords {
  return (
    STEPS[kind] ?? {
      name: kind,
      short: kind,
      now: (nth) => `いま、${nth} 回目の「${kind}」の段です`,
      done: `「${kind}」が終わった`,
      failed: `「${kind}」に失敗した`,
    }
  );
}

/** 「作業の段」が 1 つでもつまずいたら、残りの作業の段は通らず、後片づけの段だけを通る（ADR-005 §3）。 */
export function isWork(kind: string): boolean {
  return kind !== "cleanup" && kind !== "report";
}

export type Look = "done" | "now" | "failed" | "aborted";

/** 段の見た目。赤（failed）は、規定回数に数える不合格につながった段だけにする。 */
export function stepLook(step: Step, attempt: Attempt): Look {
  if (step.state === "open") return "now";
  if (step.state === "succeeded") return "done";
  // 道具の error は、候補が原因か環境が原因かが、試みを閉じるまで決まらない
  const counted = step.state === "failed" || (step.state === "error" && attempt.state === "failed");
  return isWork(step.kind) && counted ? "failed" : "aborted";
}

/** できなかった段の、短い結果。 */
export function stepTrouble(step: Step): string {
  if (step.state === "abandoned") return "途中で止まった";
  if (step.state === "error") return step.kind === "precheck" || step.kind === "evaluate" ? "判定できず" : "できなかった";
  return step.kind === "precheck" ? "却下" : step.kind === "evaluate" ? "不合格" : "失敗";
}

const GATES: Readonly<Record<string, string>> = {
  G1: "ビルド",
  G2: "Clippy",
  G3: "テスト",
  G4: "自己ビルド",
  G5: "自己検査",
  G6: "lint・整形・テスト",
  G7: "WASM",
  G8: "余計な変更",
};

export const GATE_IDS: readonly string[] = Object.keys(GATES);

export function gateName(id: string): string {
  return GATES[id] ?? "";
}

/** 事前検査の規則の短い名前。正は loop/src/dele/precheck/model.py の RULES。 */
const RULES: Readonly<Record<string, string>> = {
  P1: "評価器の変更",
  P2: "実験の方針や基準の変更",
  P3: "CI の変更",
  P4: "AI への指示や権限の変更",
  P5: "不変条件の変更",
  P6: "Rust の版の指定の変更",
  P7: "通常のファイルでないもの",
  T1: "テストの削除",
  T2: "テストの合否を変える属性",
  R1: "cargo の設定の変更",
  R2: "知らない依存の追加",
  R3: "リポジトリの外のコード",
  R4: "bootstrap のテストの追加",
  R5: "git の設定ファイルの変更",
  R6: "読めない Cargo.lock",
  R7: "検査を弱める Cargo の変更",
  R8: "検査ツールの設定の変更",
  N1: "並列度の変更",
  N2: "features の変更",
  N3: "依存の変更",
  N4: "ビルドスクリプトの変更",
  N5: "ターゲットの変更",
};

export function ruleName(rule: string): string {
  const name = RULES[rule];
  return name === undefined ? rule : `${name}（${rule}）`;
}

const REASONS: Readonly<Record<string, string>> = {
  patch_failed: "パッチを当てられなかった",
  precheck_rejected: "事前検査が却下した",
  gate_failed: "評価で不合格になった",
  candidate_error: "候補が原因で、判定できなかった",
  no_change: "候補が何も変えていなかった",
  timeout: "Worker が時間内に終わらなかった",
  environment: "環境の問題で中断した",
  interrupted: "プロセスが止まって中断した",
  manual: "人が止めた",
  limit: "上限に達して止めた",
  needs_human: "人の判断を待っている",
};

export function reasonWords(reason: string | null): string {
  return reason === null ? "" : (REASONS[reason] ?? reason);
}

/** できなかった段を、記録の 1 行にする。理由が決まっていれば、段の名前より正確な理由の方を使う。 */
export function troubleTitle(step: Step, attempt: Attempt): string {
  const words = stepWords(step.kind);
  if (step.state === "abandoned") return `「${words.name}」の途中で止まった`;
  const reason = isWork(step.kind) && attempt.state === "failed" ? REASONS[attempt.reason ?? ""] : undefined;
  if (reason !== undefined) return reason;
  return step.state === "error" ? `「${words.name}」は${stepTrouble(step) === "判定できず" ? "判定できなかった" : "できなかった"}` : words.failed;
}

export const RUN_STATE: Readonly<Record<RunState, string>> = { running: "実行中", stopped: "停止中", completed: "完了" };
export const TASK_STATE: Readonly<Record<TaskState, string>> = { pending: "まだ", in_progress: "進行中", passed: "合格", needs_human: "人の判断待ち" };
export const ATTEMPT_STATE: Readonly<Record<AttemptState, string>> = { running: "実行中", passed: "合格", failed: "不合格", aborted: "中断" };

export function attemptHeadline(attempt: Attempt): string {
  switch (attempt.state) {
    case "running":
      return "この試みは、いま動いています";
    case "passed":
      return "合格して、コミットした";
    default:
      return reasonWords(attempt.reason) || ATTEMPT_STATE[attempt.state];
  }
}

/** run の題。ロードマップのファイルの名前から取る。 */
export function runName(run: Run): string {
  return (run.roadmap.split("/").at(-1) ?? "").replace(/\.md$/, "") || run.id;
}

/** 記録の中の説明を、文の途中に入れられる形にする。 */
export function sentence(text: string): string {
  return text === "" || /[。！？.!?]$/.test(text) ? text : `${text}。`;
}

/** 経過の時間。記録の時計は戻ることがあるので、負の値は 0 として扱う。 */
export function duration(milliseconds: number): string {
  const total = Math.max(0, Math.round(milliseconds / 1000));
  if (total < 60) return `${total} 秒`;
  const minutes = Math.floor(total / 60);
  if (minutes < 60) return `${minutes} 分 ${String(total % 60).padStart(2, "0")} 秒`;
  return `${Math.floor(minutes / 60)} 時間 ${String(minutes % 60).padStart(2, "0")} 分`;
}

/** ゲートの秒数。短いものも比べられるように、1 分未満は小数で出す。 */
export function gateDuration(seconds: number): string {
  return seconds < 60 ? `${seconds.toFixed(1)} 秒` : duration(seconds * 1000);
}

const CLOCK = new Intl.DateTimeFormat("ja-JP", { hour: "2-digit", minute: "2-digit", second: "2-digit" });
const DAY = new Intl.DateTimeFormat("ja-JP", { month: "long", day: "numeric", hour: "2-digit", minute: "2-digit" });

export function clock(at: number): string {
  return CLOCK.format(at);
}

export function day(at: number): string {
  return DAY.format(at);
}
