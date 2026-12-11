import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "tests/e2e",
  timeout: 120_000,
  workers: 1,
  use: { baseURL: "http://localhost:5173/" },
  webServer: [
    {
      command: "pnpm dev",
      url: "http://localhost:5173/",
      reuseExistingServer: false,
      timeout: 60_000,
    },
    {
      // Serves the same .lake but enforces If-Match, as nginx, Caddy, S3 and R2 do.
      command: "node tests/e2e/strict-server.ts .lake 8841 exposing",
      url: "http://127.0.0.1:8841/catalog.duckdb",
      reuseExistingServer: false,
      timeout: 10_000,
    },
  ],
  projects: [{ name: "chromium", use: { browserName: "chromium" } }],
});
