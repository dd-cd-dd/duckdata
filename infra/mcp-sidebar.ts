// The duckdata sidebar's MCP server: a POST to https://mcp.mallard.fish/ is one JSON-RPC
// message, answered with JSON and no session (Streamable HTTP, the `initialize` revisions). A
// client that speaks 2026-07-28 too probes with server/discover, gets "Method not found" and falls
// back to `initialize` (specification/2026-07-28/basic/lifecycle, Backward Compatibility).
//
// It lists one tool, open-duckdata, which only opens the sidebar: the ui:// resource below, an
// MCP App view (https://github.com/modelcontextprotocol/ext-apps, specification/draft/apps.mdx).
// The sidebar runs DuckDB in a Web Worker and offers the lake's tools itself, as app tools, so the
// agent has them only while a sidebar is open: a server's list is the same for every conversation.
import SIDEBAR_HTML from "./sidebar.html";

type Params = Record<string, unknown>;
type Answer = { result: Params } | { error: { code: number; message: string } };

const VERSIONS = ["2025-11-25", "2025-06-18", "2025-03-26"] as const;
const SIDEBAR_URI = "ui://duckdata/sidebar.html";
const MIME_TYPE = "text/html;profile=mcp-app";

/**
 * The view and its _meta.ui, which Claude reads from resources/read. No `domain`: Claude then
 * serves it from a sandbox origin of the conversation's own, so nothing it stores crosses
 * conversations (instance-supersession.md). The csp lets the sidebar fetch from the lake and from
 * this host, whose Pages site serves DuckDB's engine and extensions (/duckdb/) and the docs'
 * markdown (/kb/); it loads nothing else. The sidebar is fullscreen only: Claude puts it in the
 * side panel when open-duckdata is called (display-modes.md), and it draws every answer there,
 * charts included.
 */
const VIEWS = [
  {
    uri: SIDEBAR_URI,
    name: "sidebar",
    html: SIDEBAR_HTML,
    ui: {
      csp: { connectDomains: ["https://mcp.mallard.fish", "https://lake.mallard.fish"] },
      availableDisplayModes: ["fullscreen"],
      preferredDisplayMode: "fullscreen",
    },
  },
] as const;

/** The sidebar's app tools (apps/mcp-sidebar/src/definitions.ts, whose test checks this list). */
const SIDEBAR_TOOLS =
  "show_tables, show_columns, run_sql, build_chart, ls_docs, grep_docs and execute";

const INSTRUCTIONS = `duckdata explores the public duckdata lake (https://lake.mallard.fish) and its docs (https://docs.mallard.fish) with DuckDB, which runs in the duckdata sidebar in the user's browser: no server sees a query or a row. A client that shows no MCP App views cannot use it.

While the sidebar is open it gives you its tools, each answering in its own result: show_tables and show_columns find tables and their columns, run_sql queries, build_chart runs TypeScript in the sidebar that returns an element to show the user, such as a LayerChart chart, and ls_docs and grep_docs read the docs, which describe each dataset. execute runs TypeScript in the sidebar that calls those six as typed async functions: use it for work of many steps, such as a loop over queries, joining or computing on their results, or several charts, so that only what the code returns or logs reaches you. Once you have them, use them rather than calling open-duckdata again.

The lake is attached read-only as \`lake\`: lake.data is the cleaned layer to query, lake.raw the files as sourced, and a table is lake.<layer>.<source>.<dataset>.<table>. The docs describe lake.data.<source>.<dataset> in docs/knowledge-base/<source>/<dataset>/ and lake.raw.<source> in docs/sourcing/<source>/. A doc docs/<p>.md is the page https://docs.mallard.fish/<p>/, and a README.md is its directory's page.

An answer that leaves something out says so first and ends with the call to make: Next: <tool> <json>.`;

/**
 * Takes no arguments, so the user can open it from Claude's own UI, which calls it with {}:
 * entrypoints, which the spec reads from `ui` and Claude from `openai/ui` (entry-points.md).
 */
const OPEN_DUCKDATA = {
  name: "open-duckdata",
  title: "duckdata",
  description: `Open the duckdata sidebar, which gives you tools to explore, query and chart the duckdata lake and read its docs, with DuckDB in the user's browser, and to run TypeScript that calls them.

It only opens the sidebar. Once it is open you have ${SIDEBAR_TOOLS}, from the user's next message.`,
  inputSchema: { type: "object", properties: {}, additionalProperties: false },
  annotations: { readOnlyHint: true },
  _meta: {
    ui: { resourceUri: SIDEBAR_URI, entrypoints: [{ type: "global" }, { type: "thread" }] },
    "openai/ui": { entrypoints: [{ type: "global" }] },
  },
} as const;

const OPENED = `The duckdata sidebar is open. If you do not have its tools yet (${SIDEBAR_TOOLS}), they reach you with the user's next message: tell the user the sidebar is open and end your turn.`;

const isRecord = (value: unknown): value is Params =>
  typeof value === "object" && value !== null && !Array.isArray(value);

/** The answer to one request, which only its method and params decide. */
function answer(method: string, params: Params): Answer {
  switch (method) {
    case "initialize": {
      const protocolVersion = VERSIONS.find((v) => v === params["protocolVersion"]) ?? VERSIONS[0];
      const capabilities = { tools: {}, resources: {} };
      const serverInfo = { name: "duckdata", version: "0.4.0" };
      return { result: { protocolVersion, capabilities, serverInfo, instructions: INSTRUCTIONS } };
    }
    case "ping":
      return { result: {} };
    case "tools/list":
      return { result: { tools: [OPEN_DUCKDATA] } };
    case "tools/call": {
      const text = { [OPEN_DUCKDATA.name]: OPENED }[String(params["name"])];
      return text === undefined
        ? { error: { code: -32602, message: `No tool ${String(params["name"])}` } }
        : { result: { content: [{ type: "text", text }] } };
    }
    case "resources/list":
      return {
        result: { resources: VIEWS.map(({ uri, name }) => ({ uri, name, mimeType: MIME_TYPE })) },
      };
    case "resources/read": {
      const view = VIEWS.find(({ uri }) => uri === params["uri"]);
      if (view === undefined)
        return { error: { code: -32602, message: `No resource ${String(params["uri"])}` } };
      const { uri, html: text, ui } = view;
      return { result: { contents: [{ uri, mimeType: MIME_TYPE, text, _meta: { ui } }] } };
    }
    default:
      return { error: { code: -32601, message: `Method not found: ${method}` } };
  }
}

export default {
  async fetch(request: Request): Promise<Response> {
    // No GET stream: the spec's answer to a client that asks for one.
    if (request.method !== "POST")
      return new Response(null, { status: 405, headers: { Allow: "POST" } });
    const json: unknown = await request.json().catch(() => undefined);
    if (!isRecord(json)) return new Response(null, { status: 400 });
    const { id, method, params } = json;
    // A notification, or a response to a request we never send: accepted, nothing to say.
    if (typeof method !== "string" || (typeof id !== "string" && typeof id !== "number"))
      return new Response(null, { status: 202 });
    return Response.json({ jsonrpc: "2.0", id, ...answer(method, isRecord(params) ? params : {}) });
  },
};
