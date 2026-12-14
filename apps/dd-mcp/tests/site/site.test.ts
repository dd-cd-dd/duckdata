// A served site as Claude's servers and a browser meet it, with no browser: the MCP endpoint
// through the official client in both eras of the protocol, the lake relayed under the site, and
// the files with their headers. It reads DD_MCP_SITE (a site URL ending in /), which vite.config.ts
// asks for before it includes this file: `just mcp-site` runs it against `wrangler pages dev`, and
// `just mcp-site https://mcp-app.duckdata-mcp.pages.dev/` against a deployment.

import { readFile } from "node:fs/promises";
import { join } from "node:path";
import { Client, StreamableHTTPClientTransport } from "@modelcontextprotocol/client";
import { describe, expect, test } from "vite-plus/test";
import { z } from "zod";
import { docsPath } from "../../../dd-docs/src/routes";
import { buildKb } from "../../src/kb/build";
import { kbFileUrl, loadKb } from "../../src/kb/kb";
import { DUCKDB_EXTENSION_PATH, OpenedBy, RESOURCE_URI } from "../../src/site";

const SITE = z
  .url({ protocol: /^https?$/ })
  .endsWith("/")
  .parse(process.env["DD_MCP_SITE"]);
const MCP_URL = `${SITE}mcp`;
const ORIGIN = new URL(SITE).origin;

const tools = Object.values(
  import.meta.glob<{ name: string }>("../../src/tools/*/tool.ts", {
    eager: true,
    import: "default",
  }),
)
  .map((tool) => tool.name)
  .sort();

describe.each(["legacy", { pin: "2026-07-28" }] as const)("the official client, %o", (mode) => {
  test("initializes, lists, reads and calls", async () => {
    const client = new Client(
      { name: "dd-mcp-site-test", version: "0" },
      { versionNegotiation: { mode } },
    );
    await client.connect(new StreamableHTTPClientTransport(new URL(MCP_URL)));
    expect(client.getServerVersion()?.name).toBe("duckdata-lake");

    const listed = await client.listTools();
    expect(listed.tools.map((tool) => tool.name).sort()).toEqual(tools);
    for (const tool of listed.tools) {
      expect(tool._meta).toMatchObject({ ui: { resourceUri: RESOURCE_URI } });
      expect(tool.inputSchema.type).toBe("object");
    }

    const { contents } = await client.readResource({ uri: RESOURCE_URI });
    expect(contents[0]).toMatchObject({
      uri: RESOURCE_URI,
      mimeType: "text/html;profile=mcp-app",
      _meta: {
        ui: {
          csp: { connectDomains: [ORIGIN], resourceDomains: [ORIGIN] },
        },
      },
    });
    // Every script, stylesheet and link of the page is on the site: nothing from a third party.
    const page = z.object({ text: z.string() }).parse(contents[0]).text;
    const urls = [...page.matchAll(/(?:src|href)="([^"]+)"/g)].map((match) => match[1]);
    expect(urls.length).toBeGreaterThan(0);
    for (const url of urls)
      expect(url).toMatch(new RegExp(`^${SITE.replace(/[.*+?^${}()|[\]\\/]/g, "\\$&")}`));

    const called = await client.callTool({ name: "run_sql", arguments: { sql: "select 1" } });
    expect(called).toMatchObject({ isError: false });
    expect(OpenedBy.parse(called.structuredContent).tool).toBe("run_sql");
    const refused = await client.callTool({ name: "run_sql", arguments: { sql: 1 } });
    expect(refused).toMatchObject({ isError: true });
    await client.close();
  });
});

test("the lake is read through the site, ranges and all", async () => {
  const head = await fetch(`${SITE}lake/catalog.duckdb`, { method: "HEAD" });
  expect(head.status).toBe(200);
  const range = await fetch(`${SITE}lake/catalog.duckdb`, { headers: { Range: "bytes=0-15" } });
  expect(range.status).toBe(206);
  expect((await range.arrayBuffer()).byteLength).toBe(16);
  expect(range.headers.get("access-control-allow-origin")).toBe("*");
  expect(range.headers.get("content-range")).toMatch(/^bytes 0-15\/\d+$/);
  // DuckDB reads the end of a parquet file first, with a suffix range.
  const suffix = await fetch(`${SITE}lake/catalog.duckdb`, { headers: { Range: "bytes=-8" } });
  expect(suffix.status).toBe(206);
  expect((await suffix.arrayBuffer()).byteLength).toBe(8);
  const preflight = await fetch(`${SITE}lake/catalog.duckdb`, {
    method: "OPTIONS",
    headers: {
      Origin: "https://x.claudemcpcontent.com",
      "Access-Control-Request-Headers": "range",
    },
  });
  expect(preflight.status).toBe(204);
});

test("the site serves the docs, DuckDB and netgrep's engine, readable from any origin", async () => {
  const index = await fetch(`${SITE}kb/index.json`);
  expect(index.headers.get("access-control-allow-origin")).toBe("*");
  // The docs as the view loads them, each file byte for byte the repo's: what grep_docs prints is
  // what the repo says.
  const { files } = await loadKb(new URL(SITE));
  expect(files.map((file) => file.path)).toEqual(
    (await buildKb(docsPath)).index.files.map((file) => file.path),
  );
  for (const file of files) {
    const served = await fetch(kbFileUrl(new URL(SITE), file.path));
    expect(served.headers.get("access-control-allow-origin")).toBe("*");
    const repo = await readFile(join(docsPath, file.path.slice("docs/".length)));
    expect(repo.equals(new Uint8Array(await served.arrayBuffer())), file.path).toBe(true);
  }

  const { version } = z
    .object({ version: z.string() })
    .parse(JSON.parse(await readFile("node_modules/@duckdb/duckdb-wasm/package.json", "utf8")));
  // The engine never changes under its package version; the extensions revalidate, as a new pin
  // is served at the same path (src/files.ts).
  for (const [path, cache] of [
    ["duckdb-base.wasm.gz", "immutable"],
    [`${DUCKDB_EXTENSION_PATH}/ducklake.duckdb_extension.wasm`, "no-cache"],
  ] as const) {
    const file = await fetch(`${SITE}duckdb/${version}/${path}`, { method: "HEAD" });
    expect([path, file.status, file.headers.get("cache-control")]).toEqual([
      path,
      200,
      expect.stringContaining(cache),
    ]);
  }
  // netgrep's wasm is an asset of the view's bundle: the chunk grep_docs imports on its first
  // search, which the page's own script names, names it.
  const page = await (await fetch(SITE)).text();
  const script = /<script type="module"[^>]* src="([^"]+)"/.exec(page)?.[1] ?? `${SITE}missing.js`;
  const bundle = await (await fetch(script)).text();
  const chunks = await Promise.all(
    [...new Set(bundle.match(/(?<=\.\/)[\w.-]+\.js/g))].map(
      async (name) => await (await fetch(new URL(name, script))).text(),
    ),
  );
  const wasm = [...new Set([bundle, ...chunks].join("\n").match(/assets\/[\w.-]+\.wasm/g))];
  expect(wasm.length).toBeGreaterThan(0);
  for (const path of wasm) {
    const file = await fetch(`${SITE}${path}`, { method: "HEAD" });
    expect([path, file.status, file.headers.get("access-control-allow-origin")]).toEqual([
      path,
      200,
      "*",
    ]);
  }

  expect((await fetch(`${SITE}mcp`)).status).toBe(405);
  expect((await fetch(`${SITE}no-such-page`)).status).toBe(404);
});
