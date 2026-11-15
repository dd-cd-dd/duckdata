import { svelte } from "@sveltejs/vite-plugin-svelte";
import { fileURLToPath } from "node:url";
import { defineConfig } from "vitest/config";

export default defineConfig({
  plugins: [svelte()],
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
  // Dev serves /catalog.duckdb and /duckdata/** at the same origin, like production.
  publicDir: ".lake",
  // Never copy the lake into dist.
  build: { copyPublicDir: false, target: "es2023" },
  server: { port: 5173, strictPort: true },
  preview: { port: 5173, strictPort: true },
  worker: { format: "es" },
  test: { include: ["tests/unit/**/*.test.ts"], environment: "node", testTimeout: 60_000 },
});
