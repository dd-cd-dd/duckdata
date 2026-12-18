// A stand-in for Claude around the duckdata sidebar (infra/mcp-sidebar.ts), to run the whole loop
// end to end with no Claude: the official MCP client against the connector, and the official
// MCP Apps host bridge (AppBridge) against the sidebar, framed in headless Chromium as Claude frames
// it: the host page on one origin, the view on another, under Claude's measured sandbox policy
// widened by the resource's csp. The model calls open-duckdata, the sidebar is framed and given its
// tool-input and tool-result, and each of the sidebar's tools is called once: build_chart's code
// queries with run_sql and mounts a LayerChart LineChart, and execute's calls run_sql and then
// build_chart with a BarChart; the sidebar must draw both charts.
//
// Run from apps/mcp-sidebar (Node strips the types; `pnpm loop` is the same):
//   node tests/host.ts [--url https://mcp.mallard.fish/] [--html dist/sidebar.html]
// --html frames a local build (after `pnpm build`) instead of what the server serves. Exit code 1
// on any failure.

import { readFile } from "node:fs/promises";
import { parseArgs } from "node:util";
import {
  Client,
  isCallToolResult,
  parseJSONRPCMessage,
  StreamableHTTPClientTransport,
} from "@modelcontextprotocol/client";
import type { CallToolResult, Transport } from "@modelcontextprotocol/client";
import { AppBridge } from "@modelcontextprotocol/ext-apps/app-bridge";
import { chromium } from "@playwright/test";
import { z } from "zod";

declare global {
  interface Window {
    toView: (message: unknown) => void;
    fromView: (message: unknown) => Promise<void>;
  }
}

/** One call per tool the sidebar offers, each as a model would make it, in order. */
const CALLS: readonly (readonly [string, Record<string, unknown>])[] = [
  ["show_tables", {}],
  ["show_columns", { tables: ["data.bls.ces"] }],
  ["run_sql", { sql: "select 42 as answer, 'duck' as bird" }],
  ["ls_docs", {}],
  ["grep_docs", { pattern: "inflation" }],
  // A LayerChart line chart of a query, mounted on the page's Svelte and returned to be drawn.
  [
    "build_chart",
    {
      code: `import { mount } from "svelte";
import { LineChart } from "layerchart";
const { rows } = await tools.run_sql({
  sql: "select make_date(2000 + range::int, 1, 1) as year, range * range as y from range(10)",
});
const data = rows.map(([year, y]) => ({ year: new Date(String(year)), y: Number(y) }));
const target: HTMLElement = document.createElement("div");
target.style.height = "300px";
mount(LineChart, { target, props: { data, x: "year", y: "y" } });
console.log("points", data.length);
return target;`,
    },
  ],
  // Two tools from code, build_chart's a bar chart, the value returned checked below (EXECUTED).
  [
    "execute",
    {
      code: `const sql = "select range as x, range * 2 as y from range(5)";
const { rows, columns } = await tools.run_sql({ sql });
const total: number = rows.reduce((sum, [, y]) => sum + Number(y), 0);
console.log("columns", columns.map(({ name }) => name));
const chart = await tools.build_chart({ code: ${JSON.stringify(`const { mount } = await import("svelte");
const { BarChart } = await import("layerchart");
const { rows } = await tools.run_sql({ sql: "select range::varchar as x, (range + 1) * 2 as y from range(5)" });
const target = document.createElement("div");
target.style.height = "240px";
mount(BarChart, { target, props: { data: rows.map(([x, y]) => ({ x, y: Number(y) })), x: "x", y: "y" } });
console.log("bars", rows.length);
return target;`)} });
return { total, charted: chart.logs.map(({ text }) => text) };`,
    },
  ],
];

/** What the execute call must answer. */
const EXECUTED = z.object({
  result: z.object({ total: z.literal(20), charted: z.tuple([z.literal("bars 5")]) }),
  logs: z.tuple([z.object({ level: z.literal("log"), text: z.literal('columns ["x","y"]') })]),
  calls: z.tuple([
    z.object({ tool: z.literal("run_sql"), made: z.literal(1), failed: z.literal(0) }),
    z.object({ tool: z.literal("build_chart"), made: z.literal(1), failed: z.literal(0) }),
  ]),
});

/** Claude gives an app tool 45 s (app-tools.md). */
const APP_TOOL_MS = 45_000;
const HOST = "http://claude.localhost";
const VIEW = "http://conversation.localhost/sidebar";

const { values: flags } = parseArgs({
  options: {
    url: { type: "string", default: "https://mcp.mallard.fish/" },
    html: { type: "string" },
  },
});

const failures: string[] = [];
const check = (passed: boolean, what: string): void => {
  if (!passed) failures.push(what);
  console.log(`  ${passed ? "ok  " : "FAIL"} ${what}`);
};
const textOf = (content: CallToolResult["content"]): string =>
  content.map((block) => (block.type === "text" ? block.text : `[${block.type}]`)).join("\n");
const within = <T>(ms: number, what: string, promise: Promise<T>): Promise<T> =>
  Promise.race([
    promise,
    new Promise<never>((_, reject) =>
      setTimeout(() => {
        reject(new Error(`${what}: no answer in ${String(ms / 1000)} s`));
      }, ms),
    ),
  ]);

const Ui = z.object({ resourceUri: z.string() });
const Csp = z
  .object({
    connectDomains: z.array(z.string()).default([]),
    resourceDomains: z.array(z.string()).default([]),
  })
  .default({ connectDomains: [], resourceDomains: [] });
const Read = z.object({
  contents: z.tuple([
    z.object({
      text: z.string(),
      _meta: z.object({ ui: z.object({ csp: Csp }).default({ csp: Csp.parse(undefined) }) }),
    }),
  ]),
});

/** Claude's sandbox policy (measured 2026-12-11) with the resource's declared origins. */
function policy(connect: readonly string[], resource: readonly string[]): string {
  const [c, r] = [connect.join(" "), resource.join(" ")];
  return `default-src 'self'; script-src 'self' 'unsafe-inline' 'unsafe-eval' blob: data: ${r}; style-src 'self' 'unsafe-inline' ${r}; img-src 'self' data: blob: ${r}; connect-src 'self' blob: data: ${c}; font-src 'self' data: ${r}; media-src 'self' blob: data: ${r}; worker-src 'self' blob:; frame-src blob: data:; base-uri 'self'; object-src 'none'; form-action 'self'`;
}

/** The host page: the sidebar's iframe, and a relay of its messages each way. */
const HOST_PAGE = `<!doctype html><meta charset="utf-8"><title>host</title>
<body style="margin:0;background:#eee">
<iframe id="sidebar" sandbox="allow-scripts allow-same-origin allow-forms"
  style="width:420px;height:760px;border:0;background:#fff"></iframe>
<script>
  const frame = document.getElementById("sidebar");
  addEventListener("message", (event) => {
    if (event.source === frame.contentWindow) void window.fromView(event.data);
  });
  window.toView = (message) => frame.contentWindow.postMessage(message, "*");
</script>`;

const client = new Client(
  { name: "claude-harness", version: "0" },
  {
    capabilities: {
      extensions: { "io.modelcontextprotocol/ui": { mimeTypes: ["text/html;profile=mcp-app"] } },
    },
  },
);
await client.connect(new StreamableHTTPClientTransport(new URL(flags.url)));
const browser = await chromium.launch({ args: ["--disable-features=LocalNetworkAccessChecks"] });
try {
  const { tools } = await client.listTools();
  const open = tools.find((tool) => tool.name === "open-duckdata");
  if (open === undefined) throw new Error("the server lists no open-duckdata");
  const { resourceUri } = Ui.parse(open._meta?.["ui"]);
  check(
    tools.length === 1,
    `server lists open-duckdata alone (${tools.map(({ name }) => name).join(", ")})`,
  );
  const opened = await client.callTool({ name: "open-duckdata", arguments: {} });
  if (!isCallToolResult(opened) || opened.isError === true)
    throw new Error("open-duckdata's result is an error");

  const page = await browser.newPage({ viewport: { width: 440, height: 780 } });
  const errors: string[] = [];
  page.on("console", (line) => {
    const text = line.text();
    if (line.type() === "error" || text.includes("Content Security Policy")) errors.push(text);
  });
  page.on("pageerror", (error) => errors.push(`pageerror: ${error.message}`));
  const { contents } = Read.parse(await client.readResource({ uri: resourceUri }));
  const [
    {
      text: served,
      _meta: {
        ui: { csp },
      },
    },
  ] = contents;
  const html = flags.html === undefined ? served : await readFile(flags.html, "utf8");
  const transport: Transport = {
    start: () => Promise.resolve(),
    close: () => Promise.resolve(),
    send: async (message) => {
      await page.evaluate((m) => {
        window.toView(m);
      }, message);
    },
  };
  await page.exposeFunction("fromView", (message: unknown) => {
    transport.onmessage?.(parseJSONRPCMessage(message));
  });
  await page.route(`${HOST}/`, (route) =>
    route.fulfill({ contentType: "text/html", body: HOST_PAGE }),
  );
  await page.route(VIEW, (route) =>
    route.fulfill({
      contentType: "text/html",
      headers: { "Content-Security-Policy": policy(csp.connectDomains, csp.resourceDomains) },
      body: html,
    }),
  );
  await page.goto(`${HOST}/`);
  const bridge = new AppBridge(
    client,
    { name: "claude-harness", version: "0" },
    { serverTools: {}, serverResources: {} },
    {
      hostContext: {
        toolInfo: { id: 1, tool: open },
        theme: "light",
        displayMode: "fullscreen",
        availableDisplayModes: ["fullscreen"],
        containerDimensions: { width: 420, maxHeight: 760 },
      },
    },
  );
  const initialized = new Promise<void>((done) => {
    bridge.addEventListener("initialized", () => {
      done();
    });
  });
  await bridge.connect(transport);
  await page.evaluate((url) => {
    document.querySelector("iframe")?.setAttribute("src", url);
  }, VIEW);
  await within(20_000, "ui/initialize", initialized);
  await bridge.sendToolInput({ arguments: {} });
  await bridge.sendToolResult(opened);

  const listed = await within(5_000, "tools/list", bridge.listTools({}));
  const names = listed.tools.map(({ name }) => name).toSorted();
  const wanted = CALLS.map(([name]) => name).toSorted();
  check(names.join() === wanted.join(), `sidebar offers ${names.join(", ")}`);

  for (const [name, args] of CALLS) {
    const result = await within(
      APP_TOOL_MS,
      name,
      bridge.callTool({ name, arguments: args }),
    ).catch((error: unknown) => String(error));
    if (typeof result === "string") {
      check(false, result);
      continue;
    }
    const text = textOf(result.content);
    check(
      result.isError !== true && text.length > 0 && typeof result.structuredContent === "object",
      `${name} answers text and structuredContent: ${text.slice(0, 80).replaceAll("\n", " ")}`,
    );
    if (name === "execute") {
      const executed = EXECUTED.safeParse(result.structuredContent);
      check(executed.success, `execute's code called run_sql and build_chart and returned`);
    }
    // build_chart's View puts the element its code returned in the sidebar, where the LayerChart
    // chart mounted in it draws an SVG with marks; so does execute's, for its build_chart.
    if (name === "build_chart" || name === "execute") {
      const marks = page
        .frameLocator("#sidebar")
        .locator(".chart svg")
        .locator("path.lc-path[d], .lc-bars-bar, rect.lc-rect");
      const drawn = await marks
        .first()
        .waitFor({ timeout: 10_000 })
        .then(() => marks.count())
        .catch(() => 0);
      check(drawn > 0, `${name}'s chart is drawn in the sidebar (${String(drawn)} marks)`);
    }
  }
  for (const error of errors) check(false, `console: ${error.slice(0, 300)}`);
} catch (error) {
  check(false, String(error));
} finally {
  await browser.close();
  await client.close();
}
console.log(failures.length === 0 ? "\nPASS" : `\n${String(failures.length)} FAILURE(S)`);
process.exitCode = failures.length === 0 ? 0 : 1;
