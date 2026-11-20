// A static file server that enforces If-Match the way nginx, Caddy, S3 and R2 do: a request whose
// If-Match does not list the file's current strong ETag gets 412. Vite's dev server ignores
// If-Match, so it cannot catch duckdb-wasm#2306 (the runtime URI-encodes the header value); this
// server can. Serves <dir> with byte ranges and CORS, and lists every request at /__requests.
//
//   node tests/e2e/strict-server.ts <dir> <port>

import { createReadStream, statSync } from "node:fs";
import { createServer } from "node:http";
import { resolve, sep } from "node:path";

const [dirArg, portArg] = process.argv.slice(2);
if (dirArg === undefined || portArg === undefined) {
  throw new Error("usage: node tests/e2e/strict-server.ts <dir> <port>");
}
const dir = resolve(dirArg);

/** One served request; ifMatch lists the If-Match header as received (empty when absent). */
interface Served {
  method: string;
  path: string;
  ifMatch: string[];
  status: number;
}
const served: Served[] = [];

const cors = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Methods": "GET, HEAD, OPTIONS",
  "Access-Control-Allow-Headers": "Range, If-Match, If-None-Match",
  "Access-Control-Expose-Headers":
    "ETag, Last-Modified, Content-Range, Content-Length, Accept-Ranges",
  "Cache-Control": "no-store",
};

createServer((req, res) => {
  const method = req.method ?? "GET";
  const path = decodeURIComponent(new URL(req.url ?? "/", "http://localhost").pathname);
  const ifMatch = req.headers["if-match"] === undefined ? [] : [req.headers["if-match"]];
  const reply = (status: number, headers: Record<string, string>): void => {
    served.push({ method, path, ifMatch, status });
    res.writeHead(status, { ...cors, ...headers });
  };
  if (path === "/__requests") {
    res.writeHead(200, { ...cors, "Content-Type": "application/json" });
    res.end(JSON.stringify(served));
    return;
  }
  if (method === "OPTIONS") {
    reply(204, { "Content-Length": "0" });
    res.end();
    return;
  }
  const file = resolve(dir, `.${path}`);
  const stats = file.startsWith(dir + sep) ? statSync(file, { throwIfNoEntry: false }) : undefined;
  if (!stats?.isFile()) {
    reply(404, { "Content-Length": "0" });
    res.end();
    return;
  }
  const etag = `"${stats.size.toString(16)}-${Math.floor(stats.mtimeMs).toString(16)}"`;
  const header = req.headers["if-match"];
  if (
    header !== undefined &&
    header.trim() !== "*" &&
    !header.split(",").some((tag) => tag.trim() === etag)
  ) {
    reply(412, { "Content-Length": "0" });
    res.end();
    return;
  }
  const common = {
    "Content-Type": "application/octet-stream",
    "Accept-Ranges": "bytes",
    ETag: etag,
    "Last-Modified": stats.mtime.toUTCString(),
  };
  const range = /^bytes=(\d*)-(\d*)$/.exec(req.headers.range ?? "");
  let start = 0;
  let end = stats.size - 1;
  if (range !== null) {
    const [, from = "", to = ""] = range;
    start = from === "" ? Math.max(0, stats.size - Number(to)) : Number(from);
    end = from === "" || to === "" ? stats.size - 1 : Math.min(Number(to), stats.size - 1);
    if (start >= stats.size || start > end) {
      reply(416, { "Content-Range": `bytes */${String(stats.size)}`, "Content-Length": "0" });
      res.end();
      return;
    }
  }
  reply(range === null ? 200 : 206, {
    ...common,
    "Content-Length": String(end - start + 1),
    ...(range === null
      ? {}
      : { "Content-Range": `bytes ${String(start)}-${String(end)}/${String(stats.size)}` }),
  });
  if (method === "HEAD") {
    res.end();
    return;
  }
  createReadStream(file, { start, end }).pipe(res);
}).listen(Number(portArg), "127.0.0.1");
