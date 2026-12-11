import { svelte } from "@sveltejs/vite-plugin-svelte";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import type { Plugin } from "vite";
import { defineConfig } from "vitest/config";

/**
 * Cloudflare Pages' own files, copied from pages/ into dist/ by every build, so dist/ is the whole
 * deployment. They cannot come from publicDir, which is the lake. _headers sets the caching, and
 * 404.html is what makes Pages answer a wrong path with 404: without one it serves index.html
 * with status 200 for every path, as for a single-page app.
 */
const pagesFiles: Plugin = {
  name: "dd-console:pages-files",
  apply: "build",
  generateBundle() {
    for (const fileName of ["_headers", "404.html"]) {
      this.emitFile({
        type: "asset",
        fileName,
        source: readFileSync(new URL(`./pages/${fileName}`, import.meta.url)),
      });
    }
  },
};

export default defineConfig({
  plugins: [svelte(), pagesFiles],
  resolve: {
    alias: {
      // The browser blocking build is not in @duckdb/duckdb-wasm's `exports` map.
      "duckdb-blocking": fileURLToPath(
        new URL(
          "./node_modules/@duckdb/duckdb-wasm/dist/duckdb-browser-blocking.mjs",
          import.meta.url,
        ),
      ),
    },
  },
  // Dev serves /catalog.duckdb and /duckdata/** beside the page. Production does not: its lake is
  // on another origin, named to the build by VITE_LAKE_URL (src/vite-env.d.ts).
  publicDir: ".lake",
  // Never copy the lake into dist.
  build: { copyPublicDir: false, target: "es2023" },
  server: { port: 5173, strictPort: true },
  preview: { port: 5173, strictPort: true },
  worker: { format: "es" },
  test: { include: ["tests/unit/**/*.test.ts"], environment: "node", testTimeout: 60_000 },
});
