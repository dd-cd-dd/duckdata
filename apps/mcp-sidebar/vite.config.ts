import { fileURLToPath } from "node:url";
import { svelte } from "@sveltejs/vite-plugin-svelte";
import type { Plugin } from "vite";
import { defineConfig } from "vite-plus";

/**
 * One self-contained HTML file, as an MCP App resource is served (infra/cf.tf uploads
 * dist/sidebar.html beside the Worker): the page's script and styles are put inline, and the
 * engine worker is already inline (?worker&inline). Each `</script` inside the code is escaped
 * so it cannot end the tag early.
 */
function singleFile(): Plugin {
  return {
    name: "mcp-sidebar:single-file",
    enforce: "post",
    // After Vite's own generateBundle, which fills in each dynamic import's preload marker.
    generateBundle: {
      order: "post",
      handler(_, bundle) {
        for (const page of Object.values(bundle)) {
          if (page.type !== "asset" || !page.fileName.endsWith(".html")) continue;
          let html = String(page.source);
          for (const [fileName, file] of Object.entries(bundle)) {
            const tag = new RegExp(
              `<(script|link)[^>]*(src|href)="[^"]*/${fileName}"[^>]*>(</script>)?`,
            );
            if (!tag.test(html)) continue;
            const code = file.type === "chunk" ? file.code : String(file.source);
            const inline =
              file.type === "chunk"
                ? `<script type="module">${code.replaceAll("</script", "<\\/script")}</script>`
                : `<style>${code}</style>`;
            html = html.replace(tag, () => inline);
            Reflect.deleteProperty(bundle, fileName);
          }
          page.source = html;
        }
      },
    },
  };
}

export default defineConfig({
  // No svelte.config.js: Svelte 5 strips <script lang="ts"> types itself.
  plugins: [svelte({ configFile: false }), singleFile()],
  resolve: {
    alias: {
      // duckdb-wasm's blocking build, which its package `exports` do not list.
      "duckdb-blocking": fileURLToPath(
        new URL(
          "./node_modules/@duckdb/duckdb-wasm/dist/duckdb-browser-blocking.mjs",
          import.meta.url,
        ),
      ),
    },
  },
  build: {
    target: "es2023",
    modulePreload: false,
    cssCodeSplit: false,
    rollupOptions: {
      input: fileURLToPath(new URL("./sidebar.html", import.meta.url)),
      // One chunk, which singleFile() puts in the page: build_chart's modules (LayerChart, d3)
      // are dynamic imports within it, run only when code imports them.
      output: { inlineDynamicImports: true },
    },
  },
  // A classic worker: Chromium will not start a module worker from a blob: in a sandboxed frame.
  // duckdb-wasm calls eval itself (Emscripten); that is its business, not a warning of ours.
  worker: { format: "iife", rollupOptions: { checks: { eval: false } } },
});
