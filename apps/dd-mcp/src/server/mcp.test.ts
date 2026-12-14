// The function's protocol, without a network or a browser: both eras of MCP, the header checks,
// argument checks, and what it refuses. Every real tool definition is listed and checked, and two
// probes of this test's own are what calls name, so a tool's stream changing its arguments, or
// the final round renaming it, changes nothing here.

import { readdir } from "node:fs/promises";
import { describe, expect, test, vi } from "vite-plus/test";
import { z } from "zod";
import { OpenedBy, RESOURCE_URI } from "../site";
import { defineTool, ToolDefinitionShape } from "../tool";
import { createHandler } from "./mcp";

const definitions = import.meta.glob("../tools/*/tool.ts", { eager: true, import: "default" });
const tools = Object.values(definitions).map((tool) => ToolDefinitionShape.parse(tool));
const probes = [
  defineTool({
    name: "probe_query",
    title: "Probe a query",
    description: "A tool of this test's, which takes SQL.",
    input: z.strictObject({ sql: z.string().min(1) }),
    annotations: { readOnlyHint: true },
  }),
  defineTool({
    name: "probe_list",
    title: "Probe a listing",
    description: "A tool of this test's, whose argument has a default.",
    input: z.strictObject({ path: z.string().default("docs/*") }),
    annotations: { readOnlyHint: true },
  }),
];
const handler = createHandler({
  tools: [...tools, ...probes],
  html: "<!doctype html><title>view</title>",
  site: "https://mcp.example/",
});
const env = {
  ASSETS: { fetch: () => Promise.resolve(new Response("asset", { status: 200 })) },
};

const Reply = z.object({
  jsonrpc: z.literal("2.0"),
  id: z.union([z.string(), z.number(), z.null()]),
  result: z.record(z.string(), z.unknown()).optional(),
  error: z.object({ code: z.number(), message: z.string() }).optional(),
});

async function post(
  body: object,
  headers: Record<string, string> = {},
): Promise<{ status: number; reply: z.output<typeof Reply> | undefined }> {
  const response = await handler.fetch(
    new Request("https://mcp.example/mcp", {
      method: "POST",
      headers: { "Content-Type": "application/json", ...headers },
      body: JSON.stringify(body),
    }),
    env,
  );
  const text = await response.text();
  return {
    status: response.status,
    reply: text === "" ? undefined : Reply.parse(JSON.parse(text)),
  };
}

/** What an MCP Apps host declares among its capabilities. */
const SHOWS_VIEWS = {
  extensions: { "io.modelcontextprotocol/ui": { mimeTypes: ["text/html;profile=mcp-app"] } },
};

const modern = (
  method: string,
  params: object = {},
  name?: string,
  capabilities: object = SHOWS_VIEWS,
) =>
  post(
    {
      jsonrpc: "2.0",
      id: 9,
      method,
      params: {
        ...params,
        _meta: {
          "io.modelcontextprotocol/protocolVersion": "2026-07-28",
          "io.modelcontextprotocol/clientCapabilities": capabilities,
        },
      },
    },
    {
      "MCP-Protocol-Version": "2026-07-28",
      "Mcp-Method": method,
      ...(name === undefined ? {} : { "Mcp-Name": name }),
    },
  );

describe("tool directories", () => {
  test("each holds a tool.ts and a view.ts, and names are unique", async () => {
    const slugs = (await readdir(new URL("../tools", import.meta.url), { withFileTypes: true }))
      .filter((entry) => entry.isDirectory())
      .map((entry) => entry.name);
    const views = import.meta.glob("../tools/*/view.ts");
    expect(Object.keys(definitions).sort()).toEqual(
      slugs.map((s) => `../tools/${s}/tool.ts`).sort(),
    );
    expect(Object.keys(views).sort()).toEqual(slugs.map((s) => `../tools/${s}/view.ts`).sort());
    expect(new Set(tools.map((tool) => tool.name)).size).toBe(tools.length);
  });
});

test("a definition that breaks the rules stops the function starting, and so the build", () => {
  const [first] = tools;
  if (first === undefined) throw new Error("no tools");
  const site = { html: "", site: "https://mcp.example/" };
  expect(() => createHandler({ ...site, tools: [first] })).not.toThrow();
  for (const bad of [
    { ...first, name: "Run SQL" },
    { ...first, description: "x".repeat(201) },
  ])
    expect(() => createHandler({ ...site, tools: [bad] })).toThrow();
});

describe("the legacy (initialize) era", () => {
  test("initialize agrees a revision it speaks, or offers its newest", async () => {
    const asked = await post({
      jsonrpc: "2.0",
      id: "a",
      method: "initialize",
      params: { protocolVersion: "2025-06-18" },
    });
    expect(asked.reply?.result).toMatchObject({
      protocolVersion: "2025-06-18",
      serverInfo: { name: "duckdata-lake" },
    });
    const unknown = await post({
      jsonrpc: "2.0",
      id: 1,
      method: "initialize",
      params: { protocolVersion: "2024-01-01" },
    });
    expect(unknown.reply?.result).toMatchObject({ protocolVersion: "2025-11-25" });
  });

  test("a notification is accepted with no body", async () => {
    expect(await post({ jsonrpc: "2.0", method: "notifications/initialized" })).toEqual({
      status: 202,
      reply: undefined,
    });
  });

  test("every tool is listed, linked to the view, with a schema from zod", async () => {
    const { reply } = await post({ jsonrpc: "2.0", id: 1, method: "tools/list" });
    const listed = z
      .array(
        z.object({
          name: z.string(),
          inputSchema: z.object({ type: z.literal("object") }),
          _meta: z.object({ ui: z.object({ resourceUri: z.string() }) }),
        }),
      )
      .parse(reply?.result?.["tools"]);
    expect(listed.map((tool) => tool.name).sort()).toEqual(
      [...tools, ...probes].map((tool) => tool.name).sort(),
    );
    for (const tool of listed) expect(tool._meta.ui.resourceUri).toBe(RESOURCE_URI);
  });

  test("a call answers at once, names its tool and mints a call id; bad arguments are an error result", async () => {
    const call = async (id: number, args: object) => {
      const result = (
        await post({
          jsonrpc: "2.0",
          id,
          method: "tools/call",
          params: { name: "probe_query", arguments: args },
        })
      ).reply?.result;
      return { result, opened: OpenedBy.parse(result?.["structuredContent"]) };
    };
    const [first, again] = [await call(2, { sql: "select 1" }), await call(3, { sql: "select 1" })];
    expect(first.result).toMatchObject({ isError: false });
    expect(first.opened.tool).toBe("probe_query");
    expect(first.opened.call).not.toBe(again.opened.call);
    expect((await call(4, { sql: 42 })).result).toMatchObject({ isError: true });
  });

  test("the view is the one resource, declaring only its own site and no fixed domain", async () => {
    const { reply } = await post({
      jsonrpc: "2.0",
      id: 4,
      method: "resources/read",
      params: { uri: RESOURCE_URI },
    });
    expect(reply?.result).toMatchObject({
      contents: [
        {
          uri: RESOURCE_URI,
          mimeType: "text/html;profile=mcp-app",
          text: "<!doctype html><title>view</title>",
          _meta: {
            ui: {
              csp: {
                connectDomains: ["https://mcp.example"],
                resourceDomains: ["https://mcp.example"],
              },
            },
          },
        },
      ],
    });
    const contents = z.array(z.object({ _meta: z.object({ ui: z.object({}).loose() }) }));
    expect(contents.parse(reply?.result?.["contents"])[0]?._meta.ui).not.toHaveProperty("domain");
  });

  test("an unknown method, tool or resource is a JSON-RPC error, and a bad body is refused", async () => {
    expect((await post({ jsonrpc: "2.0", id: 5, method: "prompts/list" })).reply?.error?.code).toBe(
      -32601,
    );
    expect(
      (await post({ jsonrpc: "2.0", id: 6, method: "tools/call", params: { name: "nope" } })).reply
        ?.error?.code,
    ).toBe(-32602);
    expect(
      (await post({ jsonrpc: "2.0", id: 7, method: "resources/read", params: { uri: "ui://x" } }))
        .reply?.error?.code,
    ).toBe(-32602);
    const invalid = await post({ id: 8 });
    expect([invalid.status, invalid.reply?.error?.code]).toEqual([400, -32600]);
    const unparsed = await handler.fetch(
      new Request("https://mcp.example/mcp", { method: "POST", body: "{" }),
      env,
    );
    expect([unparsed.status, Reply.parse(await unparsed.json()).error?.code]).toEqual([
      400, -32700,
    ]);
    const get = await handler.fetch(new Request("https://mcp.example/mcp"), env);
    expect(get.status).toBe(405);
  });
});

describe("the stateless (2026-07-28) era", () => {
  test("server/discover offers the revision, cacheably", async () => {
    const { reply } = await modern("server/discover");
    expect(reply?.result).toMatchObject({
      resultType: "complete",
      supportedVersions: ["2026-07-28"],
      cacheScope: "public",
    });
  });

  test("headers must agree with the body, and an unknown revision or method is refused", async () => {
    expect(
      (
        await modern(
          "tools/call",
          { name: "probe_query", arguments: { sql: "select 1" } },
          "probe_query",
        )
      ).status,
    ).toBe(200);
    const mismatch = await modern(
      "tools/call",
      { name: "probe_query", arguments: { sql: "select 1" } },
      "probe_list",
    );
    expect([mismatch.status, mismatch.reply?.error?.code]).toEqual([400, -32020]);
    const encoded = await modern(
      "resources/read",
      { uri: RESOURCE_URI },
      `=?base64?${btoa(RESOURCE_URI)}?=`,
    );
    expect(encoded.status).toBe(200);
    const old = await post(
      {
        jsonrpc: "2.0",
        id: 1,
        method: "tools/list",
        params: { _meta: { "io.modelcontextprotocol/protocolVersion": "2027-01-01" } },
      },
      { "MCP-Protocol-Version": "2027-01-01", "Mcp-Method": "tools/list" },
    );
    expect([old.status, old.reply?.error?.code]).toEqual([400, -32022]);
    const unknown = await modern("prompts/list");
    expect([unknown.status, unknown.reply?.error?.code]).toEqual([404, -32601]);
  });
});

test("everything but /mcp and /lake/ is a static file", async () => {
  const response = await handler.fetch(new Request("https://mcp.example/kb/index.json"), env);
  expect(await response.text()).toBe("asset");
});

describe("a client that does not show views", () => {
  const Text = z.object({ content: z.array(z.object({ text: z.string() })) });
  const textOf = (result: unknown): string => Text.parse(result).content[0]?.text ?? "";

  test("a legacy client is told in initialize, and every legacy call says what no view means", async () => {
    const instructions = async (capabilities: object) =>
      z.object({ instructions: z.string() }).parse(
        (
          await post({
            jsonrpc: "2.0",
            id: 1,
            method: "initialize",
            params: { protocolVersion: "2025-11-25", capabilities },
          })
        ).reply?.result,
      ).instructions;
    expect(await instructions({})).toMatch(/^This client has not declared MCP Apps/);
    expect(await instructions(SHOWS_VIEWS)).toMatch(/^Every duckdata tool runs in a view/);
    const call = await post({
      jsonrpc: "2.0",
      id: 2,
      method: "tools/call",
      params: { name: "probe_list", arguments: {} },
    });
    expect(textOf(call.reply?.result)).toMatch(
      /If no duckdata view appeared, .* no answer will come\.$/,
    );
  });

  test("a stateless call is answered for what its client declared", async () => {
    const args = { name: "probe_list", arguments: {} };
    const shown = await modern("tools/call", args, "probe_list");
    expect(textOf(shown.reply?.result)).toMatch(
      /^probe_list is running in the duckdata view as call [\w-]{36}\. Its answer comes with the user's next message, not in this turn\.$/,
    );
    const unshown = await modern("tools/call", args, "probe_list", { extensions: {} });
    expect(unshown.reply?.result).toMatchObject({ isError: false });
    expect(textOf(unshown.reply?.result)).toMatch(
      /probe_list has not run, and no answer will come\.$/,
    );
  });
});

describe("what the function refuses without failing", () => {
  test("params of the wrong type keep the request's id and get -32602", async () => {
    const wrong = await post({
      jsonrpc: "2.0",
      id: 11,
      method: "tools/call",
      params: { name: 5 },
    });
    expect([wrong.status, wrong.reply?.id, wrong.reply?.error?.code]).toEqual([200, 11, -32602]);
  });

  test("a response with no method is accepted, as the transport asks", async () => {
    expect(await post({ jsonrpc: "2.0", id: 3, result: {} })).toEqual({
      status: 202,
      reply: undefined,
    });
  });

  test("a sentinel header that is not base64 is a mismatch", async () => {
    const bad = await modern(
      "tools/call",
      { name: "probe_query", arguments: { sql: "x" } },
      "=?base64?%%%?=",
    );
    expect([bad.status, bad.reply?.error?.code]).toEqual([400, -32020]);
  });

  test("a lake that cannot be reached is a 502 the view can read", async () => {
    vi.stubGlobal("fetch", () => Promise.reject(new TypeError("network down")));
    try {
      const response = await handler.fetch(
        new Request("https://mcp.example/lake/catalog.duckdb"),
        env,
      );
      expect(response.status).toBe(502);
      expect(response.headers.get("Access-Control-Allow-Origin")).toBe("*");
      expect(await response.text()).toMatch(/could not be reached: network down/);
    } finally {
      vi.unstubAllGlobals();
    }
  });
});
