import { ARTIFACT } from "../src/record/contents.ts";
import { Recorder, type Ids, type Recording } from "../sample/recorder.ts";
import { SAMPLE } from "../sample/scenario.ts";
import { expect, test } from "./viewer.ts";

const DEDUPE = "favnir v110.2.0 テストに埋め込まれたファイルの重複の解消 の試みの表";

/** run を始めて、1 つ目のタスクの 1 回目の試みまで進めた記録。 */
function begun(title = "題"): { r: Recorder; run: Ids; task: Ids; attempt: Ids } {
  const r = new Recorder("2026-12-22T00:00:00.000Z");
  const run = { run_id: r.newId("run") };
  const task = { ...run, task_id: r.newId("task") };
  const attempt = { ...task, attempt_id: r.newId("att") };
  r.emit("run.started", run, { base_commit: "0".repeat(40), roadmap: "docs/first.md", dele_version: "0.6.0" });
  r.emit("task.added", task, { key: "favnir v1", title });
  r.emit("task.started", task, {});
  r.emit("attempt.started", attempt, { number: 1 });
  return { r, run, task, attempt };
}

test("「いま」は、開いたままで次の段へ進む", async ({ page, viewer }) => {
  await page.goto(viewer.url);
  const heading = page.getByRole("heading", { level: 1 });
  const current = page.locator('[aria-current="step"]');
  await expect(heading).toHaveText("いま、3 回目の候補を評価しています");
  await expect(current).toHaveText("評価いまここ。8 つのうち 3 つ目");
  await expect(page.getByText("テスト（G3）を実行中。評価に入ってから 1 分 12 秒たちました。")).toBeVisible();

  viewer.wait(67);
  await expect(heading).toHaveText("いま、合格した 3 回目の候補をコミットしています");
  await expect(current).toContainText("コミット");
  await expect(page.getByRole("list", { name: "ゲート" }).getByText("G3 テスト").locator("..")).toHaveText("G3 テスト通過 59.9 秒");

  viewer.wait(10);
  await expect(heading).toHaveText("いま、1 回目の作業ツリーを作っています");
  await expect(page.getByText("favnir v110.3.0 crates/favnir-wasm の Cargo.lock の更新")).toBeVisible();
});

test("「試み」から却下された試みを開き、理由の行まで読める", async ({ page, viewer }) => {
  await page.goto(viewer.url);
  await page.getByRole("link", { name: "試み", exact: true }).click();
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("6 回試して、合格は 1 件");

  const table = page.getByRole("region", { name: DEDUPE });
  await expect(table.getByRole("row").nth(1)).toContainText("G3 テスト");
  await expect(table.getByRole("row").nth(2)).toContainText("中断");
  await expect(table.getByRole("row").nth(3)).toContainText("却下");
  await table.getByRole("link", { name: "1 回目" }).click();

  await expect(page.getByRole("heading", { level: 1 })).toHaveText("事前検査が却下した");
  await expect(page.getByRole("list", { name: "却下" })).toContainText("テスト changelog_mentions_release が 1 件から 0 件に減りました");
  await expect(page.locator("[data-blamed]")).toHaveText(["-    fn changelog_mentions_release() {"]);
  await expect(page.getByLabel("指示", { exact: true })).toContainText("テストを消さない");

  await page.goBack();
  await expect(table).toBeVisible();
});

test("評価で落ちた試みは、落ちたゲートと理由を見せる", async ({ page, viewer }) => {
  await page.goto(`${viewer.url}#/attempts`);
  const table = page.getByRole("region", { name: "favnir v110.1.0 参照 0 件の依存の削除 の試みの表" });
  await expect(table.getByRole("row", { name: "2 回目" })).toContainText("G1 ビルド ほか 2");
  await table.getByRole("link", { name: "2 回目" }).click();
  await expect(page.getByRole("row", { name: "G1 ビルド" })).toHaveText("G1 ビルド不合格 8.4 秒cargo build --locked が終了コード 101 で終わりました");
  await page.getByRole("button", { name: "指示をすべて表示" }).click();
  await expect(page.getByLabel("指示", { exact: true })).toContainText("前の試みで起きたこと");
});

test("人の判断を待って止まったら、どのタスクかを先頭で知らせる", async ({ page, viewer }) => {
  const { r, run, task, attempt } = begun();
  r.emit("attempt.finished", attempt, { outcome: "failed", reason: "no_change", detail: "何も変えていませんでした" });
  r.emit("task.escalated", task, { detail: "同じ所で落ち続けています" });
  r.emit("run.stopped", run, { reason: "needs_human", detail: "" });
  viewer.recording = r;
  await page.goto(viewer.url);
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("人の判断を待って、止まっています");
  await expect(page.getByRole("listitem").filter({ hasText: "favnir v1 題" })).toContainText("不合格 1 回。同じ所で落ち続けています。");

  r.emit("task.reopened", task, { detail: "題を直した" });
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("人の判断は済みました。再開を待っています");
});

test("判定できなかった段を、却下や不合格と言わない", async ({ page, viewer }) => {
  const { r, attempt } = begun();
  r.step(attempt, "precheck", 5, "error");
  viewer.recording = r;
  viewer.now = r.now;
  await page.goto(viewer.url);
  await expect(page.getByRole("listitem").filter({ hasText: "事前検査" })).toHaveText("事前検査判定できず 5 秒");
  await expect(page.getByRole("list", { name: "ゲート" }).getByText("評価していない")).toHaveCount(8);

  await page.getByRole("link", { name: "試み", exact: true }).click();
  const cell = page.getByText("判定できず");
  await expect(cell).toHaveAttribute("data-look", "aborted");
  r.emit("attempt.finished", attempt, { outcome: "failed", reason: "candidate_error", detail: "" });
  await expect(cell).toHaveAttribute("data-look", "failed");

  await page.getByRole("link", { name: "1 回目" }).click();
  await expect(page.getByRole("listitem").filter({ hasText: "候補が原因で、判定できなかった" })).toBeVisible();
});

test("評価は終わったのに結果の中身が記録に無ければ、無いと言う", async ({ page, viewer }) => {
  const { r, attempt } = begun();
  r.step(attempt, "precheck", 5, "succeeded");
  r.step(attempt, "evaluate", 90, "failed", { summary: { verdict: "fail" } });
  viewer.recording = r;
  viewer.now = r.now;
  await page.goto(viewer.url);
  await expect(page.getByRole("list", { name: "ゲート" }).getByText("記録に無い")).toHaveCount(8);
});

test("記録が長く途絶えたら、止まっているかもしれないと言う", async ({ page, viewer }) => {
  await page.goto(viewer.url);
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("いま、3 回目の候補を評価しています");
  // 評価の結果が記録されないまま、時計だけが進む
  viewer.recording = { ...SAMPLE, events: SAMPLE.events.filter((event) => Date.parse(event.recorded_at) <= viewer.now) };
  viewer.wait(6 * 3600);
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("止まっているかもしれません");
  await expect(page.getByText("「評価」の段の途中で、12月22日 10:24 から 6 時間 01 分、記録が増えていません。")).toBeVisible();
});

test("事前検査の印は、記録の要約から漏れたものも含めて全部見せる", async ({ page, viewer }) => {
  const { r, attempt } = begun();
  const notes = Array.from({ length: 35 }, (_, index) => ({ rule: "N3", path: "fav/Cargo.toml", detail: `印その ${index + 1}` }));
  const base = "b".repeat(40);
  r.step(attempt, "precheck", 5, "succeeded", {
    summary: { verdict: "pass", notes: notes.slice(0, 20), notes_total: 35 },
    files: { [ARTIFACT.precheck]: JSON.stringify({ base, findings: notes.map((note) => ({ ...note, decision: "note" })) }) },
  });
  viewer.recording = r;
  viewer.failsArtifacts = true;
  await page.goto(`${viewer.url}#/attempts/${attempt.attempt_id}`);
  const list = page.getByRole("list", { name: "印（マージの前に人が見る）" });
  await expect(list.getByRole("listitem")).toHaveCount(20);
  await expect(page.getByText("印はほかに 15 件あります")).toBeVisible();
  await expect(page.getByText("run を始めたときの基準のコミットは 0000000")).toBeVisible();

  // 成果物が読めるようになったら、開いたままで全部が出る
  viewer.failsArtifacts = false;
  await expect(list.getByRole("listitem")).toHaveCount(35);
  await expect(page.getByText("印はほかに")).toHaveCount(0);
  await expect(page.getByText("基準のコミットは bbbbbbb")).toBeVisible();
});

test("途中で止まった試みでも、Worker に何を頼んだかは読める", async ({ page, viewer }) => {
  await page.goto(`${viewer.url}#/attempts/att-sample-005`);
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("プロセスが止まって中断した");
  await expect(page.getByLabel("指示", { exact: true })).toContainText("テストを消さない");
  await expect(page.getByText("パッチは記録に残っていません。")).toBeVisible();
});

test("評価の途中経過が分からないときは、分からないと言う", async ({ page, viewer }) => {
  viewer.hidesProgress = true;
  await page.goto(viewer.url);
  await expect(page.getByText("どのゲートにいるかは、評価が終わるまで分かりません。")).toBeVisible();
  await expect(page.locator('[aria-current="step"]')).toHaveText("評価いまここ 1 分 12 秒");
  await expect(page.getByRole("list", { name: "ゲート" }).getByText("結果待ち")).toHaveCount(8);
});

test("読み取り口が止まったら知らせ、最後の様子を残し、戻ったら続ける", async ({ page, viewer }) => {
  await page.goto(viewer.url);
  await expect(page.getByRole("heading", { level: 1 })).toContainText("評価しています");
  await viewer.stop();
  await expect(page.getByRole("alert")).toContainText("読み取り口につながりません");
  await expect(page.getByRole("heading", { level: 1 })).toContainText("評価しています");

  viewer.wait(67);
  await viewer.start();
  await expect(page.getByRole("heading", { level: 1 })).toContainText("コミットしています");
  await expect(page.getByRole("alert")).toHaveCount(0);
});

test("読めないイベントがあれば知らせ、読めた所は見せる", async ({ page, viewer }) => {
  const events = SAMPLE.events.map((event) => (event.seq === 3 ? { ...event, kind: "task.renamed" } : event));
  viewer.recording = { ...SAMPLE, events: events as Recording["events"] };
  await page.goto(viewer.url);
  await page.getByText(/読めないイベントが \d+ 件あります/).click();
  await expect(page.getByText("3 番のイベント（task.renamed） は、この画面の知らない種類です")).toBeVisible();
  await expect(page.getByRole("heading", { level: 1 })).not.toBeEmpty();
});

test("Worker の返したものに HTML や向きを変える文字が入っていても、そのままの文字として見せる", async ({ page, viewer }) => {
  const evil = '<img src=x onerror="document.title=\'乗っ取り\'"><script>document.title="乗っ取り"</script>\u202e';
  const shown = evil.replace("\u202e", "\\u{202E}");
  const { r, attempt } = begun(evil);
  r.step(attempt, "worker", 5, "succeeded", { summary: { model: evil }, given: { [ARTIFACT.instruction]: evil }, files: { [ARTIFACT.patch]: evil } });
  viewer.recording = r;
  await page.goto(`${viewer.url}#/attempts/${attempt.attempt_id}`);
  await expect(page.getByLabel("指示", { exact: true })).toHaveText(shown);
  await expect(page.getByLabel("パッチ", { exact: true })).toHaveText(shown);
  await expect(page.getByText(`favnir v1 ${shown}`)).toBeVisible();
  await expect(page.locator("main img, main script")).toHaveCount(0);
  await expect(page).toHaveTitle("1 回の試み - DELE");
});

test("前の run を選んで、その試みを見られる", async ({ page, viewer }) => {
  const { r, run, attempt } = begun("前の題");
  r.emit("attempt.finished", attempt, { outcome: "aborted", reason: "manual", detail: "" });
  r.emit("run.stopped", run, { reason: "manual", detail: "" });
  r.wait(60);
  r.emit("run.started", { run_id: r.newId("run") }, { base_commit: "0".repeat(40), roadmap: "docs/second.md", dele_version: "0.6.0" });
  viewer.recording = r;
  await page.goto(`${viewer.url}#/attempts`);
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("まだ何も試していません");
  await page.getByLabel("見る run").selectOption(run.run_id);
  await expect(page.getByRole("heading", { level: 2 })).toHaveText("favnir v1 前の題");
  await expect(page.getByRole("banner")).toContainText("first 停止中");
});

test("この PC の外へは、何も読みに行かない", async ({ page, viewer }) => {
  const outside: string[] = [];
  page.on("request", (request) => {
    if (!request.url().startsWith(viewer.url)) outside.push(request.url());
  });
  await page.goto(`${viewer.url}#/attempts/att-sample-004`);
  await expect(page.locator("[data-blamed]")).toBeVisible();
  expect(outside).toEqual([]);

  // 画面の中に外を指すものが紛れ込んでも、ブラウザが止める
  const blocked = await page.evaluate(
    () =>
      new Promise<string>((resolve) => {
        document.addEventListener("securitypolicyviolation", (event) => resolve(event.effectiveDirective), { once: true });
        new Image().src = "https://example.invalid/x.png";
      }),
  );
  expect(blocked).toBe("img-src");
});

for (const [name, hash] of [
  ["いま", "#/"],
  ["試み", "#/attempts"],
  ["1 回の試み", "#/attempts/att-sample-002"],
] as const) {
  test(`幅の狭い窓でも、「${name}」が横にはみ出さない`, async ({ page, viewer }) => {
    await page.setViewportSize({ width: 390, height: 800 });
    await page.goto(viewer.url + hash);
    await expect(page.getByRole("heading", { level: 2 }).last()).toBeVisible();
    await expect(page.getByText("読んでいます…")).toHaveCount(0);
    expect(await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)).toBeLessThanOrEqual(0);
  });
}
