/** 手元のブラウザだけに見せる、読むだけの窓口。書き込みの口は持たない。 */

import { readFile } from "node:fs/promises";
import { createServer, type IncomingMessage, type Server, type ServerResponse } from "node:http";
import path from "node:path";

import type { Source } from "./source.ts";

const TYPES: Readonly<Record<string, string>> = {
  ".html": "text/html; charset=utf-8",
  ".js": "text/javascript; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".svg": "image/svg+xml",
};

const HEADERS = {
  "X-Content-Type-Options": "nosniff",
  "Referrer-Policy": "no-referrer",
  // 記録には Worker とのやり取りの全文が入るので、ページから外へは何も読みに行かせない
  "Content-Security-Policy": "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'",
} as const;

function send(response: ServerResponse, status: number, type: string, body: string | Buffer, cache = "no-store"): void {
  response.writeHead(status, { ...HEADERS, "Content-Type": type, "Cache-Control": cache });
  response.end(body);
}

function sendJson(response: ServerResponse, status: number, body: unknown): void {
  send(response, status, "application/json; charset=utf-8", JSON.stringify(body));
}

/** ほかのサイトが、名前をこの PC に向けて記録を読む手口（DNS リバインディング）を断る。 */
function isLocalHost(request: IncomingMessage): boolean {
  const host = request.headers.host ?? "";
  return /^(127\.0\.0\.1|localhost)(:\d+)?$/.test(host);
}

async function sendFile(response: ServerResponse, root: string, pathname: string): Promise<void> {
  const file = path.resolve(root, `.${pathname === "/" ? "/index.html" : pathname}`);
  const type = TYPES[path.extname(file)];
  // 「..」は new URL が先に消しているので、置き場の外へ出る道は無い。ここは二重の守り
  if (!file.startsWith(root + path.sep) || type === undefined) {
    sendJson(response, 404, { error: "ありません" });
    return;
  }
  try {
    send(response, 200, type, await readFile(file));
  } catch {
    const hint = pathname === "/" ? "画面がまだビルドされていません。npm run build を実行してください" : "ありません";
    sendJson(response, 404, { error: hint });
  }
}

async function handle(request: IncomingMessage, response: ServerResponse, source: Source, root: string): Promise<void> {
  if (!isLocalHost(request)) {
    sendJson(response, 403, { error: "この PC からだけ見られます" });
    return;
  }
  if (request.method !== "GET") {
    sendJson(response, 405, { error: "読むだけの窓口です" });
    return;
  }
  const url = new URL(request.url ?? "/", "http://127.0.0.1");
  if (url.pathname === "/api/events") {
    const after = Number(url.searchParams.get("after") ?? "0");
    if (!Number.isSafeInteger(after) || after < 0) {
      sendJson(response, 400, { error: "after は 0 以上の整数で指定してください" });
      return;
    }
    sendJson(response, 200, await source.read(after));
    return;
  }
  const artifact = /^\/api\/artifacts\/([0-9a-f]{64})$/.exec(url.pathname);
  if (artifact?.[1] !== undefined) {
    const content = await source.artifact(artifact[1]);
    if (content === null) sendJson(response, 404, { error: "この成果物は記録の置き場にありません" });
    // 名前が中身のハッシュなので、変わることが無い
    else send(response, 200, "text/plain; charset=utf-8", content, "private, max-age=31536000, immutable");
    return;
  }
  await sendFile(response, root, url.pathname);
}

export function createViewer(source: Source, dist: string): Server {
  const root = path.resolve(dist);
  return createServer((request, response) => {
    handle(request, response, source, root).catch((error: unknown) => {
      console.error(error);
      if (response.headersSent) response.destroy();
      else sendJson(response, 500, { error: "記録を読めませんでした。詳しくは読み取り口の画面を見てください" });
    });
  });
}

/** この PC の中だけで待ち受け、開いた URL を返す。 */
export function listen(server: Server, port: number): Promise<string> {
  return new Promise((resolve, reject) => {
    server.once("error", reject);
    server.listen(port, "127.0.0.1", () => {
      const address = server.address();
      if (address === null || typeof address === "string") reject(new Error("待ち受けの番号が分かりません"));
      else resolve(`http://127.0.0.1:${address.port}/`);
    });
  });
}
