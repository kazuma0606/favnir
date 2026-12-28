/** テストごとに読み取り口を立て、時計と記録をテストの側で動かせるようにする。 */

import { test as base, expect } from "@playwright/test";
import type { Server } from "node:http";
import path from "node:path";

import type { Recording } from "../sample/recorder.ts";
import { PRESENT, SAMPLE } from "../sample/scenario.ts";
import { sampleSource } from "../sample/source.ts";
import { createViewer, listen } from "../server/app.ts";
import type { Source } from "../server/source.ts";

const DIST = path.join(import.meta.dirname, "..", "dist");

export class Viewer {
  recording: Recording = SAMPLE;
  now = Date.parse(PRESENT);
  /** 評価の途中経過を出さない記録（評価器がまだ書かないとき）を真似る。 */
  hidesProgress = false;
  /** 成果物だけが読めない（読み取り口の中の誤り）ようにする。 */
  failsArtifacts = false;
  url = "";
  #server: Server | null = null;

  async start(): Promise<void> {
    const port = this.url === "" ? 0 : Number(new URL(this.url).port);
    const source: Source = {
      read: async (after) => {
        const feed = await sampleSource(this.recording, () => this.now, "e2e").read(after);
        return this.hidesProgress ? { ...feed, progress: null } : feed;
      },
      artifact: async (sha256) => {
        if (this.failsArtifacts) throw new Error("テストで起こした誤り");
        return sampleSource(this.recording, () => this.now, "e2e").artifact(sha256);
      },
    };
    this.#server = createViewer(source, DIST);
    this.url = await listen(this.#server, port);
  }

  async stop(): Promise<void> {
    const server = this.#server;
    this.#server = null;
    if (server === null) return;
    server.closeAllConnections();
    await new Promise((resolve) => server.close(resolve));
  }

  wait(seconds: number): void {
    this.now += seconds * 1000;
  }
}

export const test = base.extend<{ viewer: Viewer }>({
  viewer: async ({ page }, use) => {
    const errors: string[] = [];
    page.on("pageerror", (error) => errors.push(error.message));
    const viewer = new Viewer();
    await viewer.start();
    await use(viewer);
    await viewer.stop();
    expect(errors, "画面の中で起きた誤り").toEqual([]);
  },
});

export { expect };
