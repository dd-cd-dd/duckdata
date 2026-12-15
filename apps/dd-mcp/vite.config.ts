import { readFile, readdir, stat } from "node:fs/promises";
import { join, relative } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import { svelte } from "@sveltejs/vite-plugin-svelte";
import type { Plugin } from "vite";
import { build as bundle } from "vite/rolldown";
import { defineConfig } from "vite-plus";
import { z } from "zod";
import { siteFiles } from "./src/files";
import { LAKE_ORIGIN, PATHS, SITE_URL } from "./src/site";

const ROOT = import.meta.dirname;
/** Cloudflare Pages refuses a deployment with a file over 25 MiB or more than 20,000 files. */
const PAGES_LIMITS = { fileBytes: 25 * 1024 * 1024, files: 20_000 };

/** Where the build will be served. Every URL the view loads is under it (Vite's `base`). */
const site = z
  .url({ protocol: /^https?$/ })
  .endsWith("/")
  .parse(process.env["VITE_SITE_URL"] ?? SITE_URL);

/**
 * The build's own work beyond Vite's: the files served beside the view (src/files.ts) and Pages'
 * (pages/), then, once the view is
 * on disk, the function: src/server/worker.ts bundled into dist/_worker.js with every tool's
 * definition, the view and the site's address in it. Last, it refuses a dist/ Pages would refuse.
 * `vp dev` serves the same files, so the view can be worked on alone.
 */
function mcpSite(): Plugin {
  return {
    name: "dd-mcp",
    async configureServer(server) {
      const files = await siteFiles();
      server.middlewares.use((request, response, next) => {
        const file = files.get(
          decodeURIComponent((request.url ?? "").split("?")[0] ?? "").slice(1),
        );
        if (!file) {
          next();
          return;
        }
        void file().then((body) => response.end(body), next);
      });
    },
    async generateBundle() {
      for (const [fileName, read] of await siteFiles()) {
        this.emitFile({ type: "asset", fileName, source: await read() });
      }
      for (const fileName of ["_headers", "_routes.json", "404.html"]) {
        this.emitFile({
          type: "asset",
          fileName,
          source: await readFile(join(ROOT, "pages", fileName)),
        });
      }
    },
    async writeBundle({ dir = join(ROOT, "dist") }, output) {
      const page = output["index.html"];
      if (page?.type !== "asset" || typeof page.source !== "string") {
        throw new Error("dd-mcp: the build made no index.html");
      }
      const slugs = (await readdir(join(ROOT, "src/tools"), { withFileTypes: true }))
        .filter((entry) => entry.isDirectory())
        .map((entry) => entry.name)
        .sort();
      const virtual = "virtual:dd-mcp/site";
      const module = [
        ...slugs.map(
          (slug, i) =>
            `import t${String(i)} from ${JSON.stringify(join(ROOT, "src/tools", slug, "tool.ts"))};`,
        ),
        `export default {`,
        `  tools: [${slugs.map((_, i) => `t${String(i)}`).join(", ")}],`,
        `  html: ${JSON.stringify(page.source)},`,
        `  site: ${JSON.stringify(site)},`,
        `};`,
      ].join("\n");
      await bundle({
        input: join(ROOT, "src/server/worker.ts"),
        platform: "browser",
        resolve: { conditionNames: ["workerd", "worker", "browser", "import", "default"] },
        plugins: [
          {
            name: "dd-mcp:site",
            resolveId: (id) => (id === virtual ? id : undefined),
            load: (id) => (id === virtual ? module : undefined),
          },
        ],
        output: { file: join(dir, "_worker.js"), format: "esm", minify: true },
        logLevel: "warn",
      });
      // Start the function once here: it checks every tool definition (src/tool.ts), so a bad one
      // fails the build rather than the deployment.
      await import(pathToFileURL(join(dir, "_worker.js")).href);

      const all = await readdir(dir, { recursive: true, withFileTypes: true });
      const files = all.filter((entry) => entry.isFile());
      if (files.length > PAGES_LIMITS.files) {
        throw new Error(
          `dd-mcp: ${String(files.length)} files, over Pages' ${String(PAGES_LIMITS.files)}`,
        );
      }
      for (const file of files) {
        const path = join(file.parentPath, file.name);
        const { size } = await stat(path);
        if (size > PAGES_LIMITS.fileBytes) {
          throw new Error(
            `dd-mcp: ${relative(dir, path)} is ${String(size)} bytes, over Pages' 25 MiB`,
          );
        }
      }
    },
  };
}

export default defineConfig(({ command }) => ({
  // In a build every URL is absolute, under the site: the view runs on the host's sandbox origin,
  // so a relative URL would resolve there. `vp dev` serves the page itself, from its own origin.
  base: command === "build" ? site : "/",
  // No svelte.config.js: Svelte 5 strips <script lang="ts"> types itself, so nothing is preprocessed.
  plugins: [svelte({ configFile: false }), mcpSite()],
  // VITE_* variables come from the repo root's .env, as every other tool's settings do.
  envDir: "../..",
  resolve: {
    alias: {
      // The data worker's DuckDB: the browser blocking build, which @duckdb/duckdb-wasm's
      // `exports` map does not list (src/data/worker/tsconfig.json maps its types).
      "duckdb-blocking": fileURLToPath(
        new URL(
          "./node_modules/@duckdb/duckdb-wasm/dist/duckdb-browser-blocking.mjs",
          import.meta.url,
        ),
      ),
    },
  },
  // `vp dev` relays the lake as the function does, so the view alone reads it from its own origin.
  server: {
    proxy: {
      [`/${PATHS.lake}`]: {
        target: LAKE_ORIGIN,
        changeOrigin: true,
        rewrite: (path) => path.slice(PATHS.lake.length),
      },
    },
  },
  build: { target: "es2023" },
  // A classic script: the data worker starts from a blob:, and Chromium will not run a module
  // worker from a blob: in a frame on an opaque origin (README.md, "The data layer").
  worker: { format: "iife" },
  test: {
    // tests/site/ checks a served site, so it runs only when told which: `DD_MCP_SITE=<url> vp test tests/site`.
    include: ["src/**/*.test.ts", ...(process.env["DD_MCP_SITE"] ? ["tests/site/*.test.ts"] : [])],
    testTimeout: 60_000,
  },
}));
