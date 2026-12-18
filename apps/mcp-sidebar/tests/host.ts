// A stand-in for Claude around the duckdata sidebar (infra/mcp-sidebar.ts), to run the whole loop
// end to end with no Claude: the official MCP client against the connector, and the official
// MCP Apps host bridge (AppBridge) against each view, framed in headless Chromium as Claude frames
// it: the host page on one origin, every view of the conversation on one other origin (no
// ui.domain), under Claude's measured sandbox policy widened by the resource's csp.
//
//   model opens it:   tools/list -> tools/call open-duckdata -> frame the sidebar -> tool-input,
//                     tool-result -> the sidebar's app tools, listed and called
//   user opened it:   frame the sidebar and send nothing -> the same app tools
//   then the server's second view's tool (the chart, draw_chart): call it, frame it beside the
//   sidebar on the same origin, and see that it initializes and draws.
//
// Run from apps/mcp-sidebar (Node strips the types; `pnpm loop` is the same):
//   node tests/host.ts [--url https://mcp.mallard.fish/sidebar] [--entry model|user|both]
//        [--html path/to/sidebar.html] [--chart-html path/to/chart.html]
//        [--call 'run_sql={"sql":"select 1"}' ...] [--out dir] [--headed]
// --html dist/sidebar.html (after `pnpm build`) and --chart-html frame a local build instead of
// what the server serves, so no deploy is needed; --call replaces the default calls (CALLS below) with these, in order. Exit code 1 on any failure.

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

/** The six tools the sidebar must offer once it is open. */
const SIDEBAR_TOOLS = [
  "show_tables",
  "show_columns",
  "run_sql",
  "ls_docs",
  "grep_docs",
  "build_chart",
] as const;

/**
 * The app tool calls made by default, in order: one per tool, each a call a model would make.
 * Whoever changes a tool's schema updates its line here. The chart's server tool's arguments are
 * the last line's key if the server lists a tool of that name.
 */
const CALLS: readonly (readonly [string, Record<string, unknown>])[] = [
  ["show_tables", {}],
  ["show_columns", { tables: ["data.bls.ces"] }],
  ["run_sql", { sql: "select 42 as answer, 'duck' as bird" }],
  ["ls_docs", {}],
  ["grep_docs", { pattern: "inflation" }],
  [
    "build_chart",
    {
      sql: "select make_date(2000 + range::int, 1, 1) as year, range * range as y from range(10)",
      spec: {
        mark: "line",
        encoding: {
          x: { field: "year", type: "temporal" },
          y: { field: "y", type: "quantitative" },
        },
      },
    },
  ],
];

/** Claude gives an app tool 45 s (app-tools.md). */
const APP_TOOL_MS = 45_000;
const INIT_MS = 20_000;

const HOST = "http://claude.localhost";
/** Every view of the conversation, sidebar and chart alike, on this one origin. */
const VIEWS = "http://conversation.localhost";

const { values: flags } = parseArgs({
  options: {
    url: { type: "string", default: "https://mcp.mallard.fish/sidebar" },
    entry: { type: "string", default: "both" },
    html: { type: "string" },
    "chart-html": { type: "string" },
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
    frame.style = "width:" + (slot === "sidebar" ? 420 : 640) + "px;height:760px;border:0;background:#fff";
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
          displayMode: slot === "sidebar" ? "fullscreen" : "inline",
          availableDisplayModes: slot === "sidebar" ? ["fullscreen"] : ["inline"],
          containerDimensions: { width: slot === "sidebar" ? 420 : 640, maxHeight: 760 },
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
  const others = tools.filter((tool) => tool !== open).map((tool) => tool.name);
  ok(
    `server lists open-duckdata -> ${sidebarUri}${others.length > 0 ? `, and ${others.join(", ")}` : ""}`,
  );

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
        if (result.isError === true || text.length === 0)
          fail(
            `${name} ${JSON.stringify(args)} -> ${result.isError === true ? "isError" : "empty"} in ${ms} ms`,
          );
        else ok(`${name} ${JSON.stringify(args)} -> ${String(text.length)} chars in ${ms} ms`);
        console.log(clip(text));
        if (text.length > 100_000)
          fail(`${name}: ${String(text.length)} chars, over Claude's 100,000`);
      } catch (error) {
        fail(`${name}: ${String(error)}`);
      }
      await page.screenshot({ path: join(out, `${opener}-${name}.png`) });
    }

    // Another view on this origin asks the sidebar's engine over its BroadcastChannel
    // (src/protocol.ts, CHANNEL), as the chart does: a fresh channel in the sidebar's frame hears
    // the sidebar's own, as a channel never hears itself.
    const frame = page.frame({ url: `${VIEWS}/sidebar` });
    const relayed = await frame
      ?.evaluate(
        async (name) =>
          new Promise<unknown>((done) => {
            const channel = new BroadcastChannel(name);
            const id = Math.random();
            channel.addEventListener("message", ({ data }: MessageEvent<unknown>) => {
              if (typeof data === "object" && data !== null && "id" in data && data.id === id) {
                channel.close();
                done(data);
              }
            });
            channel.postMessage({ id, sql: "select 6 * 7 as answer", limit: 5 });
            setTimeout(() => {
              done("no reply in 20 s");
            }, 20_000);
          }),
        "duckdata",
      )
      .catch((error: unknown) => String(error));
    const Relayed = z.object({ ok: z.literal(true), rows: z.tuple([z.tuple([z.literal(42)])]) });
    if (Relayed.safeParse(relayed).success)
      ok("the engine answers another view over BroadcastChannel");
    else fail(`BroadcastChannel "duckdata" relay: ${JSON.stringify(relayed)}`);

    // The chart: a second view, from a server tool the model calls after build_chart.
    const chartTool = tools.find(
      (tool) => tool !== open && Ui.safeParse(tool._meta?.["ui"]).data?.resourceUri !== undefined,
    );
    const chartUri = Ui.safeParse(chartTool?._meta?.["ui"]).data?.resourceUri;
    if (chartTool !== undefined && chartUri !== undefined) {
      const args =
        calls.find(([name]) => name === chartTool.name)?.[1] ??
        calls.find(([name]) => name === "build_chart")?.[1] ??
        {};
      const result = await client.callTool({ name: chartTool.name, arguments: args });
      if (!isCallToolResult(result) || result.isError === true)
        fail(`${chartTool.name} ${JSON.stringify(args)}: server answered an error`);
      else ok(`${chartTool.name} answered: ${textOf(result.content).slice(0, 120)}`);
      const chart = await mount("chart", chartUri, flags["chart-html"], chartTool);
      try {
        await within(INIT_MS, "chart ui/initialize", chart.initialized);
        await chart.bridge.sendToolInput({ arguments: args });
        if (isCallToolResult(result)) await chart.bridge.sendToolResult(result);
        const modes = chart.bridge.getAppCapabilities()?.availableDisplayModes ?? [];
        if (modes.includes("fullscreen"))
          fail("the chart App offers fullscreen: it would replace the sidebar in Claude's panel");
        ok(`chart view initialized (modes [${modes.join()}]); waiting 8 s for it to draw`);
        await page.waitForTimeout(8_000);
        const drawn = await page.frameLocator("#chart").locator("svg, canvas").count();
        if (drawn === 0) fail("the chart view drew no svg or canvas");
        else ok(`chart view drew ${String(drawn)} svg/canvas element(s)`);
      } catch (error) {
        fail(`chart: ${String(error)}`);
      }
      await page.screenshot({ path: join(out, `${opener}-chart.png`) });
    } else {
      fail("server lists no chart tool (a second tool with _meta.ui.resourceUri)");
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
