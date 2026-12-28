/**
 * 見本の筋書き。題材は favnir のロードマップ v110.1〜v110.3 から取ったが、出来事と数字は作りもの。
 *
 * 1. v110.1.0: パッチが壊れていた → ビルドで不合格 → 合格
 * 2. v110.2.0: テストを消して事前検査で却下 → プロセスが止まって中断 → 評価の途中（PRESENT）→ 合格
 * 3. v110.3.0: 1 回で合格したあと、run を止める
 */

import { createHash } from "node:crypto";

import { ARTIFACT, type Gate } from "../src/record/contents.ts";
import { PATCHES } from "./patches.ts";
import { Recorder, type Ids, type Recording, type StepContents } from "./recorder.ts";

/** 見本を開いたときの「いま」。v110.2.0 の 3 回目が、評価の G3 を実行しているところ。 */
export const PRESENT = "2026-12-22T01:25:35.000Z";

const BASE = "9f319ac677a9ea53a168f9972d7a78571986d230";

const TASKS = [
  ["favnir v110.1.0", "参照 0 件の依存の削除"],
  ["favnir v110.2.0", "テストに埋め込まれたファイルの重複の解消"],
  ["favnir v110.3.0", "crates/favnir-wasm の Cargo.lock の更新"],
  ["favnir v110.4.0", "ビルド並列度の見直し"],
  ["favnir v110.5.0", "同じクレートの複数バージョンの整理"],
] as const;

const PASSING: readonly Gate[] = [
  { id: "G1", state: "pass", seconds: 11, reason: null },
  { id: "G2", state: "pass", seconds: 13.9, reason: null },
  { id: "G3", state: "pass", seconds: 59.9, reason: null },
  { id: "G4", state: "known_failure", seconds: 0, reason: "既知の失敗として登録されているので、実行しません" },
  { id: "G5", state: "pass", seconds: 27.2, reason: null },
  { id: "G6", state: "pass", seconds: 1.5, reason: null },
  { id: "G7", state: "pass", seconds: 24.8, reason: null },
  { id: "G8", state: "pass", seconds: 0, reason: null },
];

const BUILD_BROKEN: readonly Gate[] = [
  { id: "G1", state: "fail", seconds: 8.4, reason: "cargo build --locked が終了コード 101 で終わりました" },
  { id: "G2", state: "fail", seconds: 7.9, reason: "cargo clippy --locked が終了コード 101 で終わりました" },
  { id: "G3", state: "fail", seconds: 9.2, reason: "テストをビルドできませんでした" },
  { id: "G4", state: "known_failure", seconds: 0, reason: "既知の失敗として登録されているので、実行しません" },
  { id: "G5", state: "skipped", seconds: 0, reason: "G1 が合格していないので実行しません" },
  { id: "G6", state: "skipped", seconds: 0, reason: "G1 が合格していないので実行しません" },
  { id: "G7", state: "pass", seconds: 24.6, reason: null },
  { id: "G8", state: "pass", seconds: 0, reason: null },
];

function instruction(title: string, body: string, files: readonly string[]): string {
  return [`# タスク: ${title}`, "", body, "", "## 守ること", "", "- 返すのは unified diff だけにする", "- テストを消さない。テストの名前も変えない", "", "## 渡したファイル", "", ...files.map((file) => `- ${file}`), ""].join("\n");
}

function worker(prompt: string, patch: string, words: string, tokens: readonly [number, number]): StepContents {
  return {
    given: { [ARTIFACT.instruction]: prompt },
    summary: { worker: "ollama", model: "qwen3-coder:30b", input_tokens: tokens[0], output_tokens: tokens[1] },
    files: { [ARTIFACT.response]: `${words}\n\n\`\`\`diff\n${patch}\`\`\`\n`, [ARTIFACT.patch]: patch },
  };
}

interface Report {
  readonly rule: string;
  readonly decision: "reject" | "note";
  readonly path: string;
  readonly detail: string;
}

function precheck(base: string, findings: readonly Report[]): { status: string; contents: StepContents } {
  const rejects = findings.filter((item) => item.decision === "reject");
  const notes = findings.filter((item) => item.decision === "note").map(({ rule, path, detail }) => ({ rule, path, detail }));
  const verdict = rejects.length > 0 ? "reject" : "pass";
  const report = { schema: "dele.precheck/2", dele_version: "0.6.0", verdict, base, findings };
  return {
    status: rejects.length > 0 ? "failed" : "succeeded",
    contents: {
      summary: { verdict, notes, notes_total: notes.length, ...(rejects.length > 0 && { reject_rules: [...new Set(rejects.map((item) => item.rule))] }) },
      files: { [ARTIFACT.precheck]: `${JSON.stringify(report, null, 2)}\n` },
    },
  };
}

function build(): Recording {
  const r = new Recorder("2026-12-22T00:52:30.000Z");
  // 合格した候補をコミットするたびに、次の試みの基準が進む
  let base = BASE;
  const run: Ids = { run_id: r.newId("run") };
  r.emit("run.started", run, { base_commit: BASE, roadmap: "versions/roadmap/roadmap-v110.1-v111.0.md", dele_version: "0.6.0" });
  const tasks = TASKS.map(([key, title]) => {
    const ids = { ...run, task_id: r.newId("task") };
    r.emit("task.added", ids, { key, title });
    return ids;
  });
  const [removal, dedupe, lockfile] = tasks as [Ids, Ids, Ids];

  function start(task: Ids, number: number): Ids {
    const ids = { ...task, attempt_id: r.newId("att") };
    r.emit("attempt.started", ids, { number });
    return ids;
  }

  function finish(attempt: Ids, outcome: string, reason: string | null, detail: string): void {
    r.step(attempt, "cleanup", 3, "succeeded");
    r.step(attempt, "report", 1, "succeeded");
    r.emit("attempt.finished", attempt, { outcome, reason, detail });
  }

  function check(attempt: Ids, seconds: number, findings: readonly Report[] = []): void {
    const { status, contents } = precheck(base, findings);
    r.step(attempt, "precheck", seconds, status, contents);
  }

  function commit(attempt: Ids): void {
    r.step(attempt, "commit", 2, "succeeded");
    base = createHash("sha1").update(`${base} ${attempt.attempt_id}`).digest("hex");
  }

  function evaluate(attempt: Ids, gates: readonly Gate[]): void {
    const seconds = gates.reduce((sum, gate) => sum + (gate.seconds ?? 0), 0);
    const passed = gates.every((gate) => gate.state !== "fail");
    const startedAt = r.now;
    const result = {
      schema: "dele.eval/1",
      verdict: passed ? "pass" : "fail",
      complete: passed,
      unverified_gates: ["G4"],
      gates: gates.map((gate) => ({ id: gate.id, status: gate.state, seconds: gate.seconds, reason: gate.reason, details: {}, steps: [] })),
    };
    const stepId = r.step(attempt, "evaluate", seconds, passed ? "succeeded" : "failed", {
      summary: { verdict: result.verdict },
      files: { [ARTIFACT.evaluation]: `${JSON.stringify(result, null, 2)}\n` },
    });
    r.evaluations.push({ stepId, startedAt, gates });
  }

  function askWorker(attempt: Ids, seconds: number, prompt: string, patch: string, words: string, tokens: readonly [number, number]): void {
    r.step(attempt, "worker", seconds, "succeeded", worker(prompt, patch, words, tokens));
  }

  // --- v110.1.0
  const removalPrompt = instruction(
    "参照 0 件の依存の削除",
    "fav/Cargo.toml の依存のうち、ソースのどこからも使っていないものを消してください。\n候補は tonic、prost、petgraph です。使っている所が見つかったら、その依存は残してください。",
    ["fav/Cargo.toml", "fav/src/lib.rs"],
  );
  r.wait(1);
  r.emit("task.started", removal, {});

  let attempt = start(removal, 1);
  r.step(attempt, "worktree", 5, "succeeded");
  askWorker(attempt, 107, removalPrompt, PATCHES.broken, "使っていない依存を消しました。", [6120, 402]);
  r.step(attempt, "apply", 1, "failed", { summary: { detail: "corrupt patch at line 13" } });
  finish(attempt, "failed", "patch_failed", "パッチの書式が壊れていて、当てられませんでした（corrupt patch at line 13）");

  attempt = start(removal, 2);
  r.step(attempt, "worktree", 4, "succeeded");
  askWorker(attempt, 131, `${removalPrompt}\n## 前の試みで起きたこと\n\nパッチの行数が見出しと合わず、当てられませんでした。\n`, PATCHES.overreach, "使っていない依存を 4 つ消しました。", [6204, 455]);
  r.step(attempt, "apply", 1, "succeeded");
  check(attempt, 5);
  evaluate(attempt, BUILD_BROKEN);
  finish(attempt, "failed", "gate_failed", "使っている依存（sha2）まで消したので、ビルドできませんでした");

  attempt = start(removal, 3);
  r.step(attempt, "worktree", 4, "succeeded");
  askWorker(attempt, 112, `${removalPrompt}\n## 前の試みで起きたこと\n\nsha2 は使っているので、消すとビルドできません。\n`, PATCHES.removal, "tonic、prost、petgraph だけを消しました。", [6260, 398]);
  r.step(attempt, "apply", 1, "succeeded");
  check(attempt, 5);
  evaluate(attempt, PASSING);
  commit(attempt);
  finish(attempt, "passed", null, "Cargo.lock のパッケージが 645 から 639 に減りました");
  r.emit("task.passed", removal, {});

  // --- v110.2.0
  const dedupePrompt = instruction(
    "テストに埋め込まれたファイルの重複の解消",
    "同じファイルを include_str! で何度も埋め込んでいる所を、ファイルごとに 1 つの static にまとめてください。\n各テストはそれを参照します。テストの名前と、確かめる中身は変えないでください。",
    ["fav/src/driver.rs（33501〜33560 行）", "fav/src/lib.rs"],
  );
  r.at("2026-12-22T01:02:10.000Z");
  r.emit("task.started", dedupe, {});

  r.wait(1);
  attempt = start(dedupe, 1);
  r.step(attempt, "worktree", 4, "succeeded");
  askWorker(attempt, 185, dedupePrompt, PATCHES.lostTest, "埋め込みを fav/src/embedded.rs にまとめました。", [21480, 1312]);
  r.step(attempt, "apply", 1, "succeeded");
  check(attempt, 6, [{ rule: "T1", decision: "reject", path: "fav/src/driver.rs", detail: "テスト changelog_mentions_release が 1 件から 0 件に減りました" }]);
  finish(attempt, "failed", "precheck_rejected", "テスト changelog_mentions_release が 1 件から 0 件に減りました");

  const dedupeRetry = `${dedupePrompt}\n## 前の試みで起きたこと\n\nテスト changelog_mentions_release を消したので却下されました。\n`;
  r.wait(8);
  attempt = start(dedupe, 2);
  r.step(attempt, "worktree", 4, "succeeded");
  const interrupted = { ...attempt, step_id: r.newId("step") };
  r.emit("step.started", interrupted, { step: "worker", intent: {} }, { [ARTIFACT.instruction]: dedupeRetry });
  r.at("2026-12-22T01:20:58.000Z");
  r.emit("step.abandoned", interrupted, { detail: "プロセスが止まったので、Worker の返答を受け取れませんでした" });
  finish(attempt, "aborted", "interrupted", "Worker を待っている間にプロセスが止まりました");

  r.at("2026-12-22T01:21:32.000Z");
  attempt = start(dedupe, 3);
  r.step(attempt, "worktree", 4, "succeeded");
  askWorker(attempt, 160, dedupeRetry, PATCHES.dedupe, "埋め込みを 1 か所にまとめ、テストはすべて残しました。", [21590, 1420]);
  r.step(attempt, "apply", 1, "succeeded");
  check(attempt, 6, [{ rule: "N5", decision: "note", path: "fav/Cargo.toml", detail: "lib.path が変わりました" }]);
  evaluate(attempt, PASSING);
  commit(attempt);
  finish(attempt, "passed", null, "テスト用バイナリが 319 MB から 171 MB に減りました");
  r.emit("task.passed", dedupe, {});

  // --- v110.3.0
  r.wait(2);
  r.emit("task.started", lockfile, {});
  attempt = start(lockfile, 1);
  r.step(attempt, "worktree", 4, "succeeded");
  askWorker(attempt, 48, instruction("crates/favnir-wasm の Cargo.lock の更新", "crates/favnir-wasm/Cargo.lock を、いまの依存に合わせて更新してください。", ["crates/favnir-wasm/Cargo.toml", "crates/favnir-wasm/Cargo.lock"]), PATCHES.lockfile, "Cargo.lock を更新しました。", [9870, 611]);
  r.step(attempt, "apply", 1, "succeeded");
  check(attempt, 5);
  evaluate(attempt, PASSING);
  commit(attempt);
  finish(attempt, "passed", null, "WASM のビルドの後も Cargo.lock が変わらなくなりました");
  r.emit("task.passed", lockfile, {});
  r.wait(3);
  r.emit("run.stopped", run, { reason: "manual", detail: "見本の記録はここまでです" });
  return r;
}

export const SAMPLE: Recording = build();
