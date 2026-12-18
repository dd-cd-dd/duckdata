// A stand-in for Claude around the duckdata sidebar (infra/mcp-sidebar.ts), to run the whole loop
// end to end with no Claude: the official MCP client against the connector, and the official
// MCP Apps host bridge (AppBridge) against the sidebar, framed in headless Chromium as Claude frames
// it: the host page on one origin, the conversation's views on one other origin (no ui.domain),
// under Claude's measured sandbox policy widened by the resource's csp.
//
//   model opens it:   tools/list (open-duckdata alone) -> tools/call open-duckdata -> frame the
//                     sidebar -> tool-input, tool-result -> the sidebar's app tools, listed and
//                     called
//   user opened it:   frame the sidebar and send nothing -> the same app tools
//   and each answers its text and its structuredContent, and build_chart's View draws its chart
//   in the sidebar; execute runs code that calls two tools, its View drawing the inner chart, and
//   an endless execute the host cancels is stopped, the sidebar answering the next call.
//
// Run from apps/mcp-sidebar (Node strips the types; `pnpm loop` is the same):
//   node tests/host.ts [--url https://mcp.mallard.fish/] [--entry model|user|both]
//        [--html path/to/sidebar.html] [--call 'run_sql={"sql":"select 1"}' ...] [--out dir]
//        [--headed]
// --html dist/sidebar.html (after `pnpm build`) frames a local build instead of what the server
// serves, so no deploy is needed (the server's own tools/list is still the deployed one's);
// --call replaces the default calls (CALLS below) with these, in order. Exit code 1 on any failure.

import { mkdir, readFile, writeFile } from "node:fs/promises";
import { join, resolve } from "node:path";
import { parseArgs } from "node:util";
import {
  Client,
  isCallToolResult,
  parseJSONRPCMessage,
  StreamableHTTPClientTransport,
} from "@modelcontextprotocol/client";
import type { CallToolResult, Tool, Transport } from "@modelcontextprotocol/client";
import { AppBridge } from "@modelcontextprotocol/ext-apps/app-bridge";
import { chromium } from "@playwright/test";
import type { Page } from "@playwright/test";
import { z } from "zod";

declare global {
  interface Window {
    fromSlot: (slot: string, message: unknown) => Promise<void>;
    toSlot: (slot: string, message: unknown) => void;
    frameView: (slot: string) => void;
  }
}

/** The seven tools the sidebar must offer once it is open. */
const SIDEBAR_TOOLS = [
  "show_tables",
  "show_columns",
  "run_sql",
  "ls_docs",
  "grep_docs",
  "build_chart",
  "execute",
] as const;

/**
 * The app tool calls made by default, in order: one per tool, each a call a model would make.
 * Whoever changes a tool's schema updates its line here.
 */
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

/** What the default execute call must answer. */
const EXECUTED = z.object({
  result: z.object({ total: z.literal(20), charted: z.tuple([z.literal("bars 5")]) }),
  logs: z.tuple([z.object({ level: z.literal("log"), text: z.literal('columns ["x","y"]') })]),
  calls: z.tuple([
    z.object({ tool: z.literal("run_sql"), made: z.literal(1), failed: z.literal(0) }),
    z.object({ tool: z.literal("build_chart"), made: z.literal(1), failed: z.literal(0) }),
  ]),
});
/** How long the host lets an endless execute run before cancelling it. */
const CANCEL_MS = 3_000;

/** Claude gives an app tool 45 s (app-tools.md). */
const APP_TOOL_MS = 45_000;
const INIT_MS = 20_000;

const HOST = "http://claude.localhost";
/** Every view of the conversation on this one origin. */
const VIEWS = "http://conversation.localhost";

const { values: flags } = parseArgs({
  options: {
    url: { type: "string", default: "https://mcp.mallard.fish/" },
    entry: { type: "string", default: "both" },
    html: { type: "string" },
    call: { type: "string", multiple: true },
    out: { type: "string", default: "test-results/sidebar" },
    headed: { type: "boolean", default: false },
  },
});
const Entry = z.enum(["model", "user", "both"]);
const entry = Entry.parse(flags.entry);
const out = resolve(flags.out);
const calls: readonly (readonly [string, Record<string, unknown>])[] =
  flags.call === undefined
    ? CALLS
    : flags.call.map((spec) => {
        const at = spec.indexOf("=");
        const name = at < 0 ? spec : spec.slice(0, at);
        const args =
          at < 0 ? {} : z.record(z.string(), z.unknown()).parse(JSON.parse(spec.slice(at + 1)));
        return [name, args] as const;
      });

const failures: string[] = [];
const fail = (what: string): void => {
  failures.push(what);
  console.log(`  FAIL ${what}`);
};
const ok = (what: string): void => {
  console.log(`  ok   ${what}`);
};
const textOf = (content: CallToolResult["content"]): string =>
  content.map((block) => (block.type === "text" ? block.text : `[${block.type}]`)).join("\n");
const clip = (text: string, lines = 12): string => {
  const all = text.split("\n");
  const shown = all.slice(0, lines).map((line) => `       | ${line.slice(0, 160)}`);
  return [
    ...shown,
    ...(all.length > lines ? [`       | … ${String(all.length - lines)} more lines`] : []),
  ].join("\n");
};
const within = <T>(ms: number, what: string, promise: Promise<T>): Promise<T> =>
  Promise.race([
    promise,
    new Promise<never>((_, reject) =>
      setTimeout(() => {
        reject(new Error(`${what}: no answer in ${String(ms / 1000)} s`));
      }, ms),
    ),
  ]);

const Ui = z.object({
  resourceUri: z.string().optional(),
  csp: z
    .object({
      connectDomains: z.array(z.string()).default([]),
      resourceDomains: z.array(z.string()).default([]),
    })
    .optional(),
});
const Read = z.object({
  contents: z.tuple([z.object({ text: z.string(), _meta: z.object({ ui: Ui }).optional() })]),
});

/** Claude's sandbox policy (measured 2026-12-11, tests/e2e/claude.ts) with the declared origins. */
function policy(connect: readonly string[], resource: readonly string[]): string {
  const [c, r] = [connect.join(" "), resource.join(" ")];
  return `default-src 'self'; script-src 'self' 'unsafe-inline' 'unsafe-eval' blob: data: ${r}; style-src 'self' 'unsafe-inline' ${r}; img-src 'self' data: blob: ${r}; connect-src 'self' blob: data: ${c}; font-src 'self' data: ${r}; media-src 'self' blob: data: ${r}; worker-src 'self' blob:; frame-src blob: data:; base-uri 'self'; object-src 'none'; form-action 'self'`;
}

/** The host page: a relay per view slot, and an iframe per slot, framed when asked. */
const HOST_PAGE = `<!doctype html><meta charset="utf-8"><title>host</title>
<body style="margin:0;display:flex;gap:8px;background:#eee">
<script>
  const frames = new Map();
  window.frameView = (slot) => {
    const frame = document.createElement("iframe");
    frame.id = slot;
    frame.sandbox = "allow-scripts allow-same-origin allow-forms";
    frame.style = "width:420px;height:760px;border:0;background:#fff";
    document.body.append(frame);
    frames.set(slot, frame);
    frame.src = ${JSON.stringify(VIEWS)} + "/" + slot;
  };
  addEventListener("message", (event) => {
    for (const [slot, frame] of frames) if (event.source === frame.contentWindow) void window.fromSlot(slot, event.data);
  });
  window.toSlot = (slot, message) => frames.get(slot).contentWindow.postMessage(message, "*");
</script>`;

interface Mounted {
  readonly bridge: AppBridge;
  readonly initialized: Promise<void>;
}

/** One conversation: a fresh browser page with the host page in it, ready to frame views. */
async function conversation(
  client: Client,
  headed: boolean,
): Promise<{
  readonly page: Page;
  readonly mount: (
    slot: string,
    uri: string,
    html: string | undefined,
    tool: Tool | undefined,
  ) => Promise<Mounted>;
  readonly errors: string[];
  readonly close: () => Promise<void>;
}> {
  const browser = await chromium.launch({
    headless: !headed,
    args: ["--disable-features=LocalNetworkAccessChecks"],
  });
  const page = await browser.newPage({ viewport: { width: 1100, height: 780 } });
  const errors: string[] = [];
  page.on("console", (line) => {
    const text = line.text();
    if (line.type() === "error" || text.includes("Content Security Policy")) errors.push(text);
  });
  page.on("pageerror", (error) => errors.push(`pageerror: ${error.message}`));
  const transports = new Map<string, Transport>();
  await page.exposeFunction("fromSlot", (slot: string, message: unknown) => {
    transports.get(slot)?.onmessage?.(parseJSONRPCMessage(message));
  });
  await page.route(`${HOST}/**`, (route) =>
    route.fulfill({ contentType: "text/html", body: HOST_PAGE }),
  );
  await page.goto(`${HOST}/`);

  const mount = async (
    slot: string,
    uri: string,
    local: string | undefined,
    tool: Tool | undefined,
  ): Promise<Mounted> => {
    const read = Read.parse(await client.readResource({ uri }));
    const [{ text: served, _meta }] = read.contents;
    const html = local === undefined ? served : await readFile(local, "utf8");
    const csp = _meta?.ui.csp ?? { connectDomains: [], resourceDomains: [] };
    await page.route(`${VIEWS}/${slot}`, (route) =>
      route.fulfill({
        contentType: "text/html",
        headers: { "Content-Security-Policy": policy(csp.connectDomains, csp.resourceDomains) },
        body: html,
      }),
    );
    const transport: Transport = {
      start: () => Promise.resolve(),
      close: () => Promise.resolve(),
      send: async (message) => {
        await page.evaluate(
          ([s, m]) => {
            window.toSlot(s, m);
          },
          [slot, message] as const,
        );
      },
    };
    transports.set(slot, transport);
    const bridge = new AppBridge(
      client,
      { name: "claude-harness", version: "0" },
      {
        serverTools: {},
        serverResources: {},
        updateModelContext: { text: {} },
        message: { text: {} },
        openLinks: {},
        downloadFile: {},
      },
      {
        hostContext: {
          ...(tool && { toolInfo: { id: 1, tool } }),
          theme: "light",
          displayMode: "fullscreen",
          availableDisplayModes: ["fullscreen"],
          containerDimensions: { width: 420, maxHeight: 760 },
        },
      },
    );
    bridge.onupdatemodelcontext = (params) => {
      console.log(`  [${slot}] ui/update-model-context:\n${clip(textOf(params.content ?? []), 4)}`);
      return Promise.resolve({});
    };
    bridge.onmessage = (params) => {
      console.log(`  [${slot}] ui/message: ${JSON.stringify(params).slice(0, 300)}`);
      return Promise.resolve({});
    };
    bridge.onopenlink = (params) => {
      console.log(`  [${slot}] ui/open-link: ${params.url}`);
      return Promise.resolve({});
    };
    bridge.onrequestdisplaymode = (params) => {
      console.log(`  [${slot}] ui/request-display-mode: ${params.mode}`);
      return Promise.resolve({ mode: params.mode });
    };
    bridge.addEventListener("loggingmessage", (params) => {
      console.log(`  [${slot}] log ${params.level}: ${JSON.stringify(params.data).slice(0, 300)}`);
    });
    const initialized = new Promise<void>((done) => {
      bridge.addEventListener("initialized", () => {
        done();
      });
    });
    await bridge.connect(transport);
    await page.evaluate((s) => {
      window.frameView(s);
    }, slot);
    return { bridge, initialized };
  };
  return { page, mount, errors, close: () => browser.close() };
}

async function run(client: Client, opener: "model" | "user"): Promise<void> {
  console.log(
    `\n== entry: ${opener === "model" ? "the model calls open-duckdata" : "the user opened the sidebar (no tool-input, no tool-result)"}`,
  );
  const { tools } = await client.listTools();
  const open = tools.find((tool) => tool.name === "open-duckdata");
  const sidebarUri = Ui.safeParse(open?._meta?.["ui"]).data?.resourceUri;
  if (open === undefined || sidebarUri === undefined) {
    fail(
      `server lists no open-duckdata with _meta.ui.resourceUri (lists: ${tools.map((t) => t.name).join(", ")})`,
    );
    return;
  }
  // Every other tool is the sidebar's: a server tool besides (the old draw_chart) is a stale deploy.
  const others = tools.filter((tool) => tool !== open).map((tool) => tool.name);
  if (others.length > 0)
    fail(`server lists ${others.join(", ")} besides open-duckdata, which it should not`);
  else ok(`server lists open-duckdata alone -> ${sidebarUri}`);

  const { page, mount, errors, close } = await conversation(client, flags.headed);
  try {
    const started = Date.now();
    const opened =
      opener === "model" ? await client.callTool({ name: open.name, arguments: {} }) : undefined;
    if (opened !== undefined) {
      if (!isCallToolResult(opened) || opened.isError === true)
        fail("open-duckdata's result is an error");
      else ok(`open-duckdata answered: ${textOf(opened.content).slice(0, 100)}…`);
    }
    const sidebar = await mount(
      "sidebar",
      sidebarUri,
      flags.html,
      opener === "model" ? open : undefined,
    );
    try {
      await within(INIT_MS, "ui/initialize", sidebar.initialized);
      ok(
        `sidebar initialized in ${String(Date.now() - started)} ms (app: ${JSON.stringify(sidebar.bridge.getAppCapabilities())})`,
      );
    } catch (error) {
      fail(`sidebar never initialized: ${String(error)}`);
      return;
    }
    if (opened !== undefined && isCallToolResult(opened)) {
      await sidebar.bridge.sendToolInput({ arguments: {} });
      await sidebar.bridge.sendToolResult(opened);
    }
    const modes = sidebar.bridge.getAppCapabilities()?.availableDisplayModes ?? [];
    if (modes.join() !== "fullscreen")
      fail(`sidebar App declares display modes [${modes.join()}], want [fullscreen]`);

    // The host lists the view's tools as soon as it is up, as Claude does for the next message.
    const listed = await within(5_000, "tools/list", sidebar.bridge.listTools({})).catch(
      (error: unknown) => {
        fail(
          `sidebar answers no tools/list (set app.onlisttools before app.connect()): ${String(error)}`,
        );
        return undefined;
      },
    );
    if (listed === undefined) return;
    const names = listed.tools.map((tool) => tool.name);
    const missing = SIDEBAR_TOOLS.filter((name) => !names.includes(name));
    if (missing.length > 0)
      fail(`sidebar's app tools miss ${missing.join(", ")} (has: ${names.join(", ")})`);
    else ok(`sidebar offers ${names.join(", ")}`);
    for (const tool of listed.tools) {
      const first = (tool.description ?? "").split("\n")[0] ?? "";
      if (first.length === 0 || first.length > 200)
        fail(
          `${tool.name}: description's first line is ${String(first.length)} chars (Claude shows <=200)`,
        );
      if (tool.outputSchema?.["type"] !== "object") fail(`${tool.name}: no object outputSchema`);
    }

    for (const [name, args] of calls) {
      const t0 = Date.now();
      try {
        const result = await within(
          APP_TOOL_MS,
          name,
          sidebar.bridge.callTool({ name, arguments: args }),
        );
        const text = textOf(result.content);
        const ms = String(Date.now() - t0);
        // The same answer as JSON beside the text, as the tool's outputSchema describes it.
        const json = JSON.stringify(result.structuredContent ?? null);
        if (result.isError === true || text.length === 0)
          fail(
            `${name} ${JSON.stringify(args)} -> ${result.isError === true ? "isError" : "empty"} in ${ms} ms`,
          );
        else if (!json.startsWith("{"))
          fail(`${name} ${JSON.stringify(args)} -> no structuredContent object`);
        else
          ok(
            `${name} ${JSON.stringify(args)} -> ${String(text.length)} chars, ${String(json.length)} of JSON, in ${ms} ms`,
          );
        console.log(clip(text));
        if (text.length > 100_000)
          fail(`${name}: ${String(text.length)} chars, over Claude's 100,000`);
        // build_chart's View puts the element its code returned in the sidebar, where the
        // LayerChart chart mounted in it draws an SVG with marks; so does execute's, for the
        // build_chart the default call's code makes.
        const charts = name === "build_chart" || (name === "execute" && calls === CALLS);
        if (charts && result.isError !== true) {
          const chart = page.frameLocator("#sidebar").locator(".chart svg");
          const marks = chart.locator("path.lc-path[d], .lc-bars-bar, rect.lc-rect");
          await marks.first().waitFor({ timeout: 10_000 });
          ok(
            `${name}'s View drew its chart (${String(await chart.count())} svg, ${String(await marks.count())} marks)`,
          );
        }
        if (name === "execute" && calls === CALLS) {
          const checked = EXECUTED.safeParse(result.structuredContent);
          if (checked.success) ok("execute's code called run_sql and build_chart and returned");
          else fail(`execute answered ${json.slice(0, 300)}: ${checked.error.message}`);
        }
      } catch (error) {
        fail(`${name}: ${String(error)}`);
      }
      await page.screenshot({ path: join(out, `${opener}-${name}.png`) });
    }

    // An endless loop: the host cancels it, its worker is terminated, and the sidebar still answers.
    if (calls === CALLS) {
      const t0 = Date.now();
      const endless = await sidebar.bridge
        .callTool(
          { name: "execute", arguments: { code: "while (true) {}" } },
          { signal: AbortSignal.timeout(CANCEL_MS) },
        )
        .then(
          () => "answered",
          (error: unknown) => String(error),
        );
      if (endless === "answered") fail("an endless execute answered");
      else ok(`an endless execute was cancelled after ${String(Date.now() - t0)} ms: ${endless}`);
      const stopped = page.frameLocator("#sidebar").locator(".failed");
      await stopped
        .first()
        .waitFor({ timeout: 5_000 })
        .then(
          async () => {
            ok(
              `the sidebar shows it stopped: ${(await stopped.first().innerText()).slice(0, 120)}`,
            );
          },
          () => {
            fail("the sidebar never showed the endless execute stopped");
          },
        );
      const t1 = Date.now();
      const next = await within(
        10_000,
        "execute after a cancel",
        sidebar.bridge.callTool({ name: "execute", arguments: { code: "return 6 * 7;" } }),
      ).catch((error: unknown) => String(error));
      if (typeof next !== "string" && next.isError !== true && textOf(next.content).endsWith("42"))
        ok(`the next execute answered in ${String(Date.now() - t1)} ms: ${textOf(next.content)}`);
      else fail(`the next execute answered ${JSON.stringify(next).slice(0, 300)}`);
      await page.screenshot({ path: join(out, `${opener}-execute-stopped.png`) });
    }

    for (const error of errors) fail(`console: ${error.slice(0, 300)}`);
  } finally {
    await close();
  }
}

await mkdir(out, { recursive: true });
const client = new Client(
  { name: "claude-harness", version: "0" },
  {
    capabilities: {
      extensions: { "io.modelcontextprotocol/ui": { mimeTypes: ["text/html;profile=mcp-app"] } },
    },
  },
);
await client.connect(new StreamableHTTPClientTransport(new URL(flags.url)));
console.log(`connector ${flags.url}: ${JSON.stringify(client.getServerVersion())}`);
for (const opener of entry === "both" ? (["model", "user"] as const) : [entry])
  await run(client, opener);
await client.close();
await writeFile(join(out, "failures.txt"), failures.join("\n"));
console.log(
  failures.length === 0
    ? `\nPASS (screenshots in ${out})`
    : `\n${String(failures.length)} FAILURE(S) (screenshots in ${out})`,
);
process.exitCode = failures.length === 0 ? 0 : 1;
