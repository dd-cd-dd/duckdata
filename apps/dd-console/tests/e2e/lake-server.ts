// A static file server that answers as https://lake.mallard.fish/ does (infra/cf.tf, measured on
// the live lake): byte ranges, Access-Control-Allow-Origin: * with only Content-Range and
// Accept-Ranges exposed, an ETag the page therefore cannot read, no Last-Modified (Cloudflare Pages
// sends none), and 405 to OPTIONS. It looks every file up again on each request, so <dir> may be a
// symlink that is swapped meanwhile.
//
//   node tests/e2e/lake-server.ts <dir> <port>

import { createReadStream, statSync } from "node:fs";
import { createServer } from "node:http";
import { resolve, sep } from "node:path";

const [dirArg, portArg] = process.argv.slice(2);
if (dirArg === undefined || portArg === undefined) {
  throw new Error("usage: node tests/e2e/lake-server.ts <dir> <port>");
}
const dir = resolve(dirArg);
const cors = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Expose-Headers": "Content-Range, Accept-Ranges",
  "Cross-Origin-Resource-Policy": "cross-origin",
  "Timing-Allow-Origin": "*",
  "Cache-Control": "no-cache",
};

createServer((req, res) => {
  const method = req.method ?? "GET";
  const path = decodeURIComponent(new URL(req.url ?? "/", "http://localhost").pathname);
  const file = resolve(dir, `.${path}`);
  const stats = file.startsWith(dir + sep) ? statSync(file, { throwIfNoEntry: false }) : undefined;
  if (method === "OPTIONS" || !stats?.isFile()) {
    res.writeHead(method === "OPTIONS" ? 405 : 404, { ...cors, "Content-Length": "0" }).end();
    return;
  }
  const range = /^bytes=(\d*)-(\d*)$/.exec(req.headers.range ?? "");
  let start = 0;
  let end = stats.size - 1;
  if (range !== null) {
    const [, from = "", to = ""] = range;
    start = from === "" ? Math.max(0, stats.size - Number(to)) : Number(from);
    end = from === "" || to === "" ? stats.size - 1 : Math.min(Number(to), stats.size - 1);
    if (start >= stats.size || start > end) {
      res
        .writeHead(416, {
          ...cors,
          "Content-Range": `bytes */${String(stats.size)}`,
          "Content-Length": "0",
        })
        .end();
      return;
    }
  }
  res.writeHead(range === null ? 200 : 206, {
    ...cors,
    "Content-Type": "application/octet-stream",
    "Accept-Ranges": "bytes",
    ETag: `"${stats.size.toString(16)}-${Math.floor(stats.mtimeMs).toString(16)}"`,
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
