import { mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { request, type Server } from "node:http";
import { tmpdir } from "node:os";
import path from "node:path";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { PRESENT, SAMPLE } from "../sample/scenario.ts";
import { sampleSource } from "../sample/source.ts";
import type { Feed } from "../src/feed.ts";
import { createViewer, listen } from "./app.ts";

let dir: string;
let server: Server;
let url: string;

beforeAll(async () => {
  dir = mkdtempSync(path.join(tmpdir(), "loop-viewer-"));
  writeFileSync(path.join(dir, "secret.svg"), "<svg/>");
  const dist = path.join(dir, "dist");
  server = createViewer(sampleSource(SAMPLE, () => Date.parse(PRESENT), "test"), dist);
  url = await listen(server, 0);
});

afterAll(() => {
  server.close();
  rmSync(dir, { recursive: true });
});

/** fetch は Host やパスの「..」を書き換えるので、そのまま送る。 */
function raw(options: { path: string; host?: string; method?: string }): Promise<number> {
  return new Promise((resolve, reject) => {
    const { port } = new URL(url);
    const sent = request({ host: "127.0.0.1", port, path: options.path, method: options.method ?? "GET", headers: { Host: options.host ?? `127.0.0.1:${port}` } }, (response) => {
      response.resume();
      resolve(response.statusCode ?? 0);
    });
    sent.on("error", reject);
    sent.end();
  });
}

describe("読み取り口", () => {
  it("求めた番号より後のイベントだけを返す", async () => {
    const all = (await (await fetch(`${url}api/events`)).json()) as Feed;
    const rest = (await (await fetch(`${url}api/events?after=${all.lastSeq - 2}`)).json()) as Feed;
    expect(rest.events).toEqual(all.events.slice(-2));
    expect((await fetch(`${url}api/events?after=-1`)).status).toBe(400);
  });

  it("成果物を、実行されない文章として返す", async () => {
    const [sha256, content] = [...SAMPLE.artifacts][0]!;
    const response = await fetch(`${url}api/artifacts/${sha256}`);
    expect(await response.text()).toBe(content);
    expect(response.headers.get("content-type")).toBe("text/plain; charset=utf-8");
    expect(response.headers.get("x-content-type-options")).toBe("nosniff");
    expect((await fetch(`${url}api/artifacts/${"0".repeat(64)}`)).status).toBe(404);
  });

  it("ほかのサイトの名前で来た要求と、書き込みの要求を断る", async () => {
    expect(await raw({ path: "/api/events", host: "evil.example" })).toBe(403);
    expect(await raw({ path: "/api/events", method: "POST" })).toBe(405);
  });

  it("画面の置き場の外のファイルは返さない", async () => {
    expect(await raw({ path: "/../secret.svg" })).toBe(404);
    expect(await raw({ path: "/..%5csecret.svg" })).toBe(404);
    expect(await raw({ path: "/%2e%2e/secret.svg" })).toBe(404);
  });
});
