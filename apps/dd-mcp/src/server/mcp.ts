// The whole server, as one fetch handler: the MCP endpoint, the lake relayed under the site, and
// the static files. It runs as the Pages function (worker.ts, bundled by the build into
// dist/_worker.js) and keeps no state. Every tool computes its answer in the user's browser, so a
// tool call answers at once and the view does the work: README.md, "How a call reaches the view
// and its answer the agent". What the server checks itself is only what it can without the lake:
// the protocol, and each call's arguments against the tool's own schema.

import { z } from "zod";
import { LAKE_ORIGIN, OpenedBy, PATHS, RESOURCE_URI, SERVER, VIEW_MIME_TYPE } from "../site";
import { inputSchemaOf, ToolDefinitionShape } from "../tool";
import { told } from "../answer";
import type { ToolDefinition } from "../tool";

/** Revisions this server speaks: the stateless one, and the `initialize` ones before it. */
const MODERN = ["2026-07-28"] as const;
const LEGACY = ["2025-11-25", "2025-06-18", "2025-03-26"] as const;

export interface Site {
  /** The tools, as src/tools/<slug>/tool.ts define them. */
  readonly tools: readonly ToolDefinition[];
  /** The view: the built index.html, whose scripts and styles load from `site`. */
  readonly html: string;
  /** Where this build is served, ending in /. */
  readonly site: string;
}

export interface Env {
  readonly ASSETS: { fetch: (request: Request) => Promise<Response> };
}

/**
 * A JSON-RPC message, read in two steps so a request whose params are wrong still gets its own id
 * back (-32602), as the SDK answers: first the envelope, then the params a method reads.
 */
const Envelope = z.looseObject({
  jsonrpc: z.literal("2.0"),
  id: z.union([z.string(), z.number()]).optional(),
  method: z.string().optional(),
  params: z.unknown().optional(),
});

/** The client capability MCP Apps hosts declare (ext-apps' getUiCapability reads the same). */
const ShowsViews = z.object({
  extensions: z.object({
    "io.modelcontextprotocol/ui": z.object({
      mimeTypes: z.array(z.string()).refine((types) => types.includes(VIEW_MIME_TYPE)),
    }),
  }),
});

const Params = z
  .looseObject({
    name: z.string().optional(),
    uri: z.string().optional(),
    arguments: z.unknown().optional(),
    protocolVersion: z.string().optional(),
    /** `initialize`'s, in the legacy era. */
    capabilities: z.unknown().optional(),
    _meta: z
      .looseObject({
        "io.modelcontextprotocol/protocolVersion": z.string().optional(),
        /** Every request's, in the stateless era. */
        "io.modelcontextprotocol/clientCapabilities": z.unknown().optional(),
      })
      .optional(),
  })
  .default({});

const CORS = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Methods": "GET, HEAD, POST, OPTIONS",
  "Access-Control-Allow-Headers": "*",
  "Access-Control-Expose-Headers":
    "Content-Range, Accept-Ranges, Content-Length, Content-Encoding, ETag, Last-Modified",
  "Access-Control-Max-Age": "86400",
} as const;

/** What the lake relay passes on of a request: the read and its conditions, nothing else. */
const LAKE_REQUEST_HEADERS = [
  "range",
  "if-match",
  "if-none-match",
  "if-modified-since",
  "if-range",
];

/** A header's value, decoded if it uses the spec's base64 sentinel (`=?base64?...?=`). */
const headerValue = (value: string | null): string | null => {
  const encoded = value?.match(/^=\?base64\?(.*)\?=$/)?.[1];
  if (encoded === undefined) return value;
  try {
    return new TextDecoder().decode(Uint8Array.from(atob(encoded), (c) => c.charCodeAt(0)));
  } catch {
    // Not base64: it agrees with no body, so it is a mismatch, not a fault of the function.
    return null;
  }
};

export function createHandler({ tools: defined, html, site }: Site) {
  // The build imports the function it made, so a tool definition this refuses fails the build.
  const tools = defined.map((tool) => ToolDefinitionShape.parse(tool));
  const origin = new URL(site).origin;
  const server = { "io.modelcontextprotocol/serverInfo": SERVER };
  // Lists change only with a publish, so any client or intermediary may keep them an hour.
  const cacheable = { ttlMs: 3_600_000, cacheScope: "public" } as const;
  const capabilities = { tools: { listChanged: false }, resources: { listChanged: false } };
  /**
   * Whether the client said it shows MCP App views, which every tool needs: a legacy client says
   * so once, in `initialize`, and a stateless one in every request. A legacy `tools/call` cannot
   * know, as the function keeps no state. A client that does not say so is told plainly rather
   * than refused, since whether Claude declares the extension has not been seen (README.md).
   */
  type Views = "declared" | "undeclared" | "unknown";
  const viewsOf = (capabilities: unknown): Views =>
    ShowsViews.safeParse(capabilities).success ? "declared" : "undeclared";
  const NO_VIEWS =
    "This client has not declared MCP Apps (the io.modelcontextprotocol/ui extension), and every duckdata tool runs in an MCP App view: if no duckdata view appears in the conversation, the tools cannot answer here.";
  const instructionsFor = (views: Views): string =>
    [
      ...(views === "undeclared" ? [NO_VIEWS] : []),
      "Every duckdata tool runs in a view in the user's browser, where DuckDB reads the public duckdata lake (https://lake.mallard.fish, attached as `lake`) and the markdown behind its docs (https://docs.mallard.fish). No server sees a query or a row.",
      "The lake: `lake.data` is the cleaned layer to query, `lake.raw` the files as sourced; a table is `lake.<layer>.<source>.<dataset>.<table>`. Find tables with show_tables and their columns with show_columns, query with run_sql and chart with build_chart; ls_docs and grep_docs read the docs, which describe each dataset. A doc docs/<p>.md is the page https://docs.mallard.fish/<p>/, and docs/<d>/README.md is https://docs.mallard.fish/<d>/; both tools take either.",
      "Calling a tool here opens a view, and its answer comes with the user's next message. An open view offers the same tools, from the message after it opens, and those answer in their own result, this turn: prefer them when you have them. An answer that leaves something out says so first, and ends any pointer with the call to make: Next: <tool> <arguments>.",
    ].join("\n\n");
  const resource = {
    uri: RESOURCE_URI,
    name: "view",
    title: `${SERVER.title} view`,
    mimeType: VIEW_MIME_TYPE,
    _meta: {
      ui: {
        // The page loads its scripts, styles, workers, DuckDB, the docs and the lake from its own
        // site and nowhere else, so that origin is the only one a host has to let it reach. No
        // `domain`: Claude then gives each conversation its own sandbox origin, and so its own
        // OPFS, storage and BroadcastChannel, shared by that conversation's views (README.md).
        csp: { connectDomains: [origin], resourceDomains: [origin] },
        prefersBorder: true,
      },
    },
  };
  // The same tool, offered by an open view, answers in its own result: README.md, "How a call
  // reaches the view". One clause tells the server's form apart; `instructions` says the rest.
  const listed = tools.map(({ name, title, description, input, annotations }) => ({
    name,
    title,
    description: `${description}\n\nThis form opens a duckdata view, and the answer comes with the user's next message; an open view's own ${name} answers at once.`,
    inputSchema: inputSchemaOf(input),
    annotations,
    // The nested key is the MCP Apps one; the flat key is what hosts that predate it read.
    _meta: { ui: { resourceUri: RESOURCE_URI }, "ui/resourceUri": RESOURCE_URI },
  }));

  type Answer =
    | { result: Record<string, unknown> }
    | { error: { code: number; message: string; data?: object } };
  /** Every result says it is complete and which server answered (2026-07-28 asks both). */
  const complete = (result: object, meta: object = {}): Answer => ({
    result: { resultType: "complete", ...result, _meta: { ...server, ...meta } },
  });

  /** The answer to one request, which only its method, params and the client's views decide. */
  function answer(method: string, params: z.output<typeof Params>, views: Views): Answer {
    switch (method) {
      case "initialize": {
        const asked = params.protocolVersion;
        const protocolVersion = LEGACY.find((version) => version === asked) ?? LEGACY[0];
        const instructions = instructionsFor(viewsOf(params.capabilities));
        return complete({ protocolVersion, capabilities, serverInfo: SERVER, instructions });
      }
      case "server/discover":
        return complete({
          ...cacheable,
          supportedVersions: MODERN,
          capabilities,
          instructions: instructionsFor(views),
        });
      case "ping":
        return complete({});
      case "tools/list":
        return complete({ ...cacheable, tools: listed });
      case "resources/list":
        return complete({ ...cacheable, resources: [resource] });
      case "resources/templates/list":
        return complete({ ...cacheable, resourceTemplates: [] });
      case "resources/read":
        return params.uri === RESOURCE_URI
          ? complete({ ...cacheable, contents: [{ ...resource, text: html }] })
          : { error: { code: -32602, message: `No resource ${String(params.uri)}` } };
      case "tools/call": {
        const tool = tools.find(({ name }) => name === params.name);
        if (!tool) return { error: { code: -32602, message: `No tool ${String(params.name)}` } };
        const checked = tool.input.safeParse(params.arguments ?? {});
        const opened: z.input<typeof OpenedBy> = { tool: tool.name, call: crypto.randomUUID() };
        // The view heads its answer with the same call id, so the agent can match the two.
        const running = `${tool.name} is running in the duckdata view as call ${opened.call}. Its answer comes with the user's next message, not in this turn.`;
        const text = !checked.success
          ? told(tool.name, "refused", z.prettifyError(checked.error))
          : views === "declared"
            ? running
            : views === "undeclared"
              ? `${NO_VIEWS} So ${tool.name} has not run, and no answer will come.`
              : `${running} If no duckdata view appeared, this client cannot show one, and no answer will come.`;
        return complete({
          content: [{ type: "text", text }],
          structuredContent: opened,
          isError: !checked.success,
        });
      }
      default:
        return { error: { code: -32601, message: `Method not found: ${method}` } };
    }
  }

  async function mcp(request: Request): Promise<Response> {
    if (request.method !== "POST") {
      return new Response(null, { status: 405, headers: { ...CORS, Allow: "POST" } });
    }
    const reply = (status: number, id: string | number | null, body: Answer): Response =>
      Response.json({ jsonrpc: "2.0", id, ...body }, { status, headers: CORS });
    let json: unknown;
    try {
      json = await request.json();
    } catch {
      return reply(400, null, { error: { code: -32700, message: "Parse error" } });
    }
    const envelope = Envelope.safeParse(json);
    if (!envelope.success) {
      return reply(400, null, { error: { code: -32600, message: "Invalid Request" } });
    }
    const { id, method } = envelope.data;
    if (method === undefined) {
      // A response to a request of ours (we send none) is accepted as the transport says.
      const response = "result" in envelope.data || "error" in envelope.data;
      return response && id !== undefined
        ? new Response(null, { status: 202, headers: CORS })
        : reply(400, id ?? null, { error: { code: -32600, message: "Invalid Request" } });
    }
    if (id === undefined) return new Response(null, { status: 202, headers: CORS });
    const parsed = Params.safeParse(envelope.data.params);
    if (!parsed.success) {
      return reply(200, id, {
        error: { code: -32602, message: `Invalid params: ${z.prettifyError(parsed.error)}` },
      });
    }
    const params = parsed.data;

    // A request that carries its revision in _meta is of the stateless era, which also mirrors
    // the method, name and revision into headers that must agree with the body.
    const version = params._meta?.["io.modelcontextprotocol/protocolVersion"];
    if (version !== undefined) {
      if (!MODERN.some((supported) => supported === version)) {
        return reply(400, id, {
          error: {
            code: -32022,
            message: `Unsupported protocol version ${version}`,
            data: { supported: MODERN, requested: version },
          },
        });
      }
      const name =
        method === "tools/call"
          ? params.name
          : method === "resources/read"
            ? params.uri
            : undefined;
      const mirrored: [string, string][] = [
        ["MCP-Protocol-Version", version],
        ["Mcp-Method", method],
        ...(name === undefined ? [] : [["Mcp-Name", name] satisfies [string, string]]),
      ];
      const mismatched = mirrored.find(
        ([header, value]) => headerValue(request.headers.get(header)) !== value,
      );
      if (mismatched) {
        return reply(400, id, {
          error: {
            code: -32020,
            message: `Header mismatch: ${mismatched[0]} disagrees with the body`,
          },
        });
      }
    }
    const views =
      version === undefined
        ? "unknown"
        : viewsOf(params._meta?.["io.modelcontextprotocol/clientCapabilities"]);
    const body = answer(method, params, views);
    const unknownMethod = "error" in body && body.error.code === -32601;
    return reply(unknownMethod && version !== undefined ? 404 : 200, id, body);
  }

  /** `/lake/<path>` is `${LAKE_ORIGIN}/<path>`, so the view reads the lake from its own site. */
  async function lake(request: Request, path: string): Promise<Response> {
    if (request.method !== "GET" && request.method !== "HEAD") {
      return new Response(null, { status: 405, headers: { ...CORS, Allow: "GET, HEAD" } });
    }
    const headers = new Headers();
    for (const name of LAKE_REQUEST_HEADERS) {
      const value = request.headers.get(name);
      if (value !== null) headers.set(name, value);
    }
    let upstream: Response;
    try {
      upstream = await fetch(`${LAKE_ORIGIN}/${path}`, { method: request.method, headers });
    } catch (error) {
      // With CORS headers, so DuckDB in the view sees a 502 it can report, not an opaque failure.
      const said = error instanceof Error ? error.message : String(error);
      return new Response(`the lake (${LAKE_ORIGIN}) could not be reached: ${said}`, {
        status: 502,
        headers: CORS,
      });
    }
    const response = new Response(upstream.body, upstream);
    for (const [name, value] of Object.entries(CORS)) response.headers.set(name, value);
    return response;
  }

  return {
    async fetch(request: Request, env: Env): Promise<Response> {
      const url = new URL(request.url);
      if (request.method === "OPTIONS") return new Response(null, { status: 204, headers: CORS });
      if (url.pathname === `/${PATHS.mcp}`) return mcp(request);
      if (url.pathname.startsWith(`/${PATHS.lake}`)) {
        return lake(request, url.pathname.slice(PATHS.lake.length + 1) + url.search);
      }
      return env.ASSETS.fetch(request);
    },
  };
}
