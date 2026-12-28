import { randomUUID } from "node:crypto";
import path from "node:path";
import { parseArgs } from "node:util";

import { PRESENT, SAMPLE } from "../sample/scenario.ts";
import { runningClock, sampleSource } from "../sample/source.ts";
import { createViewer, listen } from "./app.ts";

const USAGE = `使い方: node server/main.ts [--port 4517] [--from-start] [--speed 1]

  --port <番号>   待ち受ける番号（既定は 4517）
  --from-start    見本を最初から流す（付けなければ、評価の途中から始める）
  --speed <倍率>  見本を流す速さ。0 なら止めたまま（既定は 1）
`;

function numberOption(name: string, value: string, max: number): number {
  const result = Number(value);
  if (value.trim() === "" || !(result >= 0 && result <= max)) throw new Error(`--${name} は 0 から ${max} までの数で指定してください: ${value}`);
  return result;
}

async function main(): Promise<void> {
  const { values } = parseArgs({
    options: {
      port: { type: "string", default: "4517" },
      "from-start": { type: "boolean", default: false },
      speed: { type: "string", default: "1" },
      help: { type: "boolean", short: "h", default: false },
    },
  });
  if (values.help) {
    process.stdout.write(USAGE);
    return;
  }
  const port = numberOption("port", values.port, 65535);
  const speed = numberOption("speed", values.speed, 1000);
  const start = values["from-start"] ? (SAMPLE.events[0]?.recorded_at ?? PRESENT) : PRESENT;
  const source = sampleSource(SAMPLE, runningClock(Date.parse(start), speed), `sample-${randomUUID()}`);
  const url = await listen(createViewer(source, path.join(import.meta.dirname, "..", "dist")), port).catch((error: NodeJS.ErrnoException) => {
    throw error.code === "EADDRINUSE" ? new Error(`${port} 番はすでに使われています。--port で別の番号を指定してください`) : error;
  });
  console.log(`見本の記録を見せています: ${url}\n止めるときは Ctrl+C を押してください。`);
}

main().catch((error: unknown) => {
  console.error(error instanceof Error ? error.message : error);
  process.exitCode = 2;
});
