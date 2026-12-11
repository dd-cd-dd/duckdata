// The kernel-duckdb check: node packages/duckdb_pyodide/check.mjs [site dir, default notebook-site].
// Serves a built notebook site (scripts/publish-notebooks.sh --build-only) on a local port, opens
// its REPL in headless Chromium with check.py as the cell, and runs the same check.py under native
// DuckDB. Passes when the kernel's own duckdb (the site's 2.0.1 wheel, platform wasm_eh_pyodide)
// returned the rows native DuckDB did, and neither duckdb-wasm nor extensions.duckdb.org was
// fetched. Prints the cell's timings and the bytes each origin sent. The kernel needs the
// internet: Pyodide and polars come from jsDelivr, the lake from https://lake.mallard.fish.
// Playwright is the console's (just _console-deps installs it).
import { execFileSync } from "node:child_process";
import { readFileSync, statSync } from "node:fs";
import { createServer } from "node:http";
import { createRequire } from "node:module";
import { basename, dirname, extname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const repo = resolve(here, "../..");
const site = resolve(process.argv[2] ?? join(repo, "notebook-site"));
const { chromium } = createRequire(join(repo, "packages/dd_console/package.json"))(
  "@playwright/test",
);
const parse = (text) => JSON.parse(/^CHECK (\{.*\})$/m.exec(text)?.[1] ?? "null");

const lock = JSON.parse(readFileSync(join(site, "static/pyodide-lock/pyodide-lock.json"), "utf8"));
const locked = lock.packages.duckdb;
console.log(`lock: duckdb ${locked.version} ${locked.file_name} depends ${locked.depends}`);

// check.py reads no .env; exported, UV_ENV_FILE fails `uv run` where there is none.
const { UV_ENV_FILE: _, ...env } = process.env;
const native = parse(
  execFileSync("uv", ["run", "python", join(here, "check.py")], {
    cwd: repo,
    encoding: "utf8",
    env,
  }),
);
console.log("native:", JSON.stringify(native));

const types = {
  ".html": "text/html",
  ".js": "text/javascript",
  ".mjs": "text/javascript",
  ".json": "application/json",
  ".css": "text/css",
  ".wasm": "application/wasm",
  ".svg": "image/svg+xml",
};
const server = createServer((request, response) => {
  let path = join(site, decodeURIComponent(new URL(request.url, "http://site").pathname));
  try {
    if (statSync(path).isDirectory()) path = join(path, "index.html");
    const body = readFileSync(path);
    response.writeHead(200, {
      "content-type": types[extname(path)] ?? "application/octet-stream",
    });
    response.end(body);
  } catch {
    response.writeHead(404);
    response.end();
  }
});
await new Promise((listening) => server.listen(0, "127.0.0.1", listening));
const origin = `http://127.0.0.1:${server.address().port}`;

// The kernel loads a cell's imports before it runs the cell, so the wheel's download is not in
// IMPORT; it is in the time to the result, and its bytes are reported.
const cell = [
  "import time as _time",
  "_t = _time.perf_counter()",
  "import duckdb",
  'print("IMPORT", f"{_time.perf_counter() - _t:.3f}")',
  readFileSync(join(here, "check.py"), "utf8"),
].join("\n");

const browser = await chromium.launch();
const context = await browser.newContext();
// Every response that came off the network, once: a service worker's own fetches are counted and
// the copies it hands the page are not. A request whose worker has gone by the time it is asked
// about (JupyterLite closes one while it starts) cannot be sized, and is counted as unmeasured.
const transfers = [];
let unmeasured = 0;
context.on("requestfinished", async (request) => {
  try {
    const response = await request.response();
    if (response === null || response.fromServiceWorker()) return;
    transfers.push({ url: request.url(), bytes: (await request.sizes()).responseBodySize });
  } catch {
    unmeasured += 1;
  }
});
const page = await context.newPage();
const opened = Date.now();
await page.goto(`${origin}/repl/index.html?kernel=python&code=${encodeURIComponent(cell)}`);
const settled = await page
  .waitForFunction(() => /^CHECK \{|Traceback|Error: /m.test(document.body.innerText), null, {
    timeout: 300_000,
  })
  .then(
    () => true,
    () => false,
  );
const elapsed = (Date.now() - opened) / 1000;
const text = await page.evaluate(() => document.body.innerText);
await browser.close();
server.close();

const kernel = parse(text);
const importSeconds = Number(/^IMPORT ([\d.]+)$/m.exec(text)?.[1]);
if (!settled || kernel === null) {
  console.error(`no CHECK line from the kernel after ${elapsed} s; the page said:\n${text}`);
  process.exit(1);
}
console.log("kernel:", JSON.stringify(kernel));

const megabytes = (bytes) => `${(bytes / 1e6).toFixed(2)} MB`;
const sent = (test) => {
  const matching = transfers.filter(({ url }) => test(url));
  return { requests: matching.length, bytes: matching.reduce((sum, { bytes }) => sum + bytes, 0) };
};
const wheel = sent((url) => url.startsWith(origin) && url.endsWith(basename(locked.file_name)));
const lake = sent((url) => url.startsWith("https://lake.mallard.fish/"));
const cdn = sent((url) => url.startsWith("https://cdn.jsdelivr.net/"));
const everything = sent(() => true);
const foreign = transfers.filter(({ url }) => /duckdb-wasm|extensions\.duckdb\.org/.test(url));

console.log(`import duckdb  ${importSeconds} s (after the wheel: ${megabytes(wheel.bytes)}, from the site)`);
console.log(`attach         ${kernel.attach_s} s`);
console.log(`first query    ${kernel.first_query_s} s`);
console.log(`same again     ${kernel.repeat_query_s} s`);
console.log(`lake           ${megabytes(lake.bytes)} in ${lake.requests} requests`);
console.log(`jsDelivr       ${megabytes(cdn.bytes)} in ${cdn.requests} requests (Pyodide, polars, tzdata)`);
console.log(`whole page     ${megabytes(everything.bytes)} in ${everything.requests} requests (${unmeasured} more unmeasured), ${elapsed} s to the result`);
if (process.env.CHECK_REQUESTS) for (const { url, bytes } of transfers) console.log(bytes, url);

const failures = [
  [JSON.stringify(kernel.rows) === JSON.stringify(native.rows), "rows differ from native DuckDB"],
  [kernel.rows.length === 5, "not 5 rows"],
  [kernel.same_again, "the repeated query returned something else"],
  [kernel.duckdb === native.duckdb, `kernel duckdb ${kernel.duckdb}, native ${native.duckdb}`],
  [kernel.platform === "wasm_eh_pyodide", `platform ${kernel.platform}`],
  [wheel.requests === 1, `${wheel.requests} fetches of the site's duckdb wheel`],
  [foreign.length === 0, `fetched ${foreign.map(({ url }) => url)}`],
  [!kernel.ddb_notebook_host, "ddb_notebook_host was imported"],
  [!kernel.pyarrow, "pyarrow was loaded"],
]
  .filter(([passed]) => !passed)
  .map(([, message]) => message);
for (const failure of failures) console.error(`FAILED: ${failure}`);
console.log(failures.length === 0 ? "PASSED" : "FAILED");
process.exit(failures.length === 0 ? 0 : 1);
