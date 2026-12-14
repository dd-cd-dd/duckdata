// Where everything is, for the three places that need it: the build (vite.config.ts), the Pages
// function (src/server/worker.ts) and the view. Nothing here may touch import.meta.env or the DOM.

import { z } from "zod";

/** The production site. A build names its own (VITE_SITE_URL) and the view learns it from Vite's base. */
export const SITE_URL = "https://mcp.mallard.fish/";

/** Paths under a site, each ending in / but the endpoint. */
export const PATHS = {
  /** The MCP endpoint, answered by the function: a connector's URL is `${site}mcp`. */
  mcp: "mcp",
  /** The published lake, relayed by the function: `${site}lake/catalog.duckdb` and `lake/duckdata/**`. */
  lake: "lake/",
  /** The knowledge base: the markdown docs.mallard.fish renders, as `kb/docs/**.md`, and `kb/index.json` (src/kb/). */
  kb: "kb/",
  /** DuckDB, under its package version: the engine gzipped, and its extensions as its repository lays them out. */
  duckdb: "duckdb/",
} as const;

/** What the function relays `/lake/*` to. Its zone caches it and answers Range with 206 (infra/main.tf). */
export const LAKE_ORIGIN = "https://lake.mallard.fish";

/** The docs site the knowledge base is: each of its files is a page under it (apps/dd-docs). */
export const DOCS_SITE = "https://docs.mallard.fish/";

/** The one UI resource: every tool opens this view, which runs the tool in the user's browser. */
export const RESOURCE_URI = "ui://duckdata/view.html";

/** What MCP Apps calls a view's HTML, and what a host lists among the types it shows. */
export const VIEW_MIME_TYPE = "text/html;profile=mcp-app";

/**
 * What the server's result for a tool call carries for its view, in `structuredContent` (kept in
 * the transcript; Claude's docs say the agent reads it only from a result with no text): which
 * tool opened the view, for a host that sends no `toolInfo`, and an id minted for the call, by
 * which a view mounted again for the same call (a reopened conversation) knows it has answered.
 */
export const OpenedBy = z.object({ tool: z.string(), call: z.uuid() });

export const SERVER = { name: "duckdata-lake", title: "duckdata lake", version: "0.2.0" } as const;

/** The DuckDB extensions the build puts beside the engine; DuckDB can load these and no others. */
export const DUCKDB_EXTENSIONS = ["httpfs", "ducklake", "parquet", "json", "icu"] as const;

/** The directory DuckDB asks an extension repository for: its own version, then its platform. */
export const DUCKDB_EXTENSION_PATH = "v2.0.0/wasm_eh";
